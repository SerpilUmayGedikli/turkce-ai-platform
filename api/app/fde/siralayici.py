"""İkinci aşama: aday parçaları yeniden sıralama (rerank) ve "cevap var mı?" güveni.

İlk aşama (BM25 / hibrit) geniş bir aday listesi getirir; ikinci aşama ilk 10 adayı daha dikkatli
puanlar. Her aday için iki sinyal hesaplanır:

  kapsama   : sorunun önemli kavramlarının (IDF ağırlıklı, terim sözlüğüyle eş anlamlar dahil) ne kadarı
              parçada geçiyor. Modelsiz; ek farkına ve eş anlama karşı sözlük kadar dayanıklı.
  benzerlik : soru ile parçanın embedding kosinüs benzerliği (üçüncü sürüm). Yalnızca embedding modeli
              yüklüyse. Anlamı ölçer: "kıdem tazminatı" ile "kıdeme göre izin" kelimece örtüşür ama
              anlamca uzaktır.

  sıralama skoru = kapsama + w_başlık · başlık kapsaması + w_sıra / (1 + ilk aşama sırası) + w_anlam · benzerlik
  güven          = karışım · kapsama + (1 - karışım) · benzerlik      (embedding yoksa: kapsama)

Güven, "cevap yok" kararını (cevap eşiği) ve "kontrol gerekli" uyarısını (uyum eşiği) verir.

Ayarlar iki profilde tutulur (ayarlar.json, müşteri klasöründe):
  kelime : embedding yokken. İkinci sürümde ayar setinde seçildi, elle yazıldı.
  anlam  : embedding varken. `python -m eval.fde_degerlendir --ayar --yaz` ayar setinde ÖNCEDEN YAZILMIŞ
           bir kuralla seçip dosyaya yazar; doğrulama setine hiç bakmaz (bkz. eval/fde_degerlendir.py).

Çapraz kodlayıcı (BAAI/bge-reranker-v2-m3, ~570 MB) FDE_CAPRAZ=1 ile açılır; sıralamayı ona bırakır,
güven hesabı aynı kalır. Ölçülmedi.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..rag.arama import Arama
from ..rag.turkce import isle
from .katalog import MUSTERI_KLASORU
from .terimler import Kavram, Sozluk
from .terimler import yukle as sozluk_yukle

AYAR_DOSYASI = MUSTERI_KLASORU / "ayarlar.json"
ADAY_SAYISI = 10

# Kelime profili (ikinci sürüm), ayar setinde seçildi: geliştirme 25 + doğrulama v1 33 soru.
#  - Ağırlıklar: başlık 0.25 / ilk sıra 0.3 en iyisiydi (MRR 1.000; 0.5 / 0.3 ile 0.989: tek soru farkı).
#  - Cevap eşiği: kapsam dışı ve yetkisiz soruların hepsini reddeden en düşük eşik, 0.35.
#  - Uyum eşiği: ayar setinde tek yanlış cevap vardı; 0.45 onu işaretliyor, doğruların 7/45'ini de.
#    Tek örnekle seçildiği için zayıf temelli.
KELIME_PROFILI = {
    "agirliklar": {"kapsama": 1.0, "baslik": 0.25, "ilk_sira": 0.3, "anlam": 0.0},
    "karisim": 1.0, "cevap_esigi": 0.35, "uyum_esigi": 0.45,
}
# Geriye uyumluluk ve okunabilirlik için kelime profilinin değerleri ayrı adlarla da duruyor
AGIRLIKLAR = KELIME_PROFILI["agirliklar"]
CEVAP_ESIGI = KELIME_PROFILI["cevap_esigi"]
UYUM_ESIGI = KELIME_PROFILI["uyum_esigi"]


def profil(anlam: bool, dosya: Path | None = None) -> dict:
    """Kullanılacak ayar profili. Embedding varsa ve 'anlam' profili seçilmişse o, yoksa kelime profili."""
    dosya = dosya or AYAR_DOSYASI
    if anlam and dosya.exists():
        secilmis = json.loads(dosya.read_text(encoding="utf-8")).get("anlam")
        if secilmis:
            return {**secilmis, "agirliklar": {**KELIME_PROFILI["agirliklar"], **secilmis["agirliklar"]}}
    return KELIME_PROFILI


@dataclass(frozen=True)
class Puan:
    indeks: int                     # arama.parcalar içindeki sıra
    skor: float                     # sıralama skoru
    kapsama: float                  # sorunun IDF ağırlığının yüzde kaçı parçada geçiyor (0-1)
    benzerlik: float | None = None  # embedding kosinüs benzerliği (model yoksa None)
    guven: float = 0.0              # "cevap var mı?" kararının dayandığı değer


class KapsamaSiralayici:
    ad = "kapsama"

    def __init__(self, arama: Arama, agirliklar: dict[str, float] | None = None,
                 sozluk: Sozluk | None = None, karisim: float = 1.0) -> None:
        self.arama = arama
        self.agirlik = {**AGIRLIKLAR, **(agirliklar or {})}
        self.karisim = karisim
        self.sozluk = sozluk if sozluk is not None else sozluk_yukle()
        self.idf = arama.bm25["on5"].idf
        # Dizinde hiç geçmeyen kelime en nadir kelime kadar önemlidir: "kreş" geçmiyorsa
        # "şirket kreş desteği" sorusunun asıl konusu kapsanmamış demektir.
        self.bilinmeyen = max(self.idf.values(), default=1.0)
        self._terimler = [set(isle(p.tam_metin, "on5")) for p in arama.parcalar]
        self._baslik = [set(isle(f"{p.belge} {p.baslik}", "on5")) for p in arama.parcalar]

    def _agirlik(self, k: Kavram) -> float:
        return sum(self.idf.get(t, self.bilinmeyen) for t in k.terimler)

    def _oran(self, kavramlar: list[Kavram], terimler: set[str]) -> float:
        toplam = sum(self._agirlik(k) for k in kavramlar)
        return sum(self._agirlik(k) for k in kavramlar if k.kapsar(terimler)) / toplam if toplam else 0.0

    def _benzerlikler(self, sorgu: str, adaylar: list[int]) -> list[float | None]:
        vektorler = getattr(self.arama, "vektorler", None)
        if vektorler is None or not adaylar or (self.agirlik.get("anlam", 0) == 0 and self.karisim >= 1):
            return [None] * len(adaylar)
        soru = self.arama.gomucu([sorgu])[0]
        return [float(vektorler[i] @ soru) for i in adaylar]

    def sirala(self, sorgu: str, adaylar: list[int]) -> list[Puan]:
        kavramlar = self.sozluk.kavramlar(sorgu)
        puanlar = []
        for sira, (i, cos) in enumerate(zip(adaylar, self._benzerlikler(sorgu, adaylar), strict=True)):
            kapsama = self._oran(kavramlar, self._terimler[i])
            skor = (self.agirlik["kapsama"] * kapsama
                    + self.agirlik["baslik"] * self._oran(kavramlar, self._baslik[i])
                    + self.agirlik["ilk_sira"] / (1 + sira)
                    + (self.agirlik.get("anlam", 0) * cos if cos is not None else 0.0))
            guven = kapsama if cos is None else self.karisim * kapsama + (1 - self.karisim) * cos
            puanlar.append(Puan(i, skor, kapsama, cos, guven))
        return sorted(puanlar, key=lambda p: -p.skor)


class CaprazSiralayici(KapsamaSiralayici):
    """Sıralamayı çapraz kodlayıcıya bırakır; güven hesabı aynı kalır."""

    ad = "capraz"
    MODEL = "BAAI/bge-reranker-v2-m3-int8"

    def __init__(self, arama: Arama, puanlayici=None, sozluk: Sozluk | None = None, **ayar) -> None:
        super().__init__(arama, sozluk=sozluk, **ayar)
        self._puanla = puanlayici or _capraz_model(self.MODEL)

    def sirala(self, sorgu: str, adaylar: list[int]) -> list[Puan]:
        temel = {p.indeks: p for p in super().sirala(sorgu, adaylar)}
        metinler = [self.arama.parcalar[i].tam_metin for i in adaylar]
        skorlar = list(self._puanla(sorgu, metinler))
        return sorted((Puan(i, float(s), temel[i].kapsama, temel[i].benzerlik, temel[i].guven)
                       for i, s in zip(adaylar, skorlar, strict=True)), key=lambda p: -p.skor)


@lru_cache(maxsize=1)
def _capraz_model(model: str):
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    from ..rag.vektor import onbellek

    motor = TextCrossEncoder(model_name=model, cache_dir=str(onbellek() / "modeller"))
    return lambda sorgu, metinler: motor.rerank(sorgu, metinler)


def olustur(arama: Arama, ad: str | None = None, sozluk: Sozluk | None = None,
            agirliklar: dict[str, float] | None = None, karisim: float = 1.0) -> KapsamaSiralayici:
    ad = ad or ("capraz" if os.getenv("FDE_CAPRAZ") == "1" else "kapsama")
    if ad == "capraz":
        try:
            return CaprazSiralayici(arama, sozluk=sozluk, agirliklar=agirliklar, karisim=karisim)
        except Exception:  # paket/model yok: modelsiz sıralayıcıyla devam
            pass
    return KapsamaSiralayici(arama, agirliklar, sozluk, karisim)
