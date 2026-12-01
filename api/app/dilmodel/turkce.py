"""Türkçe dil yardımcıları: büyük/küçük harf kuralları ve dil tespiti.

Türkçede I/İ ayrımı vardır: I -> ı, İ -> i. Python'un varsayılan lower()/upper()
işlevleri bunu bilmez ("I".lower() == "i" yanlıştır), bu yüzden burada ayrı yazıldı.
"""

from __future__ import annotations

import re

SESLILER = frozenset("aeıioöuü")
KALIN_UNLULER = frozenset("aıou")
INCE_UNLULER = frozenset("eiöü")
TR_OZEL_HARFLER = frozenset("çğışöü")  # küçük harf; ı ve ş gibi harfler sadece Türkçede sık görülür

TR_DURAK_KELIMELER = frozenset(
    {
        "ve", "bir", "bu", "şu", "için", "ile", "da", "de", "ne", "çok", "daha", "ama",
        "gibi", "olarak", "olan", "ise", "ki", "mi", "mı", "mu", "mü", "ben", "sen",
        "biz", "siz", "onlar", "var", "yok", "ama", "fakat",
    }
)
EN_DURAK_KELIMELER = frozenset(
    {
        "the", "and", "is", "of", "to", "that", "it", "for", "with", "are", "this",
        "you", "be", "was", "have", "not", "or", "they", "from",
    }
)


def kucuk_harf(metin: str) -> str:
    """Türkçe küçük harfe çevirir: I -> ı, İ -> i."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def buyuk_harf(metin: str) -> str:
    """Türkçe büyük harfe çevirir: i -> İ, ı -> I."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def buyuk_ilk(metin: str) -> str:
    """Yalnızca ilk harfi Türkçe kurala göre büyük yapar."""
    if not metin:
        return metin
    return buyuk_harf(metin[0]) + metin[1:]


def dil_puani(metin: str) -> float:
    """0..1 arası Türkçe oranı. Türkçeye özgü harf/durak kelime sayılır, İngilizce durak kelimeler karşı sayılır.

    Hiç ipucu yoksa 0.0 döner (bilinmiyor = Türkçe kanıtlanmadı).
    """
    kelimeler = re.findall(r"\w+", kucuk_harf(metin))
    tr = 0
    en = 0
    for w in kelimeler:
        if w in TR_DURAK_KELIMELER or any(c in TR_OZEL_HARFLER for c in w):
            tr += 1
        elif w in EN_DURAK_KELIMELER:
            en += 1
    toplam = tr + en
    return tr / toplam if toplam else 0.0
