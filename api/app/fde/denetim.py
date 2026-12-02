"""Cevap denetimi: cevaptaki her cümle gösterdiği kaynağa dayanıyor mu? (faithfulness, yerel)

CV uyarlayıcıdaki uydurma denetimiyle aynı fikir: modelin yazdığına güvenmeden, yerelde ve
modelsiz kontrol et. Her cümle için üç kontrol:

  1. kaynak  : cümlede [n] biçiminde bir kaynak var mı, n verilen kaynaklardan biri mi
  2. örtüşme : cümlenin içerik kelimelerinin (ilk 5 harf) en az yarısı gösterilen kaynakta geçiyor mu
  3. sayı    : cümledeki her sayı gösterilen kaynakta da geçiyor mu ("10 iş günü" yerine "15")

Uyarı çıkan cevap kullanıcıya yine gösterilir ama "kontrol_gerekli" işaretlenir ve kayda düşer.
Sınır: anlam ters çevrilirse ("devredilebilir" -> "devredilemez") kelime örtüşmesi bunu yakalamaz.
"""

from __future__ import annotations

import re

from ..rag.turkce import isle

_KAYNAK = re.compile(r"\[(\d+)\]")
_SAYI = re.compile(r"\d+(?:[.,]\d+)*")
ORTUSME_ESIGI = 0.5


def _sayilar(metin: str) -> set[str]:
    return {re.sub(r"[.,]", "", s) for s in _SAYI.findall(metin)}


def cumleler(metin: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<=[.!?])\s+|\n+", metin) if c.strip()]


def denetle(cevap: str, kaynaklar: list[str]) -> list[str]:
    """kaynaklar: [1], [2]... sırasıyla kaynak metinleri. Uyarı listesi döner (boş = temiz)."""
    uyarilar = []
    for cumle in cumleler(cevap):
        numaralar = [int(n) for n in _KAYNAK.findall(cumle)]
        govde = _KAYNAK.sub("", cumle).strip(" .")
        if len(isle(govde, "on5")) < 2:  # "Evet.", "[1]" gibi kısa parçalar
            continue
        if not numaralar:
            uyarilar.append(f"Kaynaksız cümle: {govde}")
            continue
        gecersiz = [n for n in numaralar if not 1 <= n <= len(kaynaklar)]
        if gecersiz:
            uyarilar.append(f"Olmayan kaynak numarası {gecersiz}: {govde}")
            continue
        kaynak_metni = " ".join(kaynaklar[n - 1] for n in numaralar)
        terimler, kaynak_terimleri = set(isle(govde, "on5")), set(isle(kaynak_metni, "on5"))
        if len(terimler & kaynak_terimleri) / len(terimler) < ORTUSME_ESIGI:
            uyarilar.append(f"Kaynakla zayıf örtüşme: {govde}")
        eksik = _sayilar(govde) - _sayilar(kaynak_metni)
        if eksik:
            uyarilar.append(f"Kaynakta olmayan sayı {sorted(eksik)}: {govde}")
    return uyarilar
