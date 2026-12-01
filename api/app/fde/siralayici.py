"""İkinci aşama: aday parçaları yeniden sıralama (rerank) ve "cevap var mı?" güveni.

İlk aşama (BM25 / hibrit) geniş bir aday listesi getirir; ikinci aşama ilk 10 adayı daha dikkatli
puanlar. Ana RAG raporunda "reranker" yol haritasında açık bir maddeydi.

İki seçenek var:

  kapsama : modelsiz. Sorunun önemli kelimelerinin (IDF ağırlıklı, Türkçe "ilk 5 harf" terimleri)
            ne kadarı parçada ve başlığında geçiyor? İlk aşamanın sırası da küçük bir ağırlıkla
            hesaba katılır. Ağırlıklar GELISTIRME setinde seçildi (eval/fde_degerlendir.py --ayar).
  capraz  : çok dilli çapraz kodlayıcı (BAAI/bge-reranker-v2-m3, int8, ~570 MB). Soru ve parçayı
            birlikte okur; daha güçlü ama yavaş ve indirme ister. FDE_CAPRAZ=1 ile açılır.
            Bu repodaki raporda ÖLÇÜLMEDİ (geliştirme ortamında model indirilemedi).

Güven (kapsama oranı) aynı zamanda "cevap yok" kararını verir: sorunun önemli kelimelerinin çoğu
hiçbir parçada yoksa ("dolar kuru", "kreş") asistan tahmin yürütmek yerine yönlendirir.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from ..rag.arama import Arama
from ..rag.turkce import isle

# GELISTIRME setinde seçildi; DOGRULAMA setine bakılarak değiştirilmedi.
#  - Ağırlıklar: taramada geniş bir düzlük var (baslik 0.25-1, ilk_sira 0.15-0.6 aynı MRR = 0.975);
#    ortadaki değer alındı. Yani bu ağırlıklar hassas değil, bu iyi bir şey.
#  - Eşik: kapsam dışı ve yetkisiz soruların hepsini reddeden EN DÜŞÜK eşik (0.35: 18/20 doğru cevap,
#    5/5 doğru red; 0.30: bir kapsam dışı soru cevaplanıyor; 0.45: yanlış red 2'den 7'ye çıkıyor).
AGIRLIKLAR = {"kapsama": 1.0, "baslik": 0.5, "ilk_sira": 0.3}
CEVAP_ESIGI = 0.35  # en iyi parçanın kapsaması bunun altındaysa "kaynakta yok"
ADAY_SAYISI = 10


@dataclass(frozen=True)
class Puan:
    indeks: int        # arama.parcalar içindeki sıra
    skor: float
    kapsama: float     # sorunun IDF ağırlığının yüzde kaçı parçada geçiyor (0-1)


class KapsamaSiralayici:
    ad = "kapsama"

    def __init__(self, arama: Arama, agirliklar: dict[str, float] | None = None) -> None:
        self.arama = arama
        self.agirlik = {**AGIRLIKLAR, **(agirliklar or {})}
        self.idf = arama.bm25["on5"].idf
        # Dizinde hiç geçmeyen kelime en nadir kelime kadar önemlidir: "kreş" geçmiyorsa
        # "şirket kreş desteği" sorusunun asıl konusu kapsanmamış demektir.
        self.bilinmeyen = max(self.idf.values(), default=1.0)
        self._terimler = [set(isle(p.tam_metin, "on5")) for p in arama.parcalar]
        self._baslik = [set(isle(f"{p.belge} {p.baslik}", "on5")) for p in arama.parcalar]

    def _oran(self, sorgu: set[str], terimler: set[str]) -> float:
        toplam = sum(self.idf.get(t, self.bilinmeyen) for t in sorgu)
        return sum(self.idf.get(t, self.bilinmeyen) for t in sorgu & terimler) / toplam if toplam else 0.0

    def sirala(self, sorgu: str, adaylar: list[int]) -> list[Puan]:
        terimler = set(isle(sorgu, "on5"))
        puanlar = []
        for sira, i in enumerate(adaylar):
            kapsama = self._oran(terimler, self._terimler[i])
            skor = (self.agirlik["kapsama"] * kapsama
                    + self.agirlik["baslik"] * self._oran(terimler, self._baslik[i])
                    + self.agirlik["ilk_sira"] / (1 + sira))
            puanlar.append(Puan(i, skor, kapsama))
        return sorted(puanlar, key=lambda p: -p.skor)


class CaprazSiralayici(KapsamaSiralayici):
    """Sıralamayı çapraz kodlayıcıya bırakır; güven (kapsama) hesabı aynı kalır."""

    ad = "capraz"
    MODEL = "BAAI/bge-reranker-v2-m3-int8"

    def __init__(self, arama: Arama, puanlayici=None) -> None:
        super().__init__(arama)
        self._puanla = puanlayici or _capraz_model(self.MODEL)

    def sirala(self, sorgu: str, adaylar: list[int]) -> list[Puan]:
        kapsama = {p.indeks: p.kapsama for p in super().sirala(sorgu, adaylar)}
        metinler = [self.arama.parcalar[i].tam_metin for i in adaylar]
        skorlar = list(self._puanla(sorgu, metinler))
        return sorted((Puan(i, float(s), kapsama[i]) for i, s in zip(adaylar, skorlar, strict=True)),
                      key=lambda p: -p.skor)


@lru_cache(maxsize=1)
def _capraz_model(model: str):
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    from ..rag.vektor import onbellek

    motor = TextCrossEncoder(model_name=model, cache_dir=str(onbellek() / "modeller"))
    return lambda sorgu, metinler: motor.rerank(sorgu, metinler)


def olustur(arama: Arama, ad: str | None = None) -> KapsamaSiralayici:
    ad = ad or ("capraz" if os.getenv("FDE_CAPRAZ") == "1" else "kapsama")
    if ad == "capraz":
        try:
            return CaprazSiralayici(arama)
        except Exception:  # paket/model yok: modelsiz sıralayıcıyla devam
            return KapsamaSiralayici(arama)
    return KapsamaSiralayici(arama)
