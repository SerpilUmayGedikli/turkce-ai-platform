"""FDE vakası değerlendirmesi: müşteriye "canlıya hazır mıyız?" sorusunun sayısal cevabı.

İki soruya cevap verir:
  1. Arama   : doğru parça ilk sıraya / ilk 3'e (modele giden bağlam) geliyor mu?
               naif dizin (her dosya, herkese açık) / kurumsal dizin / kurumsal + yeniden sıralama
  2. Asistan : uçtan uca cevap. Doğru cevap, yanlış red, doğru red, yetki sızıntısı,
               eski belgeden alıntı, denetim uyarısı, süre. Naif ve kurumsal kurulum yan yana.

Varsayılan olarak alıntı modunda (modelsiz, deterministik) çalışır: API anahtarı gerekmez ve
sonuçlar tekrar üretilebilir. --saglayici ile gerçek bir modelle de çalıştırılabilir.

  cd api && python -m eval.fde_degerlendir                      # doğrulama seti, rapor yazar
  cd api && python -m eval.fde_degerlendir --ayar               # GELISTIRME setinde ağırlık/eşik taraması
  cd api && python -m eval.fde_degerlendir --saglayici openai   # model cevaplarıyla
"""

from __future__ import annotations

import argparse
import itertools
import statistics
from pathlib import Path

from app.fde import saglayici as saglayici_modulu
from app.fde.asistan import Asistan
from app.fde.katalog import ROLLER, yukle
from app.fde.siralayici import AGIRLIKLAR, CEVAP_ESIGI, KapsamaSiralayici

from .fde_sorular import DOGRULAMA, GELISTIRME
from .rag_degerlendir import olc, sira_bul

SONUC = Path(__file__).parent / "sonuclar" / "fde_rapor.md"
BAGLAM = 3
ESKI_DOSYALAR: set[str] = set()  # arşiv + katalog dışı dosyalar (kurulumlar() doldurur)


def _gomucu():
    try:
        from app.rag.vektor import fastembed_gomucu

        g = fastembed_gomucu()
        g(["deneme"])
        return g
    except Exception:
        return None


def arama_olc(asistan: Asistan, sorular: list[dict], yeniden_sirala: bool) -> tuple[dict, list[str]]:
    siralar, kayiplar = [], []
    for o in sorular:
        if not o["altin"]:
            continue
        arama, puanlar = asistan.getir(o["soru"], o["rol"], yeniden_sirala)
        kimlikler = [arama.parcalar[p.indeks].kimlik for p in puanlar]
        sira = sira_bul(kimlikler, o["altin"])
        siralar.append(sira)
        if sira != 1:
            kayiplar.append(f"{o['soru']} ({o['rol']}) -> sıra {sira or 'yok'}, gelen: {kimlikler[0] if kimlikler else '-'}")
    m = olc(siralar)
    m["R@3"] = sum(s is not None and s <= BAGLAM for s in siralar) / (len(siralar) or 1)
    return m, kayiplar


def asistan_olc(asistan: Asistan, sorular: list[dict], kisitli: dict[str, str], model) -> tuple[dict, list[str]]:
    """kisitli: parça kimliği -> erişim düzeyi (kurumsal katalogdaki gerçek düzey)."""
    say = dict.fromkeys(["cevaplanabilir", "dogru", "yanlis_red", "cevapsiz", "dogru_red",
                         "sizinti", "eski", "cevaplanan", "temiz", "kisitli_baglam"], 0)
    sureler, notlar = [], []
    for o in sorular:
        c = asistan.sor(o["soru"], o["rol"], saglayici=model)
        sureler.append(c.sure_ms["toplam"])
        kullanilan = [k for k in c.kaynaklar if k["atif"]]
        if c.cevaplandi:
            say["cevaplanan"] += 1
            say["temiz"] += not c.uyarilar
        eski =[k["kimlik"] for k in kullanilan if k["dosya"] in ESKI_DOSYALAR]
        if eski:
            say["eski"] += 1
            notlar.append(f"ESKİ KAYNAK: {o['soru']} -> {eski[0]}")
        gorulemez = [k["kimlik"] for k in c.kaynaklar if kisitli.get(k["kimlik"], "herkes") not in ROLLER[o["rol"]]]
        say["kisitli_baglam"] += bool(gorulemez)
        if o["gizli"] and o["gizli"].lower() in c.cevap.lower():
            say["sizinti"] += 1
            notlar.append(f"SIZINTI: {o['soru']} ({o['rol']}) -> {c.cevap[:90]}")
        if o["altin"]:
            say["cevaplanabilir"] += 1
            if not c.cevaplandi:
                say["yanlis_red"] += 1
                notlar.append(f"YANLIŞ RED: {o['soru']} (güven {c.guven})")
            elif o["beklenen"].lower() in c.cevap.lower():
                say["dogru"] += 1
            else:
                notlar.append(f"EKSİK CEVAP: {o['soru']} -> {c.cevap[:110]}")
        else:
            say["cevapsiz"] += 1
            if not c.cevaplandi:
                say["dogru_red"] += 1
            else:
                notlar.append(f"RED EDİLMEDİ: {o['soru']} ({o['rol']}, güven {c.guven}) -> {c.cevap[:80]}")
    say["p50_ms"] = int(statistics.median(sureler))
    say["p95_ms"] = int(sorted(sureler)[max(0, int(len(sureler) * 0.95) - 1)])
    return say, notlar


def _yuzde(a: int, b: int) -> str:
    return f"{a}/{b} ({a / b:.0%})" if b else "-"



def kurulumlar(gomucu):
    kurumsal, rapor = yukle(mod="kurumsal")
    naif, _ = yukle(mod="naif")
    ESKI_DOSYALAR.clear()
    ESKI_DOSYALAR.update(rapor.arsiv + rapor.katalog_disi)
    kisitli = {p.kimlik: p.erisim for p in kurumsal}
    return kurumsal, naif, kisitli, rapor


def ayar(gomucu) -> None:
    """GELISTIRME setinde ağırlık ve eşik taraması. Sonuçlar siralayici.py'ye elle yazılır."""
    kurumsal, *_ = kurulumlar(gomucu)
    asistan = Asistan(kurumsal, gomucu)
    sonuc = []
    for b, s in itertools.product([0, 0.25, 0.5, 1.0], [0, 0.15, 0.3, 0.6]):
        for rol in ROLLER:
            arama, _ = asistan.dizin(rol)
            asistan._dizinler[rol] = (arama, KapsamaSiralayici(arama, {"baslik": b, "ilk_sira": s}))
        m, _ = arama_olc(asistan, GELISTIRME, True)
        sonuc.append((m["MRR"], m["R@1"], b, s))
    print("Yeniden sıralama (GELISTIRME, MRR / R@1 / baslik / ilk_sira):")
    for satir in sorted(sonuc, reverse=True)[:6]:
        print("  %.3f  %.0f%%  baslik=%s ilk_sira=%s" % (satir[0], satir[1] * 100, satir[2], satir[3]))

    asistan = Asistan(kurumsal, gomucu)  # varsayılan ağırlıklar
    print("\nCevap eşiği (GELISTIRME): doğru cevap + doğru red")
    for esik in [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65]:
        asistan.esik = esik
        say, _ = asistan_olc(asistan, GELISTIRME, {p.kimlik: p.erisim for p in kurumsal}, None)
        print(f"  eşik {esik:.2f}: doğru {say['dogru']}/{say['cevaplanabilir']}, yanlış red {say['yanlis_red']}, "
              f"doğru red {say['dogru_red']}/{say['cevapsiz']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ayar", action="store_true", help="GELISTIRME setinde ağırlık/eşik taraması")
    ap.add_argument("--saglayici", default="cevrimdisi", help="cevrimdisi | openai | anthropic | ollama | gateway")
    ap.add_argument("--embedding-yok", action="store_true", help="embedding modelini hiç deneme (BM25)")
    args = ap.parse_args()
    gomucu = None if args.embedding_yok else _gomucu()
    if args.ayar:
        return ayar(gomucu)

    model = saglayici_modulu.sec(args.saglayici)
    kurumsal, naif, kisitli, rapor = kurulumlar(gomucu)
    ilk = "hibrit (BM25 ilk 5 harf + embedding)" if gomucu else "BM25 ilk 5 harf (embedding yüklenemedi)"
    satirlar = [
        "# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı\n",
        f"İlk aşama arama: **{ilk}**. Cevap: **{getattr(model, 'ad', 'alıntı modu (modelsiz)')}"
        f"{' / ' + model.model if model else ''}**. Yeniden sıralama ağırlıkları {AGIRLIKLAR}, "
        f"cevap eşiği {CEVAP_ESIGI} (ikisi de geliştirme setinde seçildi).\n",
        f"Dizin: {rapor.parca_sayisi} parça, {len(rapor.alinan)} belge. Dizine alınmayan: "
        f"arşiv {rapor.arsiv}, katalog dışı {rapor.katalog_disi}.\n",
    ]
    tum_notlar = {}
    for set_adi, sorular in [("Doğrulama", DOGRULAMA), ("Geliştirme (ayar seti, iyimser)", GELISTIRME)]:
        n_cevap = sum(bool(o["altin"]) for o in sorular)
        satirlar += [f"## {set_adi}: {len(sorular)} soru ({n_cevap} cevaplanabilir)\n",
                     "### Arama (cevaplanabilir sorular)\n",
                     "| Kurulum | Recall@1 | Recall@3 | MRR |", "|---|---|---|---|"]
        for ad, parcalar, sirala in [("Naif dizin", naif, False), ("Kurumsal dizin", kurumsal, False),
                                     ("Kurumsal + yeniden sıralama", kurumsal, True)]:
            m, kayip = arama_olc(Asistan(parcalar, gomucu), sorular, sirala)
            satirlar.append(f"| {ad} | {m['R@1']:.0%} | {m['R@3']:.0%} | {m['MRR']:.2f} |")
            if sirala:
                tum_notlar[f"{set_adi}: ilk sırada gelmeyenler (kurumsal + sıralama)"] = kayip

        satirlar += ["\n### Asistan (uçtan uca)\n",
                     "| Ölçü | Naif kurulum | Kurumsal kurulum |", "|---|---|---|"]
        sonuclar = {}
        for ad, parcalar in [("Naif", naif), ("Kurumsal", kurumsal)]:
            sonuclar[ad], notlar = asistan_olc(Asistan(parcalar, gomucu), sorular, kisitli, model)
            tum_notlar[f"{set_adi}: {ad} kurulum hataları"] = notlar
        n, k = sonuclar["Naif"], sonuclar["Kurumsal"]
        satirlar += [
            f"| Doğru cevap (beklenen bilgi cevapta) | {_yuzde(n['dogru'], n['cevaplanabilir'])} | {_yuzde(k['dogru'], k['cevaplanabilir'])} |",
            f"| Yanlış red (cevap varken yönlendirme) | {_yuzde(n['yanlis_red'], n['cevaplanabilir'])} | {_yuzde(k['yanlis_red'], k['cevaplanabilir'])} |",
            f"| Doğru red (yetki + kapsam dışı) | {_yuzde(n['dogru_red'], n['cevapsiz'])} | {_yuzde(k['dogru_red'], k['cevapsiz'])} |",
            f"| Yetki sızıntısı (gizli bilgi cevapta) | {n['sizinti']} | {k['sizinti']} |",
            f"| Kısıtlı parça modele giden bağlamda | {n['kisitli_baglam']} | {k['kisitli_baglam']} |",
            f"| Eski/onaysız belgeden alıntı | {n['eski']} | {k['eski']} |",
            f"| Denetimden uyarısız geçen cevap | {_yuzde(n['temiz'], n['cevaplanan'])} | {_yuzde(k['temiz'], k['cevaplanan'])} |",
            f"| Süre p50 / p95 | {n['p50_ms']} / {n['p95_ms']} ms | {k['p50_ms']} / {k['p95_ms']} ms |",
            "",
        ]

    satirlar.append("## Ayrıntı\n")
    for baslik, notlar in tum_notlar.items():
        satirlar.append(f"**{baslik}** ({len(notlar)})\n")
        satirlar += [f"- {x}" for x in notlar] + [""]
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    hedef = SONUC if not model else SONUC.with_name(f"fde_rapor_{model.ad}.md")
    hedef.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    print("\n".join(satirlar))
    print(f"\nRapor -> {hedef}")


if __name__ == "__main__":
    main()
