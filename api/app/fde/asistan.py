"""Kurumsal bilgi asistanı: bir sorunun baştan sona yolu.

  soru + rol
   1. KVKK   : soru maskelenir (modele giden her metin gibi)
   2. yetki  : yalnızca rolün görebildiği parçalarla kurulmuş dizin kullanılır
   3. arama  : hibrit (BM25 ilk 5 harf + embedding, RRF); embedding yoksa BM25 -> ilk 10 aday
   4. sırala : adaylar yeniden sıralanır; güven = kelime kapsaması (+ embedding varsa anlam benzerliği)
   5. karar  : güven eşiğin altındaysa model ÇAĞRILMAZ, kullanıcı yönlendirilir
   6. cevap  : en iyi 3 parça numaralı kaynak olarak modele verilir (ya da alıntı modu)
   7. denetim: her cümle kaynağına dayanıyor mu, sayılar kaynakta var mı
  -> cevap + kaynaklar (dosya, sürüm, sahip) + uyarılar + iz (hangi parça hangi puanla geldi)

"Cevap yok" mesajı yetki ve kapsam dışı durumlarında AYNIDIR: kısıtlı bir belgenin varlığı da
bilgidir ("bu konuda belge var ama göremezsin" demek, zam bütçesinin hazırlandığını söyler).
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

from ..kvkk import Maskeleyici
from ..rag.arama import Arama
from ..rag.turkce import isle
from ..rag.vektor import Gomucu
from . import saglayici as saglayici_modulu
from .denetim import cumleler, denetle
from .katalog import KParca, gorunur, yukle
from .siralayici import ADAY_SAYISI, KapsamaSiralayici, olustur, profil
from .terimler import Sozluk
from .terimler import yukle as sozluk_yukle

kayit = logging.getLogger("fde")

YONLENDIRME = ("Bu soru için erişebildiğim şirket belgelerinde bir cevap bulamadım. Talebinizi İK Portalı "
               "ya da BT destek kanalı üzerinden iletmenizi öneririm.")
SISTEM = (
    "Sen Pusula Lojistik çalışanlarının sorularını şirket belgelerinden cevaplayan bir asistansın. "
    "Yalnızca KAYNAKLAR bölümündeki bilgiyi kullan; genel bilgi ya da tahmin ekleme. "
    "Her cümlenin sonuna dayandığı kaynağın numarasını [1] biçiminde yaz. "
    "Kaynaklar soruyu cevaplamıyorsa yalnızca KAYNAKTA_YOK yaz. "
    "Cevabı 1-3 kısa cümleyle ve Türkçe ver. [TCKN_1] gibi etiketleri aynen koru."
)
KAYNAKTA_YOK = "KAYNAKTA_YOK"
_VARSAYILAN = object()


@dataclass
class Cevap:
    cevap: str
    cevaplandi: bool
    rol: str
    guven: float
    kaynaklar: list[dict[str, Any]] = field(default_factory=list)
    uyarilar: list[str] = field(default_factory=list)
    kontrol_gerekli: bool = False
    saglayici: str = "cevrimdisi"
    sure_ms: dict[str, int] = field(default_factory=dict)
    iz: list[dict[str, Any]] = field(default_factory=list)
    maskelenen: dict[str, int] = field(default_factory=dict)
    soru_maskeli: str = ""  # pilot kaydına yalnızca bu yazılır


def _atif(cumle: str, n: int) -> str:
    """'... 10 iş günü devredilebilir.' -> '... 10 iş günü devredilebilir [1].'"""
    cumle = cumle.strip()
    return f"{cumle[:-1]} [{n}]{cumle[-1]}" if cumle[-1:] in ".!?" else f"{cumle} [{n}]."


ALINTI_CUMLE = 3


def alinti(soru: str, parca: KParca, idf: dict[str, float]) -> str:
    """Modelsiz cevap: en ilgili parçanın kendisi, kaynağıyla.

    Politika bölümleri kısa (2-3 cümle) ve cümleler birbirine bağlı ("Devreden günler..." cümlesi
    "en fazla 10 iş günü" cümlesi olmadan eksik kalır), bu yüzden kısa bölüm bütün olarak alıntılanır.
    Daha uzun bölümde soruyla en çok örtüşen 3 cümle, belgedeki sırasıyla verilir.
    """
    adaylar = cumleler(parca.metin)
    if len(adaylar) > ALINTI_CUMLE:
        sorgu = set(isle(soru, "on5"))
        puan = [sum(idf.get(t, 0.0) for t in sorgu & set(isle(c, "on5"))) for c in adaylar]
        en_iyi = sorted(range(len(adaylar)), key=lambda i: -puan[i])[:ALINTI_CUMLE]
        adaylar = [adaylar[i] for i in sorted(en_iyi)]
    return " ".join(_atif(c, 1) for c in adaylar)


class Asistan:
    def __init__(self, parcalar: list[KParca], gomucu: Gomucu | None = None,
                 siralayici: str | None = None, yontem: str = "hibrit-on5",
                 baglam: int = 3, esik: float | None = None, uyum_esigi: float | None = None,
                 sozluk: Sozluk | None = None, agirliklar: dict[str, float] | None = None,
                 karisim: float | None = None, ayar: dict | None = None) -> None:
        """Verilmeyen ayarlar profilden gelir: embedding varsa 'anlam', yoksa 'kelime' (siralayici.profil)."""
        self.parcalar, self.gomucu, self.yontem = parcalar, gomucu, yontem
        self.ayar = ayar or profil(gomucu is not None)
        self.siralayici_adi, self.baglam = siralayici, baglam
        self.esik = self.ayar["cevap_esigi"] if esik is None else esik
        self.uyum_esigi = self.ayar["uyum_esigi"] if uyum_esigi is None else uyum_esigi
        self.agirliklar = self.ayar["agirliklar"] if agirliklar is None else agirliklar
        self.karisim = self.ayar["karisim"] if karisim is None else karisim
        self.sozluk = sozluk if sozluk is not None else sozluk_yukle()
        self._dizinler: dict[str, tuple[Arama, KapsamaSiralayici]] = {}

    def dizin(self, rol: str) -> tuple[Arama, KapsamaSiralayici]:
        if rol not in self._dizinler:
            arama = Arama(gorunur(self.parcalar, rol), self.gomucu)
            self._dizinler[rol] = (arama, olustur(arama, self.siralayici_adi, self.sozluk, self.agirliklar,
                                                   self.karisim))
        return self._dizinler[rol]

    def getir(self, soru: str, rol: str, yeniden_sirala: bool = True):
        """(arama, puanlar) döner. yeniden_sirala=False: ilk aşamanın sırası (değerlendirme için)."""
        arama, siralayici = self.dizin(rol)
        # İlk aşama sözlükle genişletilmiş soruyla arar; sıralama ve güven kavramlarla hesaplanır
        adaylar = arama.sirala(self.sozluk.genislet(soru), self.yontem)[:ADAY_SAYISI]
        puanlar = siralayici.sirala(soru, adaylar)
        if not yeniden_sirala:
            sira = {i: n for n, i in enumerate(adaylar)}
            puanlar.sort(key=lambda p: sira[p.indeks])
        return arama, puanlar

    def sor(self, soru: str, rol: str = "calisan", saglayici=_VARSAYILAN) -> Cevap:
        t0 = time.perf_counter()
        model = saglayici_modulu.sec() if saglayici is _VARSAYILAN else saglayici
        kalkan = Maskeleyici()
        maskeli_soru = kalkan.maskele(soru)

        arama, puanlar = self.getir(soru, rol)  # arama yerelde: gerçek metinle yapılabilir
        t_arama = time.perf_counter()
        guven = puanlar[0].guven if puanlar else 0.0
        iz = [{"kimlik": arama.parcalar[p.indeks].kimlik, "skor": round(p.skor, 3),
               "kapsama": round(p.kapsama, 3),
               "benzerlik": None if p.benzerlik is None else round(p.benzerlik, 3)} for p in puanlar[:5]]
        sonuc = Cevap(YONLENDIRME, False, rol, round(guven, 3), iz=iz,
                      saglayici=getattr(model, "ad", "cevrimdisi"))

        if guven >= self.esik:
            secilen = [arama.parcalar[p.indeks] for p in puanlar[: self.baglam]]
            metin, uyarilar = self._cevapla(soru, maskeli_soru, secilen, model, kalkan, arama)
            if metin and KAYNAKTA_YOK not in metin:
                sonuc.cevap, sonuc.cevaplandi = metin, True
                sonuc.uyarilar = uyarilar + denetle(metin, [p.metin for p in secilen])
                if guven < self.uyum_esigi:
                    # Orta güven bandı: kaynak sorunun bir kısmını karşılamıyor. Denetim, cevabın
                    # kaynağa sadık olup olmadığını ölçer; doğru kaynağın seçilip seçilmediğini değil.
                    sonuc.uyarilar.append(f"Düşük güven ({guven:.2f}): kaynak sorunun tamamını karşılamıyor, "
                                          "cevabı kaynakla karşılaştırın")
                sonuc.kontrol_gerekli = bool(sonuc.uyarilar)
                atiflar = {int(n) for n in re.findall(r"\[(\d+)\]", metin)}
                sonuc.kaynaklar = [
                    {"no": n, "kimlik": p.kimlik, "belge": p.belge, "bolum": p.baslik, "dosya": p.kaynak,
                     "surum": p.surum, "sahip": p.sahip, "atif": n in atiflar}
                    for n, p in enumerate(secilen, 1)
                ]
            if uyarilar and "alıntı modunda" in uyarilar[0]:
                sonuc.saglayici = "cevrimdisi (yedek)"

        t_son = time.perf_counter()
        sonuc.sure_ms = {"arama": int((t_arama - t0) * 1000), "cevap": int((t_son - t_arama) * 1000),
                         "toplam": int((t_son - t0) * 1000)}
        sonuc.maskelenen = dict(kalkan.istatistik)
        sonuc.soru_maskeli = maskeli_soru
        kayit.info(json.dumps({  # gözlemlenebilirlik: maskeli soru, karar, kaynaklar, süre
            "soru": maskeli_soru, "rol": rol, "cevaplandi": sonuc.cevaplandi, "guven": sonuc.guven,
            "kaynaklar": [k["kimlik"] for k in sonuc.kaynaklar if k["atif"]],
            "uyari": len(sonuc.uyarilar), "saglayici": sonuc.saglayici, "sure_ms": sonuc.sure_ms,
        }, ensure_ascii=False))
        return sonuc

    def _cevapla(self, soru, maskeli_soru, secilen, model, kalkan, arama) -> tuple[str, list[str]]:
        idf = arama.bm25["on5"].idf
        if model is None:
            return alinti(soru, secilen[0], idf), []
        kaynaklar = "\n\n".join(
            f"[{n}] {p.belge} › {p.baslik} (sürüm {p.surum})\n{kalkan.maskele(p.metin)}"
            for n, p in enumerate(secilen, 1)
        )
        try:
            metin = model.tamamla(SISTEM, f"KAYNAKLAR:\n{kaynaklar}\n\nSORU: {maskeli_soru}")
        except saglayici_modulu.SaglayiciHatasi as e:
            # Model yoksa servis durmaz: alıntı moduna düşer ve bunu açıkça söyler
            return alinti(soru, secilen[0], idf), [f"Modele ulaşılamadı, alıntı modunda cevaplandı ({e})"]
        return kalkan.geri_yukle(metin.strip()), []


@lru_cache(maxsize=1)
def varsayilan() -> Asistan:
    """Servisin kullandığı asistan. Embedding yüklenemezse BM25 ile çalışır."""
    parcalar, _ = yukle()
    try:
        from ..rag.vektor import fastembed_gomucu

        gomucu = fastembed_gomucu()
        gomucu(["deneme"])
    except Exception:  # paket yok, model indirilemedi vb.
        gomucu = None
    return Asistan(parcalar, gomucu)


def sozluk(c: Cevap) -> dict[str, Any]:
    return asdict(c)
