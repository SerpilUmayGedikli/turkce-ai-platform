"""Hafif, sözlüksüz-başlayabilen Türkçe morfolojik bölücü.

Amaç tam çözümleme (Zemberek/TRMorph) değil; BPE öncesi köke ve eklere
"makul" sınır koymak. İki ayrıntı önemli:
  1. Ünlü uyumu/ünsüz benzeşmesi: aday ek, gövdeden ÜRETİLEN beklenen biçimle eşleşmeli.
  2. Kök seçimi MDL ruhunda: bölme yalnızca kök, sözcüğün kendisinden daha sık geçiyorsa
     (kalem -> kale+m yanlışını eler; evlerimizden -> ev+ler+imiz+den doğru kalır).
"""
from __future__ import annotations
import re
from collections import Counter
from functools import lru_cache

SINIR = ""  # morfem sınırı işareti (özel kullanım alanı); tokenizer bunu böler ve siler

_KUCUK = str.maketrans({"İ": "i", "I": "ı"})
_BUYUK = str.maketrans({"i": "İ", "ı": "I"})


def tr_kucuk(s: str) -> str:
    """Uzunluğu koruyan Türkçe küçük harf (İ->i, I->ı). Python'un lower()'ı 'İ'yi 2 karakter yapar."""
    return s.translate(_KUCUK).lower()


def tr_buyuk(s: str) -> str:
    return s.translate(_BUYUK).upper()


UNLULER = "aeıioöuü"
ARKA = set("aıou")
ON = set("eiöü")
YUVARLAK = set("oöuü")
SERT = set("çfhkpsşt")  # sert ünsüzler: sonra d->t, c->ç


def son_unlu(s: str) -> str | None:
    for c in reversed(s):
        if c in UNLULER:
            return c
    return None


# Ek arketipleri: A = a/e, I = ı/i/u/ü, D = d/t, C = c/ç, (x) = kaynaştırma ünsüzü (isteğe bağlı).
EKLER = [
    # çoğul, iyelik, hâl
    "lAr", "(I)m", "(I)n", "(s)I", "(I)mIz", "(I)nIz", "(n)In", "(y)A", "(n)A", "(y)I", "(n)I",
    "DA", "(n)DA", "DAn", "(n)DAn", "(y)lA", "ki",
    # ek-fiil / kip / kişi
    "DIr", "(y)DI", "(y)mIş", "(y)sA", "(y)ken", "sIn", "sInIz", "lAr",
    # fiil çekimi
    "mA", "mAz", "mIş", "DI", "Iyor", "(y)AcAk", "(y)Ar", "Ir", "mAlI", "(y)A", "(y)Ip", "(y)An",
    "DIK", "mAK", "(y)Iş", "(y)AbIl", "Il", "In", "DIr", "t",
    # yapım ekleri
    "lI", "sIz", "lIK", "CI", "CIK", "lAş", "lAn", "sAl", "CA", "(y)IcI", "(I)ş", "mAn",
]


def _uret(arketip: str, govde: str) -> set[str]:
    """Arketipin verilen gövdeye göre uyumlu yüzey biçimleri."""
    gu = son_unlu(govde)
    if gu is None:
        return set()
    govde_unlu_biter = govde[-1] in UNLULER
    sert = govde[-1] in SERT
    # (x) kaynaştırma: ünlüyle biten gövdede zorunlu, ünsüzle bitende yok (s/n/y)
    m = re.match(r"^\((\w)\)(.*)$", arketip)
    if m:
        kayn, gerisi = m.groups()
        bicim = (kayn + gerisi) if govde_unlu_biter else gerisi
    else:
        bicim = arketip
    out = []
    for ch in bicim:
        if ch == "A":
            out.append("a" if gu in ARKA else "e")
        elif ch == "I":
            if gu in "aı": out.append("ı")
            elif gu in "ei": out.append("i")
            elif gu in "ou": out.append("u")
            else: out.append("ü")
        elif ch == "D":
            out.append("t" if sert else "d")
        elif ch == "C":
            out.append("ç" if sert else "c")
        elif ch == "K":
            out.append("k")
        else:
            out.append(ch)
    s = "".join(out)
    # arketip I ünlüyle başlıyorsa ve gövde ünlüyle bitiyorsa ünlü düşer/yok olur (kapı+m): atla
    if govde_unlu_biter and arketip[:1] == "I":
        return set()
    # tam ünsüz eki (ör. 'k','ki') için uyum gerekmez
    return {s} if s else set()


def _ek_ayristir(kalan: str, govde: str, bellek: dict) -> list[list[str]]:
    """kalan'ı govde'nin üstüne ardışık eklerle tamamen ayrıştıran tüm diziler (üst sınırlı)."""
    if kalan == "":
        return [[]]
    anahtar = (kalan, govde[-2:])
    if anahtar in bellek:
        return bellek[anahtar]
    sonuc: list[list[str]] = []
    for ark in set(EKLER):
        for bicim in _uret(ark, govde):
            if kalan.startswith(bicim) and len(bicim) > 0:
                for devam in _ek_ayristir(kalan[len(bicim):], govde + bicim, bellek):
                    if len(devam) < 5:
                        sonuc.append([bicim] + devam)
                if len(sonuc) > 40:
                    break
    bellek[anahtar] = sonuc
    return sonuc


_SOZCUK = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]+|[^A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]+")


class MorfolojikBolucu:
    def __init__(self, min_kok: int = 2, min_oran: float = 1.0):
        self.min_kok = min_kok
        self.min_oran = min_oran  # kök sıklığı >= min_oran * sözcük sıklığı olmalı
        self.sayac: Counter = Counter()
        self._onbellek: dict[str, tuple[str, ...]] = {}
        self._bellek: dict = {}

    def fit(self, metinler):
        """Kök sözlüğünü kendi derleminden çıkarır (gözetimsiz): sözcük sıklıkları."""
        for t in metinler:
            for p in _SOZCUK.findall(tr_kucuk(t)):
                if p[0].isalpha():
                    self.sayac[p] += 1
        self._onbellek.clear()
        return self

    def parcala_sozcuk(self, sozcuk: str) -> tuple[str, ...]:
        if sozcuk in self._onbellek:
            return self._onbellek[sozcuk]
        k = tr_kucuk(sozcuk)
        sonuc: tuple[str, ...] = (sozcuk,)
        if len(k) > 3 and "-" not in k:
            en_iyi, en_skor = None, -1.0
            kendi = self.sayac.get(k, 0)
            for i in range(max(self.min_kok, 2), len(k)):
                kok = k[:i]
                if son_unlu(kok) is None:
                    continue
                dizi = _ek_ayristir(k[i:], kok, self._bellek)
                if not dizi:
                    continue
                if self.sayac:
                    skor = self.sayac.get(kok, 0)
                    if skor <= 0 or skor < self.min_oran * max(kendi, 1) or skor < 3:
                        continue
                else:  # sözlük yoksa temkinli: kök >= 3 harf, kısa kökleri eleme
                    if i < 3:
                        continue
                    skor = -i  # daha kısa kök tercih; yalnız ek zinciri geçerliyse
                if skor > en_skor or en_iyi is None:
                    en_iyi, en_skor = (i, min(dizi, key=len)), skor
            if en_iyi:
                i, ekler = en_iyi
                parcalar, p = [sozcuk[:i]], i
                for e in ekler:
                    parcalar.append(sozcuk[p:p + len(e)]); p += len(e)
                sonuc = tuple(parcalar)
        self._onbellek[sozcuk] = sonuc
        return sonuc

    def parcala(self, metin: str) -> str:
        """Metni, morfem sınırlarına SINIR işareti koyarak döndürür. sil(parcala(x)) == x."""
        out = []
        for p in _SOZCUK.findall(metin):
            if p[0].isalpha():
                out.append(SINIR.join(self.parcala_sozcuk(p)))
            else:
                out.append(p)
        return "".join(out)

    @staticmethod
    def sil(metin: str) -> str:
        return metin.replace(SINIR, "")
