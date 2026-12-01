"""Türkçe biçimbilim yardımcıları: ünlü uyumu, ünsüz benzeşmesi ve ek ayırma.

Kural tabanlıdır, sözlük gerektirmez. Amaç iki şey:
  1. Tokenizer'ın kelimeleri "kök + ekler" olarak bölmesi (morfem sınırı BPE tarafından aşılmaz).
  2. Üretilen metnin ünlü uyumuna uyup uymadığını ölçmek.

Bilinen sınır: kurallar sözcük kökünü bilmez. "kapı" gibi kökü ek gibi görünen sözcüklerde
ayırma hatalı olabilir. Bu yüzden ayırma en fazla bir ek sınırı yaratır ve kök en az 2 harf
ve bir ünlü içermek zorundadır.
"""

from __future__ import annotations

import re

UNLULER = "aeıioöuü"
ARKA_UNLULER = set("aıou")          # kalın (arka) ünlüler
YUVARLAK_UNLULER = set("ouöü")
SERT_UNSUZLER = set("fstkçşhp")     # sert (düz) ünsüzler: -DA -> -ta, -Ç -> -ç

# Ek kalıpları, ünlü/ünsüz arşifonemleri:
#   A -> a/e (kalınlık-incelik uyumu)     I -> ı/i/u/ü (dört yönlü uyum)
#   D -> d/t (sertleşme)                  C -> c/ç
#   [x] -> x yalnızca ünlüyle biten kökten sonra eklenir (ör. [y] "araba-y-a")
#   {x} -> x yalnızca ünsüzle biten kökten sonra eklenir (ör. {I} "ev-i-m")
EKLER: list[tuple[str, str]] = [
    ("COGUL", "lAr"),
    ("IYELIK_1TEK", "{I}m"),
    ("IYELIK_2TEK", "{I}n"),
    ("IYELIK_1COK", "{I}mIz"),
    ("IYELIK_2COK", "{I}nIz"),
    ("ILGI", "[n]In"),
    ("BELIRTME", "[y]I"),
    ("YONELME", "[y]A"),
    ("BULUNMA", "DA"),
    ("AYRILMA", "DAn"),
    ("VASITA", "[y]lA"),
    ("SIMDI_EYLEM", "{I}yor"),
    ("GECMIS", "DI"),
    ("GECMIS_DOLAYLI", "mIş"),
    ("GELECEK", "AcAk"),
    ("OLUMSUZLUK", "mA"),
    ("MASDAR", "mAk"),
    ("SAHIPLIK", "lI"),
    ("YAPMA_ISIM", "lIk"),
    ("SIZLIK", "sIz"),
]

_UNLU_SET = set(UNLULER)


def _i_unlusu(son_unlu: str | None) -> str:
    """I arşifonemi için dört yönlü ünlü uyumu."""
    return {
        "a": "ı", "ı": "ı", "o": "u", "u": "u",
        "e": "i", "i": "i", "ö": "ü", "ü": "ü",
    }.get(son_unlu or "e", "i")


def _son_unlu(kok: str) -> str | None:
    return next((c for c in reversed(kok) if c in _UNLU_SET), None)


def gerceklestir(kalip: str, kok: str) -> str:
    """Ek kalıbını köke göre yüzey biçimine çevirir. Örn: ("lAr", "ev") -> "ler"."""
    son_harf = kok[-1] if kok else ""
    son_unlu = _son_unlu(kok)
    sesli_bitis = son_harf in _UNLU_SET
    cikti: list[str] = []
    i = 0
    while i < len(kalip):
        ch = kalip[i]
        if ch in "[{":
            kapanis = "]" if ch == "[" else "}"
            j = kalip.index(kapanis, i)
            icerik = kalip[i + 1:j]
            kosul_saglandi = sesli_bitis if ch == "[" else not sesli_bitis
            if kosul_saglandi:
                cikti.append(gerceklestir(icerik, kok))
            i = j + 1
            continue
        if ch == "A":
            cikti.append("a" if son_unlu in ARKA_UNLULER else "e")
        elif ch == "I":
            cikti.append(_i_unlusu(son_unlu))
        elif ch == "D":
            cikti.append("t" if son_harf in SERT_UNSUZLER else "d")
        elif ch == "C":
            cikti.append("ç" if son_harf in SERT_UNSUZLER else "c")
        else:
            cikti.append(ch)
        i += 1
    return "".join(cikti)


# Bir ek yüzeyi en fazla bu kadar harf olabilir ([y]lA -> "yla" gibi).
_EN_UZUN_YUZEY = 5


def kok_ayir(kelime: str, en_fazla_ek: int = 5) -> tuple[str, list[tuple[str, str]]]:
    """Sözcüğü (kök, [(etiket, yüzey_biçimi), ...]) olarak böler. Soldan sağa sıralı.

    Sondan başlayıp en uzun uyumlu eki soyar. Bir eki ancak ünlü uyumu ve
    ünsüz benzeşmesi tutarsa kabul eder. Kök en az 2 harf ve bir ünlü içermelidir.
    Girdi küçük harfli kabul edilir (tokenizer bunu sağlar).
    """
    if not kelime.isalpha():
        return kelime, []

    kok = kelime
    eklar: list[tuple[str, str]] = []
    for _ in range(en_fazla_ek):
        en_iyi: tuple[int, str, str] | None = None  # (uzunluk, etiket, yüzey)
        for etiket, kalip in EKLER:
            for k in range(1, _EN_UZUN_YUZEY + 1):
                if k >= len(kok) - 1:
                    break
                aday_kok = kok[:-k]
                if len(aday_kok) < 2 or not any(c in _UNLU_SET for c in aday_kok):
                    continue
                yuzey = kok[-k:]
                if gerceklestir(kalip, aday_kok) == yuzey:
                    if en_iyi is None or k > en_iyi[0]:
                        en_iyi = (k, etiket, yuzey)
        if en_iyi is None:
            break
        k, etiket, yuzey = en_iyi
        kok = kok[:-k]
        eklar.insert(0, (etiket, yuzey))
    # Tek harfli tek bir ünlü eki ("kapı" -> "kap"+"ı") çoğunlukla kök ünlüsüdür; ayırma.
    if len(eklar) == 1 and len(eklar[0][1]) == 1:
        return kelime, []
    return kok, eklar


def unlu_uyumu_ihlali(kelime: str) -> bool:
    """Bir sözcükte art/ön ünlü sınıfı ardışık ünlüler arasında değişiyor mu?

    Ödünç sözcükler (ör. "telefon" yerine "kamera"/"saat" dışında) bu kontrolde
    ihlal sayılır. Ölçüt, üretilen metnin genel uyumunu gösterir, kesin bir dilbilgisi kararı değildir.
    """
    sinif = [("arka" if c in ARKA_UNLULER else "on") for c in kelime.lower() if c in _UNLU_SET]
    return any(a != b for a, b in zip(sinif, sinif[1:]))


def ses_uyumu_orani(metin: str) -> float:
    """En az iki ünlüsü olan sözcükler içinde ünlü uyumu ihlali yapanların oranı (0..1)."""
    sozcukler = [s for s in re.findall(r"\w+", metin.lower()) if sum(c in _UNLU_SET for c in s) >= 2]
    if not sozcukler:
        return 0.0
    return sum(unlu_uyumu_ihlali(s) for s in sozcukler) / len(sozcukler)
