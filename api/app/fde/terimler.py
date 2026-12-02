"""Müşteri terim sözlüğü: çalışanın kelimesi ile belgenin kelimesi arasındaki köprü.

İlk sürümün doğrulamasında hataların hepsi eş anlamlı sorulardan çıktı ("laptop" / "dizüstü bilgisayar",
"baret takmak şart mı" / "zorunludur"). Embedding bu açığı kapatır, ama müşteri ortamında model
indirilemeyebilir, ayrıca şirket jargonunu ("ring" = personel servisi) hiçbir genel model bilmez. FDE'nin
pratik cevabı: destek biletlerinden ve belge sahiplerinden derlenen bir sözlük.

Sözlük iki yerde kullanılır:
  1. arama : soruda bir gruptan ifade geçerse grubun diğer ifadeleri sorguya eklenir (BM25 bulsun)
  2. güven : "kapsama" hesabında soru KAVRAMLARA ayrılır; bir kavram, grubundaki ifadelerden biri
             parçada geçiyorsa kapsanmış sayılır. Kavramın ağırlığı, sorudaki kelimelerinin IDF toplamıdır.

Eşleşme Türkçe "ilk 5 harf" terimleriyle yapılır: "kaybettim" ve "kaybeden" aynı terime (kaybe) düşer.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..rag.turkce import isle
from .katalog import MUSTERI_KLASORU


@dataclass(frozen=True)
class Kavram:
    """Sorudaki bir kavram: kendi kelimeleri ve parçada aranacak eş değer biçimleri."""

    terimler: frozenset[str]                # sorudan tüketilen terimler (ağırlık bunlardan)
    varyantlar: tuple[frozenset[str], ...]  # herhangi biri parçada TAMAMEN geçerse kapsanmış

    def kapsar(self, parca_terimleri: set[str]) -> bool:
        return any(v <= parca_terimleri for v in self.varyantlar)


class Sozluk:
    def __init__(self, gruplar: list[list[str]]) -> None:
        self.gruplar = [g for g in gruplar if len(g) > 1]
        self._terimler = [[frozenset(isle(ifade, "on5")) for ifade in g] for g in self.gruplar]

    def eslesen(self, sorgu_terimleri: set[str]) -> list[tuple[int, frozenset[str]]]:
        """(grup no, sorudan tüketilen terimler). Uzun ifade önce: "yemek kartı", "kart"tan önce."""
        adaylar = sorted(
            ((i, t) for i, grup in enumerate(self._terimler) for t in grup if t),
            key=lambda x: -len(x[1]),
        )
        kalan, sonuc, gorulen = set(sorgu_terimleri), [], set()
        for i, t in adaylar:
            if i not in gorulen and t <= kalan:
                sonuc.append((i, t))
                gorulen.add(i)
                kalan -= t
        return sonuc

    def kavramlar(self, soru: str) -> list[Kavram]:
        terimler = set(isle(soru, "on5"))
        kavramlar, tuketilen = [], set()
        for i, t in self.eslesen(terimler):
            kavramlar.append(Kavram(t, tuple(v for v in self._terimler[i] if v)))
            tuketilen |= t
        kavramlar += [Kavram(frozenset({t}), (frozenset({t}),)) for t in terimler - tuketilen]
        return kavramlar

    def genislet(self, soru: str) -> str:
        """Arama için: soruya eşleşen grupların diğer ifadeleri eklenir."""
        ekler = [ifade for i, _ in self.eslesen(set(isle(soru, "on5"))) for ifade in self.gruplar[i]]
        return f"{soru} {' '.join(ekler)}" if ekler else soru


class BosSozluk(Sozluk):
    """Sözlüksüz davranış (ilk sürüm): her terim kendi kavramıdır."""

    def __init__(self) -> None:
        super().__init__([])


@lru_cache(maxsize=4)
def yukle(yol: Path = MUSTERI_KLASORU / "terimler.json") -> Sozluk:
    if not yol.exists():
        return BosSozluk()
    return Sozluk(json.loads(yol.read_text(encoding="utf-8"))["gruplar"])
