"""FDE vakası değerlendirmesi: müşteriye "canlıya hazır mıyız?" sorusunun sayısal cevabı.

Kurulumları yan yana ölçer:
  Naif          : klasördeki her dosya, herkese açık tek dizin (hızlı prototipin ilk hâli)
  İlk sürüm     : katalog + sürüm + yetki + yeniden sıralama (sözlüksüz)
  İkinci sürüm  : + müşteri terim sözlüğü + orta güven uyarısı (güven = kelime kapsaması)
  Üçüncü sürüm  : + anlam benzerliği sıralamada ve güvende (yalnızca embedding modeli yüklüyse)

İki soruya cevap verir:
  1. Arama   : doğru parça ilk sıraya / ilk 3'e (modele giden bağlam) geliyor mu?
  2. Asistan : doğru cevap, yanlış red, doğru red, yetki sızıntısı, eski belgeden alıntı,
               yanlış cevapların ne kadarının "kontrol gerekli" diye işaretlendiği, süre.

Varsayılan olarak alıntı modunda (modelsiz, deterministik) çalışır: API anahtarı gerekmez ve
sonuçlar tekrar üretilebilir. --saglayici ile gerçek bir modelle de çalıştırılabilir.

  cd api && python -m eval.fde_degerlendir                      # tüm setler, rapor yazar
  cd api && python -m eval.fde_degerlendir --ayar               # ayar setinde tarama (yazmaz, yazdırır)
  cd api && python -m eval.fde_degerlendir --ayar --yaz         # embedding varsa 'anlam' profilini seçip
                                                                # data/fde/pusula/ayarlar.json'a yazar
  cd api && python -m eval.fde_degerlendir --saglayici openai   # model cevaplarıyla
  cd api && python -m eval.fde_degerlendir --saglayici gemini --set v3 --kurulum ucuncu   # az çağrıyla
  cd api && python -m eval.fde_degerlendir --pilot eval/sonuclar/pilot_adaylar.csv   # etiketli pilot soruları
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
from datetime import date
from pathlib import Path

from app.fde import saglayici as saglayici_modulu
from app.fde import siralayici
from app.fde.asistan import Asistan, alinti
from app.fde.katalog import ROLLER, yukle
from app.fde.siralayici import KELIME_PROFILI, KapsamaSiralayici, profil
from app.fde.terimler import BosSozluk

from .fde_sorular import DOGRULAMA, DOGRULAMA_V2, DOGRULAMA_V3, GELISTIRME
from .rag_degerlendir import olc, sira_bul

SONUC = Path(__file__).parent / "sonuclar" / "fde_rapor.md"
BAGLAM = 3
ILK_SURUM_ESIGI = 0.35  # PR'ın ilk hâlindeki ayarlar; karşılaştırma için sabit
ILK_SURUM_AGIRLIKLARI = {"kapsama": 1.0, "baslik": 0.5, "ilk_sira": 0.3}
ESKI_DOSYALAR: set[str] = set()  # arşiv + katalog dışı dosyalar (kurulumlar() doldurur)
AYAR_SETI_V2 = GELISTIRME + DOGRULAMA  # ikinci sürümün ayar seti (kelime profili bununla seçildi)
AYAR_SETI = GELISTIRME + DOGRULAMA + DOGRULAMA_V2  # üçüncü sürüm: v1 ve v2 incelendikten sonra ayar setinde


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
                         "dogru_isaretli", "yedek"], 0)
    sureler, notlar = [], []
    for o in sorular:
        c = asistan.sor(o["soru"], o["rol"], saglayici=model)
        sureler.append(c.sure_ms["toplam"])
        if "yedek" in c.saglayici:  # model hata verdi, alıntı moduna düştü: ölçüm modeli yansıtmaz
            say["yedek"] += 1
            notlar.append(f"MODEL HATASI (alıntıya düştü): {o['soru']} -> {c.uyarilar[0][:120]}")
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
    """Karşılaştırılan kurulumlar. İlk iki kurulum ilk sürümün davranışını birebir üretir."""
    ilk = {"agirliklar": ILK_SURUM_AGIRLIKLARI, "karisim": 1.0, "cevap_esigi": ILK_SURUM_ESIGI, "uyum_esigi": 0}
    kurulum = {
        "Naif": Asistan(naif, gomucu, sozluk=BosSozluk(), ayar=ilk),
        "İlk sürüm": Asistan(kurumsal, gomucu, sozluk=BosSozluk(), ayar=ilk),
        "İkinci sürüm": Asistan(kurumsal, gomucu, ayar=KELIME_PROFILI),
    }
    if gomucu is not None and profil(True) is not KELIME_PROFILI:
        kurulum["Üçüncü sürüm"] = Asistan(kurumsal, gomucu, ayar=profil(True))
    return kurulum


def ayar(gomucu) -> None:
    """Kelime profili taraması (ikinci sürüm, ayar seti v2). Sonuçlar siralayici.py'ye elle yazılmıştı."""
    kurumsal, *_ = kurulumlar(gomucu)
    kisitli = {p.kimlik: p.erisim for p in kurumsal}
    asistan = Asistan(kurumsal, None, ayar=KELIME_PROFILI)
    sonuc = []
    for b, s in itertools.product([0, 0.25, 0.5, 1.0], [0, 0.15, 0.3, 0.6]):
        for rol in ROLLER:
            arama, _ = asistan.dizin(rol)
            asistan._dizinler[rol] = (arama, KapsamaSiralayici(arama, {"baslik": b, "ilk_sira": s}))
        m, _ = arama_olc(asistan, AYAR_SETI_V2, True)
        sonuc.append((m["MRR"], m["R@1"], b, s))
    print(f"Yeniden sıralama (ayar seti v2, {len(AYAR_SETI_V2)} soru): MRR / R@1 / baslik / ilk_sira")
    for satir in sorted(sonuc, reverse=True)[:6]:
        print("  %.3f  %.0f%%  baslik=%s ilk_sira=%s" % (satir[0], satir[1] * 100, satir[2], satir[3]))

    print("\nCevap eşiği (uyum uyarısı kapalı): doğru cevap / yanlış red / doğru red")
    for esik in [0.25, 0.3, 0.35, 0.4, 0.45, 0.5]:
        say, _ = asistan_olc(Asistan(kurumsal, None, esik=esik, uyum_esigi=0, ayar=KELIME_PROFILI),
                             AYAR_SETI_V2, kisitli, None)
        print(f"  eşik {esik:.2f}: doğru {say['dogru']}/{say['cevaplanabilir']}, yanlış red {say['yanlis_red']}, "
              f"doğru red {say['dogru_red']}/{say['cevapsiz']}")


# ---------------------------------------------------------------- üçüncü sürüm: otomatik ayar
ANLAM_AGIRLIKLARI = [0.0, 0.5, 1.0]
KARISIMLAR = [0.0, 0.25, 0.5, 0.75, 1.0]
ESIKLER = [round(0.10 + 0.025 * i, 3) for i in range(33)]  # 0.10 ... 0.90
GEREKSIZ_ISARET_SINIRI = 0.15


def _soru_olcumleri(asistan: Asistan, sorular: list[dict]) -> list[dict]:
    """Her soru için en iyi parçanın kapsaması, benzerliği ve alıntı cevabının doğruluğu.
    Eşikler bu değerlerden hesaplanır; aramayı her eşik için yeniden çalıştırmaya gerek kalmaz."""
    olcum = []
    for o in sorular:
        arama, puanlar = asistan.getir(o["soru"], o["rol"])
        en = puanlar[0] if puanlar else None
        dogru = False
        if o["altin"] and en is not None:
            cevap = alinti(o["soru"], arama.parcalar[en.indeks], arama.bm25["on5"].idf)
            dogru = o["beklenen"].lower() in cevap.lower()
        olcum.append({"cevaplanabilir": bool(o["altin"]), "dogru": dogru,
                      "kapsama": en.kapsama if en else 0.0, "benzerlik": (en.benzerlik or 0.0) if en else 0.0})
    return olcum


def anlam_profili_sec(gomucu, sorular: list[dict]) -> tuple[dict, list[str]]:
    """Üçüncü sürümün ayarlarını ÖNCEDEN YAZILMIŞ kuralla seçer. Doğrulama v3 bu fonksiyona girmez.

    Kural:
      1. (anlam ağırlığı, karışım, cevap eşiği) üçlüsünden, ayar setinde
         doğru cevap oranı + doğru red oranı en yüksek olan seçilir. Eşitlikte: doğru cevabı çok olan,
         sonra küçük anlam ağırlığı, sonra büyük karışım (kelimeye yakın), sonra küçük eşik.
      2. Uyum eşiği, cevap eşiği ile +0.30 arasından: doğru cevapların en fazla %15'ini gereksiz
         işaretleyen eşikler içinde yanlış cevapları en çok işaretleyen; eşitlikte küçük olan.
    """
    kurumsal, _ = yukle(mod="kurumsal")
    n_cev = sum(o["altin"] is not None for o in sorular)
    n_red = len(sorular) - n_cev
    adaylar, satirlar = [], []
    for a in ANLAM_AGIRLIKLARI:
        asistan = Asistan(kurumsal, gomucu, ayar={**KELIME_PROFILI, "karisim": 0.0,
                                                  "agirliklar": {**KELIME_PROFILI["agirliklar"], "anlam": a}})
        olcum = _soru_olcumleri(asistan, sorular)
        for w, esik in itertools.product(KARISIMLAR, ESIKLER):
            guven = [w * x["kapsama"] + (1 - w) * x["benzerlik"] for x in olcum]
            dogru = sum(x["dogru"] and g >= esik for x, g in zip(olcum, guven, strict=True))
            dogru_red = sum(not x["cevaplanabilir"] and g < esik for x, g in zip(olcum, guven, strict=True))
            skor = dogru / n_cev + dogru_red / n_red
            adaylar.append(((-skor, -dogru, a, -w, esik), a, w, esik, dogru, dogru_red, olcum, guven))
    adaylar.sort(key=lambda x: x[0])
    _, a, w, esik, dogru, dogru_red, olcum, guven = adaylar[0]

    uyumlar = []
    for uyum in [round(esik + 0.025 * i, 3) for i in range(13)]:
        verilen = [(x, g) for x, g in zip(olcum, guven, strict=True) if g >= esik]
        yanlis = [g for x, g in verilen if not x["dogru"]]
        dogrular = [g for x, g in verilen if x["dogru"]]
        gereksiz = sum(g < uyum for g in dogrular) / (len(dogrular) or 1)
        if gereksiz <= GEREKSIZ_ISARET_SINIRI:
            uyumlar.append((-sum(g < uyum for g in yanlis), uyum, len(yanlis), gereksiz))
    uyumlar.sort()
    yakalanan, uyum, n_yanlis, gereksiz = (-uyumlar[0][0], uyumlar[0][1], uyumlar[0][2], uyumlar[0][3]) \
        if uyumlar else (0, esik, 0, 0.0)

    satirlar.append(f"Seçilen: anlam ağırlığı {a}, karışım {w}, cevap eşiği {esik}, uyum eşiği {uyum}")
    satirlar.append(f"Ayar setinde ({len(sorular)} soru): doğru cevap {dogru}/{n_cev}, doğru red {dogru_red}/{n_red}, "
                    f"yanlış cevaplardan işaretlenen {yakalanan}/{n_yanlis}, doğrulardan gereksiz işaret {gereksiz:.0%}")
    satirlar.append("En iyi 5 aday (skor, anlam, karışım, eşik, doğru, doğru red):")
    for anahtar, a_, w_, e_, d_, r_, *_ in adaylar[:5]:
        satirlar.append(f"  {-anahtar[0]:.3f}  anlam={a_}  karışım={w_}  eşik={e_}  doğru={d_}  red={r_}")
    secim = {"agirliklar": {"anlam": a}, "karisim": w, "cevap_esigi": esik, "uyum_esigi": uyum,
             "ayar_seti": {"soru": len(sorular), "dogru_cevap": dogru, "cevaplanabilir": n_cev,
                           "dogru_red": dogru_red, "cevapsiz": n_red}}
    return secim, satirlar


def anlam_ayari(gomucu, yaz: bool) -> None:
    if gomucu is None:
        print("Embedding modeli yüklenemedi: 'anlam' profili seçilemez. Kelime profili taraması:\n")
        return ayar(None)
    secim, satirlar = anlam_profili_sec(gomucu, AYAR_SETI)
    print("\n".join(satirlar))
    if yaz:
        from app.rag.vektor import VARSAYILAN_MODEL

        veri = {"aciklama": "Üçüncü sürüm ayarları. eval/fde_degerlendir.py --ayar --yaz tarafından ayar setinde "
                            "(geliştirme + v1 + v2) önceden yazılmış kuralla seçildi; doğrulama v3'e bakılmadı.",
                "model": VARSAYILAN_MODEL, "tarih": date.today().isoformat(), "anlam": secim}
        siralayici.AYAR_DOSYASI.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nYazıldı -> {siralayici.AYAR_DOSYASI}")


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
        satir("Modele ulaşılamayan (alıntı moduna düşen)", lambda x: str(x["yedek"])),
        "",
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ayar", action="store_true", help="ayar setinde (geliştirme + v1) ağırlık/eşik taraması")
    ap.add_argument("--saglayici", default="cevrimdisi", help="cevrimdisi | openai | anthropic | ollama | gateway")
    ap.add_argument("--yaz", action="store_true", help="--ayar ile: seçilen anlam profilini ayarlar.json'a yaz")
    ap.add_argument("--set", choices=["hepsi", "v3", "v2", "v1", "gelistirme"], default="hepsi",
                    help="yalnızca bir set (model modunda çağrı sayısını düşürür)")
    ap.add_argument("--kurulum", nargs="+", choices=["naif", "ilk", "ikinci", "ucuncu"],
                    help="yalnızca bu kurulumlar (varsayılan: hepsi)")
    ap.add_argument("--pilot", type=Path, help="etiketli pilot CSV'si (eval/fde_pilot.py); raporda ilk set olur")
    ap.add_argument("--embedding-yok", action="store_true", help="embedding modelini hiç deneme (BM25)")
    args = ap.parse_args()
    gomucu = None if args.embedding_yok else _gomucu()
    if args.ayar:
        return anlam_ayari(gomucu, args.yaz)

    model = saglayici_modulu.sec(args.saglayici)
    kurumsal, naif, kisitli, rapor = kurulumlar(gomucu)
    ilk = "hibrit (BM25 ilk 5 harf + embedding)" if gomucu else "BM25 ilk 5 harf (embedding yüklenemedi)"
    satirlar = [
        "# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı\n",
        f"İlk aşama arama: **{ilk}**. Cevap: **{getattr(model, 'ad', 'alıntı modu (modelsiz)')}"
        f"{' / ' + model.model if model else ''}**.\n",
        f"İkinci sürüm (kelime profili): {KELIME_PROFILI}; ayar setinde (geliştirme + v1, {len(AYAR_SETI_V2)} soru) "
        f"seçildi. İlk sürüm: sözlüksüz, eşik {ILK_SURUM_ESIGI}, uyum uyarısı yok.\n",
        (f"Üçüncü sürüm (anlam profili, ayarlar.json): {profil(True)}; ayar setinde (geliştirme + v1 + v2, "
         f"{len(AYAR_SETI)} soru) otomatik seçildi.\n" if gomucu and profil(True) is not KELIME_PROFILI else
         "Üçüncü sürüm ölçülmedi: embedding modeli yok ya da ayarlar.json'da 'anlam' profili seçilmemiş "
         "(python -m eval.fde_degerlendir --ayar --yaz).\n"),
        f"Dizin: {rapor.parca_sayisi} parça, {len(rapor.alinan)} belge. Dizine alınmayan: "
        f"arşiv {rapor.arsiv}, katalog dışı {rapor.katalog_disi}.\n",
    ]
    tum_notlar = {}
    setler = [("Doğrulama v3", DOGRULAMA_V3), ("Doğrulama v2 (üçüncü sürümde ayar seti)", DOGRULAMA_V2),
              ("Doğrulama v1 (ayar seti, iyimser)", DOGRULAMA), ("Geliştirme (ayar seti, iyimser)", GELISTIRME)]
    secim = {"v3": "Doğrulama v3", "v2": "Doğrulama v2", "v1": "Doğrulama v1", "gelistirme": "Geliştirme"}
    if args.set != "hepsi":
        setler = [(ad, s) for ad, s in setler if ad.startswith(secim[args.set])]
    if args.pilot:
        from .fde_pilot import etiketli_set

        setler.insert(0, (f"Pilot soruları ({args.pilot.name})", etiketli_set(args.pilot)))
    for set_adi, sorular in setler:
        n_cevap = sum(bool(o["altin"]) for o in sorular)
        kurulum = asistanlar(kurumsal, naif, gomucu)
        if args.kurulum:
            adlar = {"naif": "Naif", "ilk": "İlk sürüm", "ikinci": "İkinci sürüm", "ucuncu": "Üçüncü sürüm"}
            istenen = {adlar[k] for k in args.kurulum}
            if "Üçüncü sürüm" in istenen and "Üçüncü sürüm" not in kurulum:
                raise SystemExit("Üçüncü sürüm için embedding modeli ve ayarlar.json'da 'anlam' profili gerekli.")
            kurulum = {ad: a for ad, a in kurulum.items() if ad in istenen}
        satirlar += [f"## {set_adi}: {len(sorular)} soru ({n_cevap} cevaplanabilir)\n",
                     "### Arama (cevaplanabilir sorular)\n",
                     "| Kurulum | Recall@1 | Recall@3 | MRR |", "|---|---|---|---|"]
        aramalar = [(ad, kurulum[k], sirala) for ad, k, sirala in [
            ("Naif dizin", "Naif", False), ("Kurumsal dizin", "İlk sürüm", False),
            ("Kurumsal + yeniden sıralama (ilk sürüm)", "İlk sürüm", True),
            ("+ terim sözlüğü (ikinci sürüm)", "İkinci sürüm", True),
            ("+ anlam benzerliği (üçüncü sürüm)", "Üçüncü sürüm", True)] if k in kurulum]
        son = aramalar[-1][1]
        for ad, asistan, sirala in aramalar:
            m, kayip = arama_olc(asistan, sorular, sirala)
            satirlar.append(f"| {ad} | {m['R@1']:.0%} | {m['R@3']:.0%} | {m['MRR']:.2f} |")
            if asistan is son and sirala:
                tum_notlar[f"{set_adi}: ilk sırada gelmeyenler (son sürüm)"] = kayip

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
