"""Morfem-farkında BPE tokenizer (sıfırdan, bağımlılıksız).

Fikir: Türkçe sondan eklemelidir. Standart BPE "evlerimizden" sözcüğünü rastgele parçalara
bölebilir; burada önce sözcük kök + eklere ayrılır, BPE birleştirmeleri yalnızca bu
parçaların içinde yapılır. Böylece her ek bir tutarlı token adayı olur ve ek sınırı
hiçbir zaman birleştirmeyle silinmez.

Kodlama kaybı yoktur: bilinmeyen karakterler UTF-8 bayt token'larına (<0xNN>) düşer.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

from .morfoloji import kok_ayir

PAD, BOS, EOS, UNK = "<pad>", "<bos>", "<eos>", "<unk>"
OZEL_TOKENLER = [PAD, BOS, EOS, UNK]
# Ek parçası işaretçisi. Yalnızca iç kullanım içindir; metinde bulunmayan bir kontrol karakteri.
ISARETCI = "\x01"

_SOZCUK_RE = re.compile(r"\s?\w+|\s?[^\w\s]+|\s+")
_BAYT_RE = re.compile(r"<0x[0-9A-F]{2}>")


def turkce_normalize(metin: str, kucult: bool = True) -> str:
    """Unicode NFC normalleştirir; istenirse Türkçe küçük harf kuralını uygular.

    Python'un varsayılan lower() fonksiyonu "I" -> "i" yapar; Türkçede doğrusu "I" -> "ı",
    "İ" -> "i" olmasıdır.
    """
    metin = unicodedata.normalize("NFC", metin)
    if kucult:
        metin = metin.replace("İ", "i").replace("I", "ı").lower()
    return metin


def on_isleme(metin: str, kucult: bool = True, morfem: bool = True) -> list[list[str]]:
    """Metni "ön-belirteç" listesine çevirir. Her ön-belirteç parçalara ayrılmış bir listedir.

    "evlerden" -> [["ev", "\x01ler", "\x01den"]]. Parçaların birleşimi ham metni verir.
    morfem=False ise sözcük bölünmez (karşılaştırma tabanı: düz BPE).
    """
    metin = turkce_normalize(metin, kucult)
    sonuc: list[list[str]] = []
    for m in _SOZCUK_RE.finditer(metin):
        tam = m.group()
        bosluk = tam[: len(tam) - len(tam.lstrip())]
        cekirdek = tam.lstrip()
        if morfem and cekirdek.isalpha():
            kok, eklar = kok_ayir(cekirdek)
            parcalar = [bosluk + kok] + [ISARETCI + yuzey for _, yuzey in eklar]
            if not kok:  # tümü ek görünüyorsa ayırmadan bırak
                parcalar = [tam]
        else:
            parcalar = [tam]
        sonuc.append(parcalar)
    return sonuc


def _parca_sembolleri(parca: str) -> tuple[str, ...]:
    if parca.startswith(ISARETCI):
        return (ISARETCI, *parca[1:])
    return tuple(parca)


class MorfemBPE:
    """Morfem sınırlarını koruyan byte-fallback'li BPE tokenizer."""

    def __init__(self, kucult: bool = True, morfem: bool = True) -> None:
        self.kucult = kucult
        self.morfem = morfem
        self.merges: list[tuple[str, str]] = []
        self._rank: dict[tuple[str, str], int] = {}
        self.tokenler: list[str] = []
        self._id: dict[str, int] = {}
        self._onbellek: dict[str, list[int]] = {}
        self._tokenler_init()

    # ---- sözlük ----------------------------------------------------------------
    def _tokenler_init(self) -> None:
        self.tokenler = list(OZEL_TOKENLER) + [f"<0x{b:02X}>" for b in range(256)]
        self._id = {t: i for i, t in enumerate(self.tokenler)}

    def _ekle(self, t: str) -> None:
        if t not in self._id:
            self._id[t] = len(self.tokenler)
            self.tokenler.append(t)

    @property
    def boyut(self) -> int:
        return len(self.tokenler)

    @property
    def pad_id(self) -> int:
        return self._id[PAD]

    @property
    def bos_id(self) -> int:
        return self._id[BOS]

    @property
    def eos_id(self) -> int:
        return self._id[EOS]

    # ---- eğitim ----------------------------------------------------------------
    def egit(self, metinler: list[str], boyut: int = 8000, min_frekans: int = 2) -> "MorfemBPE":
        """BPE birleştirmelerini öğrenir. Birleştirmeler yalnızca bir ön-belirteç içinde yapılır."""
        self._tokenler_init()
        self.merges, self._rank, self._onbellek = [], {}, {}

        kelime_say: Counter[tuple[str, ...]] = Counter()
        temel: Counter[str] = Counter()
        for metin in metinler:
            for parcalar in on_isleme(metin, self.kucult, self.morfem):
                for parca in parcalar:
                    sembol = _parca_sembolleri(parca)
                    kelime_say[sembol] += 1
                    temel.update(sembol)

        for s, _ in temel.most_common():
            self._ekle(s)

        # Artımlı BPE: her çiftin sayısını ve hangi sözcüklerde geçtiğini tutar.
        # Birleştirmede yalnızca etkilenen sözcükler güncellenir (tüm korpus yeniden sayılmaz).
        kelimeler: list[list[str]] = [list(k) for k in kelime_say]
        frekans: list[int] = list(kelime_say.values())
        cift_say: Counter[tuple[str, str]] = Counter()
        cift_yer: dict[tuple[str, str], set[int]] = {}
        for i, kel in enumerate(kelimeler):
            for a, b in zip(kel, kel[1:]):
                cift_say[(a, b)] += frekans[i]
                cift_yer.setdefault((a, b), set()).add(i)

        while self.boyut < boyut:
            aday = [(n, c) for c, n in cift_say.items() if n >= min_frekans and n > 0]
            if not aday:
                break
            en_iyi = max(aday)[1]
            birlesik = en_iyi[0] + en_iyi[1]
            self.merges.append(en_iyi)
            self._rank[en_iyi] = len(self.merges) - 1
            self._ekle(birlesik)

            for i in list(cift_yer.pop(en_iyi, set())):
                kel, adet = kelimeler[i], frekans[i]
                yeni: list[str] = []
                j = 0
                while j < len(kel):
                    if j < len(kel) - 1 and (kel[j], kel[j + 1]) == en_iyi:
                        yeni.append(birlesik)
                        j += 2
                    else:
                        yeni.append(kel[j])
                        j += 1
                if yeni == kel:  # eski (bayat) indeks: sözcük değişmedi
                    continue
                for a, b in zip(kel, kel[1:]):  # eski çiftleri çıkar
                    if (a, b) != en_iyi:
                        cift_say[(a, b)] -= adet
                kelimeler[i] = yeni
                for a, b in zip(yeni, yeni[1:]):  # yeni çiftleri ekle
                    cift_say[(a, b)] += adet
                    cift_yer.setdefault((a, b), set()).add(i)
            cift_say.pop(en_iyi, None)
        return self

    @staticmethod
    def _birlestir(kelime: tuple[str, ...], cift: tuple[str, str]) -> tuple[str, ...]:
        yeni: list[str] = []
        i = 0
        while i < len(kelime):
            if i < len(kelime) - 1 and (kelime[i], kelime[i + 1]) == cift:
                yeni.append(cift[0] + cift[1])
                i += 2
            else:
                yeni.append(kelime[i])
                i += 1
        return tuple(yeni)

    # ---- kodlama / çözme -------------------------------------------------------
    def _bpe(self, sembol: tuple[str, ...]) -> list[str]:
        parcalar = list(sembol)
        while len(parcalar) > 1:
            en_dusuk = None
            for i in range(len(parcalar) - 1):
                r = self._rank.get((parcalar[i], parcalar[i + 1]))
                if r is not None and (en_dusuk is None or r < en_dusuk[0]):
                    en_dusuk = (r, i)
            if en_dusuk is None:
                break
            i = en_dusuk[1]
            parcalar[i:i + 2] = [parcalar[i] + parcalar[i + 1]]
        return parcalar

    def _parca_kodla(self, parca: str) -> list[int]:
        if parca in self._onbellek:
            return self._onbellek[parca]
        ids: list[int] = []
        for t in self._bpe(_parca_sembolleri(parca)):
            if t in self._id:
                ids.append(self._id[t])
            else:  # bilinmeyen karakter: UTF-8 baytlarına düş
                ids.extend(self._id[f"<0x{b:02X}>"] for b in t.encode("utf-8"))
        self._onbellek[parca] = ids
        return ids

    def kodla(self, metin: str, bos_ekle: bool = False, eos_ekle: bool = False) -> list[int]:
        ids: list[int] = [self.bos_id] if bos_ekle else []
        for parcalar in on_isleme(metin, self.kucult, self.morfem):
            for parca in parcalar:
                ids.extend(self._parca_kodla(parca))
        if eos_ekle:
            ids.append(self.eos_id)
        return ids

    def coz(self, ids: list[int]) -> str:
        baytlar = bytearray()
        for i in ids:
            t = self.tokenler[i]
            if t in OZEL_TOKENLER:
                continue
            if _BAYT_RE.fullmatch(t):
                baytlar.append(int(t[3:5], 16))
            else:
                baytlar.extend(t.replace(ISARETCI, "").encode("utf-8"))
        return baytlar.decode("utf-8", errors="replace")

    def kelime_basina_token(self, metin: str) -> float:
        """Türkçe için temel verimlilik ölçütü: sözcük başına düşen token sayısı (düşük = iyi)."""
        sozcuk = len(re.findall(r"\w+", metin))
        return len(self.kodla(metin)) / sozcuk if sozcuk else 0.0

    # ---- kalıcılık -------------------------------------------------------------
    def sozluge(self) -> dict:
        return {"kucult": self.kucult, "morfem": self.morfem, "merges": [list(m) for m in self.merges], "tokenler": self.tokenler}

    @classmethod
    def sozlukten(cls, veri: dict) -> "MorfemBPE":
        t = cls(kucult=veri["kucult"], morfem=veri.get("morfem", True))
        t.tokenler = list(veri["tokenler"])
        t._id = {tok: i for i, tok in enumerate(t.tokenler)}
        t.merges = [tuple(m) for m in veri["merges"]]
        t._rank = {m: i for i, m in enumerate(t.merges)}
        return t
