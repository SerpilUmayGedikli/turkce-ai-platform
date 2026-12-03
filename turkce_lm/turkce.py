"""Türkçe dil bilgisi yardımcıları: büyük/küçük harf, ünlü uyumu, ek arketipleri.

Python'un str.lower() "İ" -> "i̇" (i + birleşik nokta) üretir ve "I" -> "i" yapar;
Türkçede doğrusu İ->i, I->ı'dır. Aşağıdaki işlevler bunu düzeltir.
"""
from __future__ import annotations

import re
import unicodedata

ÜNLÜLER = "aeıioöuü"
KALIN = "aıou"
İNCE = "eiöü"
DÜZ = "aeıi"
YUVARLAK = "oöuü"

_KÜÇÜK = str.maketrans({"I": "ı", "İ": "i"})
_BÜYÜK = str.maketrans({"i": "İ", "ı": "I"})


def kucult(s: str) -> str:
    return s.translate(_KÜÇÜK).lower()


def buyut(s: str) -> str:
    return s.translate(_BÜYÜK).upper()


def basharf_buyut(s: str) -> str:
    return buyut(s[:1]) + s[1:] if s else s


def normallestir(s: str) -> str:
    """NFC + görünmez/denetim karakterlerini temizle (satır sonu ve sekme kalır)."""
    s = unicodedata.normalize("NFC", s)
    return "".join(c for c in s if c in "\n\t" or unicodedata.category(c)[0] != "C")


def son_unlu(kelime: str) -> str | None:
    for c in reversed(kelime):
        if c in ÜNLÜLER:
            return c
    return None


def unlu_uyumu_var_mi(kelime: str) -> bool:
    """Büyük ünlü uyumu (kalın/ince) sağlanıyor mu? Alıntı sözcükler yanlış çıkabilir."""
    u = [c for c in kucult(kelime) if c in ÜNLÜLER]
    return all(c in KALIN for c in u) or all(c in İNCE for c in u)


# Ek arketipleri: A = a/e, H = ı/i/u/ü, D = d/t, C = c/ç. Büyük harf "değişken" demektir.
ARKETİP_EKLER = [
    # çokluk, iyelik, hâl
    "lAr", "HmHz", "HnHz", "lArH", "sH", "H", "m", "n", "Hm", "Hn", "mHz", "nHz",
    "yA", "A", "yH", "nH", "DA", "DAn", "nHn", "nDA", "nDAn", "nA", "ylA", "lA", "ki", "ncA", "cA",
    # türetme
    "lHk", "lH", "sHz", "cH", "CH", "lAş", "lAn", "lAt", "CA", "DAş", "sAl", "Hm", "Hş", "mA", "mAk",
    "mAn", "gHn", "gHç", "HcH", "yHcH", "HntH", "AmA", "AcAk", "mAz", "mAdH", "mAyA",
    # fiil çekimi
    "yor", "Hyor", "DH", "mHş", "AcAk", "yAcAk", "Ar", "Hr", "Er", "sA", "yA", "mAlH", "yHp", "Hp",
    "yAn", "An", "ArAk", "yArAk", "DHk", "DHm", "DHn", "DHnHz", "DHlAr", "yHm", "yHz", "sHn", "sHnHz",
    "DHr", "ElHm", "yAlHm", "HnHz", "Hl", "Hn", "Hş", "Ht", "DHr", "Hz", "ken", "yken",
]


def _aç(arketip: str) -> set[str]:
    sonuc = {""}
    for ch in arketip:
        sec = {"A": "ae", "H": "ıiuü", "D": "dt", "C": "cç"}.get(ch, ch)
        sonuc = {s + c for s in sonuc for c in sec}
    return sonuc


def ek_listesi() -> list[str]:
    ekler: set[str] = set()
    for a in ARKETİP_EKLER:
        ekler |= _aç(a)
    # Çok kısa tek ünsüz ekler yanlış bölmeye en açık olanlardır; tek harfli ekleri ünlüyle sınırla.
    ekler = {e for e in ekler if e and (len(e) > 1 or e in ÜNLÜLER)}
    return sorted(ekler, key=lambda e: (-len(e), e))


def unlu_uyumlu_ek_mi(kok: str, ek: str) -> bool:
    """Ekteki ünlüler kökün son ünlüsüyle kalın/ince uyumlu mu? Yanlış bölmeleri eler."""
    su = son_unlu(kok)
    eu = [c for c in ek if c in ÜNLÜLER]
    if su is None or not eu:
        return True
    kalin = su in KALIN
    return all((c in KALIN) == kalin for c in eu)
