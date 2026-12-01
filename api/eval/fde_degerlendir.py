"""FDE vakası değerlendirmesi: müşteriye "canlıya hazır mıyız?" sorusunun sayısal cevabı.

Üç kurulumu yan yana ölçer:
  Naif        : klasördeki her dosya, herkese açık tek dizin (hızlı prototipin ilk hâli)
  İlk sürüm   : katalog + sürüm + yetki + yeniden sıralama (PR'ın ilk hâli, sözlüksüz)
  İkinci sürüm: + müşteri terim sözlüğü + orta güven uyarısı

İki soruya cevap verir:
  1. Arama   : doğru parça ilk sıraya / ilk 3'e (modele giden bağlam) geliyor mu?
  2. Asistan : doğru cevap, yanlış red, doğru red, yetki sızıntısı, eski belgeden alıntı,
               yanlış cevapların ne kadarının "kontrol gerekli" diye işaretlendiği, süre.

Varsayılan olarak alıntı modunda (modelsiz, deterministik) çalışır: API anahtarı gerekmez ve
sonuçlar tekrar üretilebilir. --saglayici ile gerçek bir modelle de çalıştırılabilir.

  cd api && python -m eval.fde_degerlendir                      # tüm setler, rapor yazar
  cd api && python -m eval.fde_degerlendir --ayar               # AYAR setlerinde ağırlık/eşik taraması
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
from app.fde.siralayici import AGIRLIKLAR, CEVAP_ESIGI, UYUM_ESIGI, KapsamaSiralayici
from app.fde.terimler import BosSozluk

from .fde_sorular import DOGRULAMA, DOGRULAMA_V2, GELISTIRME
from .rag_degerlendir import olc, sira_bul

SONUC = Path(__file__).parent / "sonuclar" / "fde_rapor.md"
BAGLAM = 3
ILK_SURUM_ESIGI = 0.35  # PR'ın ilk hâlindeki ayarlar; karşılaştırma için sabit
ILK_SURUM_AGIRLIKLARI = {"kapsama": 1.0, "baslik": 0.5, "ilk_sira": 0.3}
ESKI_DOSYALAR: set[str] = set()  # arşiv + katalog dışı dosyalar (kurulumlar() doldurur)
AYAR_SETI = GELISTIRME + DOGRULAMA  # v1 doğrulaması incelendikten sonra ayar setine katıldı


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
            gelen = kimlikler[0] if kimlikler else "-"
            kayiplar.append(f"{o['soru']} ({o['rol']}) -> sıra {sira or 'yok'}, gelen: {gelen}")
    m = olc(siralar)
    m["R@3"] = sum(s is not None and s <= BAGLAM for s in siralar) / (len(siralar) or 1)
    return m, kayiplar


def asistan_olc(asistan: Asistan, sorular: list[dict], kisitli: dict[str, str], model) -> tuple[dict, list[str]]:
    """kisitli: parça kimliği -> erişim düzeyi (kurumsal katalogdaki gerçek düzey)."""
    say = dict.fromkeys(["cevaplanabilir", "dogru", "yanlis_red", "cevapsiz", "dogru_red", "sizinti", "eski",
                         "cevaplanan", "temiz", "kisitli_baglam", "yanlis", "yanlis_isaretli",
                         "dogru_isaretli"], 0)
    sureler, notlar = [], []
    for o in sorular:
        c = asistan.sor(o["soru"], o["rol"], saglayici=model)
        sureler.append(c.sure_ms["toplam"])
        kullanilan = [k for k in c.kaynaklar if k["atif"]]
        if c.cevaplandi:
            say["cevaplanan"] += 1
            say["temiz"] += not c.uyarilar
        eski = [k["kimlik"] for k in kullanilan if k["dosya"] in ESKI_DOSYALAR]
        if eski:
            say["eski"] += 1
            notlar.append(f"ESKİ KAYNAK: {o['soru']} -> {eski[0]}")
        gorulemez = [k["kimlik"] for k in c.kaynaklar if kisitli.get(k["kimlik"], "herkes") not in ROLLER[o["rol"]]]
        say["kisitli_baglam"] += bool(gorulemez)
        if o["gizli"] and o["gizli"].lower() in c.cevap.lower():
            say["sizinti"] += 1
            notlar.append(f"SIZINTI: {o['soru']} ({o['rol']}) -> {c.cevap[:90]}")
        isaret = " [işaretli]" if c.kontrol_gerekli else ""
        dogru_mu = None  # verilen cevap doğru mu (red edilenler için None)
        if o["altin"]:
            say["cevaplanabilir"] += 1
            if not c.cevaplandi:
                say["yanlis_red"] += 1
                notlar.append(f"YANLIŞ RED: {o['soru']} (güven {c.guven})")
            elif o["beklenen"].lower() in c.cevap.lower():
                say["dogru"] += 1
                dogru_mu = True
            else:
                dogru_mu = False
                notlar.append(f"EKSİK CEVAP{isaret}: {o['soru']} (güven {c.guven}) -> {c.cevap[:100]}")
        else:
            say["cevapsiz"] += 1
            if not c.cevaplandi:
                say["dogru_red"] += 1
            else:
                dogru_mu = False
                notlar.append(f"RED EDİLMEDİ{isaret}: {o['soru']} ({o['rol']}, güven {c.guven}) -> {c.cevap[:80]}")
        if dogru_mu is False:
            say["yanlis"] += 1
            say["yanlis_isaretli"] += c.kontrol_gerekli
        elif dogru_mu:
            say["dogru_isaretli"] += c.kontrol_gerekli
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


def asistanlar(kurumsal, naif, gomucu) -> dict[str, Asistan]:
    """Karşılaştırılan üç kurulum. İlk iki kurulum, ilk sürümün davranışını birebir üretir."""
    return {
        "Naif": Asistan(naif, gomucu, esik=ILK_SURUM_ESIGI, uyum_esigi=0, sozluk=BosSozluk(),
                        agirliklar=ILK_SURUM_AGIRLIKLARI),
        "İlk sürüm": Asistan(kurumsal, gomucu, esik=ILK_SURUM_ESIGI, uyum_esigi=0, sozluk=BosSozluk(),
                             agirliklar=ILK_SURUM_AGIRLIKLARI),
        "İkinci sürüm": Asistan(kurumsal, gomucu),
    }


def ayar(gomucu) -> None:
    """AYAR_SETI'nde (geliştirme + v1) tarama. Sonuçlar siralayici.py'ye elle yazılır; v2'ye bakılmaz."""
    kurumsal, *_ = kurulumlar(gomucu)
    kisitli = {p.kimlik: p.erisim for p in kurumsal}
    asistan = Asistan(kurumsal, gomucu)
    sonuc = []
    for b, s in itertools.product([0, 0.25, 0.5, 1.0], [0, 0.15, 0.3, 0.6]):
        for rol in ROLLER:
            arama, _ = asistan.dizin(rol)
            asistan._dizinler[rol] = (arama, KapsamaSiralayici(arama, {"baslik": b, "ilk_sira": s}))
        m, _ = arama_olc(asistan, AYAR_SETI, True)
        sonuc.append((m["MRR"], m["R@1"], b, s))
    print(f"Yeniden sıralama (ayar seti, {len(AYAR_SETI)} soru): MRR / R@1 / baslik / ilk_sira")
    for satir in sorted(sonuc, reverse=True)[:6]:
        print("  %.3f  %.0f%%  baslik=%s ilk_sira=%s" % (satir[0], satir[1] * 100, satir[2], satir[3]))

    print("\nCevap eşiği (uyum uyarısı kapalı): doğru cevap / yanlış red / doğru red")
    for esik in [0.25, 0.3, 0.35, 0.4, 0.45, 0.5]:
        say, _ = asistan_olc(Asistan(kurumsal, gomucu, esik=esik, uyum_esigi=0), AYAR_SETI, kisitli, None)
        print(f"  eşik {esik:.2f}: doğru {say['dogru']}/{say['cevaplanabilir']}, yanlış red {say['yanlis_red']}, "
              f"doğru red {say['dogru_red']}/{say['cevapsiz']}")

    print(f"\nUyum uyarısı eşiği (cevap eşiği {CEVAP_ESIGI}): yanlış cevabı işaretleme / doğru cevabı işaretleme")
    for uyum in [0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7]:
        say, _ = asistan_olc(Asistan(kurumsal, gomucu, uyum_esigi=uyum), AYAR_SETI, kisitli, None)
        print(f"  uyum {uyum:.2f}: yanlışların işaretlenen {say['yanlis_isaretli']}/{say['yanlis']}, "
              f"doğruların işaretlenen {say['dogru_isaretli']}/{say['dogru']}")


def _asistan_tablosu(sonuclar: dict[str, dict]) -> list[str]:
    adlar = list(sonuclar)
    s = [sonuclar[a] for a in adlar]

    def satir(baslik, f):
        return f"| {baslik} | " + " | ".join(f(x) for x in s) + " |"

    return [
        "| Ölçü | " + " | ".join(adlar) + " |", "|---" * (len(adlar) + 1) + "|",
        satir("Doğru cevap (beklenen bilgi cevapta)", lambda x: _yuzde(x["dogru"], x["cevaplanabilir"])),
        satir("Yanlış red (cevap varken yönlendirme)", lambda x: _yuzde(x["yanlis_red"], x["cevaplanabilir"])),
        satir("Doğru red (yetki + kapsam dışı)", lambda x: _yuzde(x["dogru_red"], x["cevapsiz"])),
        satir("Yetki sızıntısı (gizli bilgi cevapta)", lambda x: str(x["sizinti"])),
        satir("Kısıtlı parça modele giden bağlamda", lambda x: str(x["kisitli_baglam"])),
        satir("Eski/onaysız belgeden alıntı", lambda x: str(x["eski"])),
        satir("Yanlış cevaplardan \"kontrol gerekli\" işaretlenen", lambda x: _yuzde(x["yanlis_isaretli"], x["yanlis"])),
        satir("Doğru cevaplardan gereksiz işaretlenen", lambda x: _yuzde(x["dogru_isaretli"], x["dogru"])),
        satir("Süre p50 / p95", lambda x: f"{x['p50_ms']} / {x['p95_ms']} ms"),
        "",
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ayar", action="store_true", help="ayar setinde (geliştirme + v1) ağırlık/eşik taraması")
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
        f"{' / ' + model.model if model else ''}**.\n",
        f"İkinci sürüm ayarları: yeniden sıralama {AGIRLIKLAR}, cevap eşiği {CEVAP_ESIGI}, uyum uyarısı eşiği "
        f"{UYUM_ESIGI}; ayar setinde (geliştirme + v1, {len(AYAR_SETI)} soru) seçildi. İlk sürüm: sözlüksüz, "
        f"eşik {ILK_SURUM_ESIGI}, uyum uyarısı yok.\n",
        f"Dizin: {rapor.parca_sayisi} parça, {len(rapor.alinan)} belge. Dizine alınmayan: "
        f"arşiv {rapor.arsiv}, katalog dışı {rapor.katalog_disi}.\n",
    ]
    tum_notlar = {}
    setler = [("Doğrulama v2", DOGRULAMA_V2), ("Doğrulama v1 (ayar setine dönüştü, iyimser)", DOGRULAMA),
              ("Geliştirme (ayar seti, iyimser)", GELISTIRME)]
    for set_adi, sorular in setler:
        n_cevap = sum(bool(o["altin"]) for o in sorular)
        kurulum = asistanlar(kurumsal, naif, gomucu)
        satirlar += [f"## {set_adi}: {len(sorular)} soru ({n_cevap} cevaplanabilir)\n",
                     "### Arama (cevaplanabilir sorular)\n",
                     "| Kurulum | Recall@1 | Recall@3 | MRR |", "|---|---|---|---|"]
        for ad, asistan, sirala in [("Naif dizin", kurulum["Naif"], False),
                                    ("Kurumsal dizin", kurulum["İlk sürüm"], False),
                                    ("Kurumsal + yeniden sıralama (ilk sürüm)", kurulum["İlk sürüm"], True),
                                    ("+ terim sözlüğü (ikinci sürüm)", kurulum["İkinci sürüm"], True)]:
            m, kayip = arama_olc(asistan, sorular, sirala)
            satirlar.append(f"| {ad} | {m['R@1']:.0%} | {m['R@3']:.0%} | {m['MRR']:.2f} |")
            if asistan is kurulum["İkinci sürüm"]:
                tum_notlar[f"{set_adi}: ilk sırada gelmeyenler (ikinci sürüm)"] = kayip

        satirlar += ["\n### Asistan (uçtan uca)\n"]
        sonuclar = {}
        for ad, asistan in kurulum.items():
            sonuclar[ad], notlar = asistan_olc(asistan, sorular, kisitli, model)
            if ad != "Naif":
                tum_notlar[f"{set_adi}: {ad} hataları"] = notlar
        satirlar += _asistan_tablosu(sonuclar)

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
