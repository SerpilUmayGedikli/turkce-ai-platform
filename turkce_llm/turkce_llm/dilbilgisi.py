"""Türkçe filolojik katman: normalizasyon, ünlü uyumu, ek üretimi, biçimbirimsel ön-bölme.

Tüm kurallar elle yazılmış sezgisel kurallardır; istisnalar (saat, kalp, harf ...) için küçük bir
liste vardır, eksiksiz değildir.
"""
from __future__ import annotations
import re
import unicodedata

KALIN = set("aıou")
INCE = set("eiöü")
UNLUler = KALIN | INCE
DUZ = set("aeıi")
YUVARLAK = set("oöuü")
SERT_UNSUZ = set("çfhkpsşt")           # fıstıkçı şahap
UNSUZLER = set("bcçdfgğhjklmnprsştvyz")

# Ünlü uyumuna uymayan yaygın alıntı sözcükler: son ünlü kalın yazılsa da ek ince gelir.
INCE_ISTISNA = {"saat", "harf", "hal", "kalp", "rol", "gol", "dikkat", "alkol", "meşgul", "ahlak",
                "sabah", "mevsim", "ramazan", "hukuk", "kemal", "ihtimal", "mazlum", "kural", "usul",
                "ilgi", "karar", "hakikat", "lokal", "metal", "petrol", "stadyum", "program", "an"}
# "an" gibi çok kısa sözcükler listede olmamalı; aşağıda ayıklanır.
INCE_ISTISNA.discard("an"); INCE_ISTISNA.discard("karar"); INCE_ISTISNA.discard("ilgi")


def kucuk_harf(s: str) -> str:
    """Türkçe'ye doğru küçültme: I->ı, İ->i (Python'un lower()'ı İ'yi bozar)."""
    return unicodedata.normalize("NFC", s.replace("I", "ı").replace("İ", "i")).lower()


def buyuk_harf(s: str) -> str:
    return unicodedata.normalize("NFC", s.replace("i", "İ").replace("ı", "I")).upper()


def normalize(metin: str) -> str:
    """NFC, tipografik tırnak/kesme birleştirme, kontrol karakteri temizliği."""
    metin = unicodedata.normalize("NFC", metin)
    metin = metin.replace("’", "'").replace("`", "'").replace("´", "'")
    metin = re.sub(r"[​-‏‪-‮﻿]", "", metin)
    metin = re.sub(r"[ \t]+", " ", metin)
    return metin.strip()


def son_unlu(kok: str) -> str | None:
    for h in reversed(kucuk_harf(kok)):
        if h in UNLUler:
            return h
    return None


def _ince_mi(kok: str) -> bool:
    k = kucuk_harf(kok)
    if k in INCE_ISTISNA:
        return True
    u = son_unlu(k)
    return u in INCE if u else False


def _yuvarlak_mi(kok: str) -> bool:
    return son_unlu(kok) in YUVARLAK


def ikili(kok: str) -> str:
    """e/a ünlüsü (çokluk, -de/-den ...)."""
    return "e" if _ince_mi(kok) else "a"


def dortlu(kok: str) -> str:
    """i/ı/u/ü ünlüsü (tamlayan, iyelik ...)."""
    ince, yuv = _ince_mi(kok), _yuvarlak_mi(kok)
    if _ince_istisna_yuvarlak_degil(kok):
        yuv = False
    return {(True, True): "ü", (True, False): "i", (False, True): "u", (False, False): "ı"}[(ince, yuv)]


def _ince_istisna_yuvarlak_degil(kok: str) -> bool:
    # saat -> saati, rol -> rolü: yuvarlaklık gerçek son ünlüden; sadece 'a' sesli istisnalar yuvarlak değil
    return son_unlu(kok) in DUZ


def sert_mi(kok: str) -> bool:
    k = kucuk_harf(kok)
    return bool(k) and k[-1] in SERT_UNSUZ


def unlu_ile_biter(kok: str) -> bool:
    k = kucuk_harf(kok)
    return bool(k) and k[-1] in UNLUler


# ---- ek üretimi -----------------------------------------------------------------------------
def cogul(kok: str) -> str:
    return kok + "l" + ikili(kok) + "r"


def ayrilma(kok: str) -> str:            # -den / -dan / -ten / -tan
    return kok + ("t" if sert_mi(kok) else "d") + ikili(kok) + "n"


def bulunma(kok: str) -> str:            # -de / -da / -te / -ta
    return kok + ("t" if sert_mi(kok) else "d") + ikili(kok)


def yonelme(kok: str) -> str:            # -e / -a (ünlü sonrası y)
    return kok + ("y" if unlu_ile_biter(kok) else "") + ikili(kok)


def tamlayan(kok: str) -> str:           # -in / -ın / -un / -ün (ünlü sonrası n)
    return kok + ("n" if unlu_ile_biter(kok) else "") + dortlu(kok) + "n"


def iyelik_1tekil(kok: str) -> str:      # -im / -ım ...
    return kok + dortlu(kok) + "m"


def iyelik_3tekil(kok: str) -> str:      # -i / -ı ... (ünlü sonrası s)
    return kok + ("s" if unlu_ile_biter(kok) else "") + dortlu(kok)


EKLER = {"cogul": cogul, "ayrilma": ayrilma, "bulunma": bulunma, "yonelme": yonelme}


def unlu_uyumu_uygun_mu(kok: str, ek: str) -> bool:
    """Ekin ilk ünlüsü kökün son ünlüsüyle kalın/ince uyumlu mu?"""
    ek_unlu = next((h for h in kucuk_harf(ek) if h in UNLUler), None)
    if ek_unlu is None or not son_unlu(kok):
        return True
    return (ek_unlu in INCE) == _ince_mi(kok)


# ---- biçimbirimsel ön-bölme -------------------------------------------------------------------
SINIR = "·"   # kayıpsız çözümde silinen yumuşak sınır işareti

# Yüzey biçimleriyle sık ekler (uzundan kısaya denenir). Belirsizlik çok olduğundan yalnız
# yüksek kesinlikli ekler alınır; sık sözcükler (SIK_KELIMELER) hiç bölünmez.
_EKLER = sorted({
    "lerinden", "larından", "lerine", "larına", "lerini", "larını", "leri", "ları", "ler", "lar",
    "imiz", "ımız", "umuz", "ümüz", "iniz", "ınız", "unuz", "ünüz",
    "den", "dan", "ten", "tan", "nin", "nın", "nun", "nün", "yi", "yı", "yu", "yü",
    "de", "da", "te", "ta", "ye", "ya", "in", "ın", "un", "ün", "im", "ım", "um", "üm",
    "ki", "mi", "mı", "mu", "mü", "se", "sa", "ce", "ca", "çe", "ça", "lik", "lık", "luk", "lük",
    "li", "lı", "lu", "lü", "siz", "sız", "suz", "süz", "cı", "ci", "cu", "cü", "çı", "çi",
    "yor", "iyor", "ıyor", "uyor", "üyor", "miş", "mış", "muş", "müş", "dı", "di", "du", "dü", "tı", "ti",
    "acak", "ecek", "mek", "mak", "me", "ma", "ş", "r", "z", "k", "n", "m", "s",
}, key=lambda e: (-len(e), e))
_ONEK = re.compile(r"[a-zçğıöşü]+", re.I)


def ekleri_bol(kelime: str, sik: set[str] | None = None, azami_ek: int = 3, min_kok: int = 3) -> list[str]:
    """Heuristik: sondan ek soyar, kök ünlüsüyle uyumsuz eki reddeder. [kök, ek, ek...] döner."""
    k = kucuk_harf(kelime)
    if sik and k in sik:
        return [kelime]
    parcalar: list[str] = []
    govde = kelime
    for _ in range(azami_ek):
        bulundu = False
        for ek in _EKLER:
            if len(ek) < 2:        # tek harfli ekler yalnız tanıdık uzun ekler kalıbında değerlendirilmez
                continue
            if kucuk_harf(govde).endswith(ek) and len(govde) - len(ek) >= min_kok:
                kok = govde[: len(govde) - len(ek)]
                if not unlu_uyumu_uygun_mu(kok, ek) or not any(h in UNLUler for h in kucuk_harf(kok)):
                    continue
                parcalar.append(govde[len(govde) - len(ek):])
                govde = kok
                bulundu = True
                break
        if not bulundu:
            break
    return [govde] + parcalar[::-1]


def on_bol(metin: str, sik: set[str] | None = None) -> str:
    """Metindeki Türkçe sözcüklere yumuşak sınır (·) ekler. Kesme işaretli özel adlar ('Ankara'dan')
    kesmeden bölünür. Kayıpsız çözüm: SINIR karakterlerini sil."""
    metin = metin.replace(SINIR, "‧")   # orijinaldeki · ile karışmasın

    def _kel(m: re.Match) -> str:
        w = m.group(0)
        if "'" in w:
            ad, _, ek = w.partition("'")
            return ad + SINIR + "'" + ek
        p = ekleri_bol(w, sik)
        return SINIR.join(p)

    return re.sub(r"[A-Za-zÇĞİıÖŞÜçğöşü]+(?:'[A-Za-zÇĞİıÖŞÜçğöşü]+)?", _kel, metin)


def on_bolmeyi_geri_al(metin: str) -> str:
    return metin.replace(SINIR, "")


if __name__ == "__main__":
    for k in ["ev", "kitap", "göz", "okul", "saat", "kalp", "kuş", "sınıf"]:
        print(k, cogul(k), ayrilma(k), bulunma(k), yonelme(k), tamlayan(k), iyelik_3tekil(k))
    print(on_bol("Evlerimizden Ankara'dan geliyorlardı"))
