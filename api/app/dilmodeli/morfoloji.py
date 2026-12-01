"""Türkçe morfoloji: büyük/küçük harf, ünlü uyumu ve kural tabanlı ek ayırma.

Sözlüksüz, kural tabanlı bir sezgisel yöntemdir (Türkçe için bilinen yaklaşımlardan biri:
ek listesi + ünlü uyumu kontrolü). Her zaman doğru değildir; amacı tokenizer'a ve
değerlendirmeye morfolojik bir sinyal vermek.

Kurallar:
  * Ünlü uyumu (kalınlık-incelik): kelimenin son ünlüsü ile ekin ilk ünlüsü aynı sınıftan
    olmalı (a ı o u = kalın, e i ö ü = ince). Yuvarlaklık uyumu bilerek uygulanmaz.
  * Ek soyulurken kök en az 2 harf kalır.
  * Tek harfli ekler (a, e, ı, i ...) bilerek yok: "masa" → "mas+a" gibi hatalar olur.
"""

from __future__ import annotations

KALIN = frozenset("aıou")
INCE = frozenset("eiöü")
UNLU = KALIN | INCE

# Ek listesi (yüzey biçimleri). Uzun olanlar önce denenir.
EKLER: tuple[str, ...] = tuple(sorted(set("""
lar ler
ımız imiz umuz ümüz ınız iniz unuz ünüz
ım im um üm ın in un ün sı si su sü
da de ta te dan den tan ten
yla yle la le
dır dir dur dür tır tir tur tür
lık lik luk lük cı ci cu cü çı çi çu çü sız siz suz süz lı li lu lü
yor miş acak ecek dı di du dü tı ti tu tü
""".split()), key=lambda e: (-len(e), e)))

_MIN_KOK = 2
_MAX_EK = 4


def tr_lower(metin: str) -> str:
    """Türkçe kurallı küçük harf: I→ı, İ→i (Python'un varsayılanı yanlış sonuç verir)."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def tr_upper(metin: str) -> str:
    """Türkçe kurallı büyük harf: i→İ, ı→I."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def _ilk_unlu(ek: str) -> str | None:
    for h in ek:
        if h in UNLU:
            return h
    return None


def _son_unlu(metin: str) -> str | None:
    for h in reversed(metin):
        if h in UNLU:
            return h
    return None


def harmoni_uyumlu(kok: str, ek: str) -> bool:
    """Kalınlık-incelik uyumu: kökün son ünlüsü ile ekin ilk ünlüsü aynı sınıftan mı?"""
    son = _son_unlu(kok)
    ilk = _ilk_unlu(ek)
    if son is None or ilk is None:
        return True
    return (son in KALIN) == (ilk in KALIN)


def ek_ayir(kelime: str) -> tuple[str, list[str]]:
    """Kelimeyi (kök, [ekler]) olarak ayırır. Ekler soldan sağa sıralıdır.

    >>> ek_ayir("evlerimizden")
    ('ev', ['ler', 'imiz', 'den'])
    """
    kelime = tr_lower(kelime)
    ekler: list[str] = []
    kok = kelime
    while len(ekler) < _MAX_EK:
        for ek in EKLER:
            if (
                kok.endswith(ek)
                and len(kok) - len(ek) >= _MIN_KOK
                and harmoni_uyumlu(kok[: -len(ek)], ek)
            ):
                kok = kok[: -len(ek)]
                ekler.insert(0, ek)
                break
        else:
            break
    return kok, ekler


def harmoni_ihlali(kelime: str) -> int:
    """Kelimede ünlü uyumuna aykırı olan ek sayısı (0 = sorun yok).

    Ayırma yalnızca uyumlu ekleri soyar; bu yüzden uyumsuz ekler kökün parçası olarak kalır.
    Burada kelimenin SONUNDA listedeki herhangi bir ek uyumsuz mu diye bakılır: "evlar"
    gibi kelimeleri yakalar. Üretilmiş metnin morfolojik kalitesini ölçmek için kullanılır.
    """
    kelime = tr_lower(kelime)
    for ek in EKLER:  # en uzun eşleşen ek belirleyici; kelime başına en fazla 1 ihlal
        if kelime.endswith(ek) and len(kelime) - len(ek) >= _MIN_KOK:
            return 0 if harmoni_uyumlu(kelime[: -len(ek)], ek) else 1
    return 0
