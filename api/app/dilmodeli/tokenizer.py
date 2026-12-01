"""Morfeme duyarlı byte-level BPE tokenizer'ı.

Standart BPE, Türkçede sık görülen ekleri ("lerimizden", "ımızdan") bazen kelime sınırını
aşan birleşimlerle böler: token sınırları morfem sınırlarına denk gelmez ve model
"-den" ekini her seferinde farklı parçalardan öğrenmek zorunda kalır.

Burada yaklaşım MorphBPE fikrine dayanır (ACL Findings 2026): birleştirme (merge)
kuralları yalnızca morfem parçalarının içinde öğrenilir. Parçalar arasında birleşme
olmaz. Kodlama da aynı parçalamayla yapılır, bu yüzden eğitimde uygulanan kısıt
kodlamada da geçerlidir.

Kayıpsızlık: Taban alfabe 256 bayttır. Her parça bayt dizisine çevrilir ve birleştirmeler
bayt dizisi üzerinde yapılır. Bu yüzden her metin, Unicode dışına çıkmadan geri çözülür
(decode(encode(x)) == x). Bu, Türkçe karakterler (ı, İ, ğ, ş) için de geçerlidir.

Morfolojik mod kapalıysa aynı algoritma kelime bazlı çalışır (GPT-2 tarzı). Bu, iki
yaklaşımı karşılaştırmak için kullanılır: `dogurganlik` ölçüsü kelime başına token sayısıdır.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Iterable

from .filoloji import parcala

# Her ön işleme parçası isteğe bağlı boşlukla başlar; birleşimi her zaman metnin kendisidir.
_ON_ISLEME = re.compile(
    r"\s*[A-Za-zÇĞİÖŞÜçğıöşüâîû]+"  # harf dizisi (Türkçe harfler dahil)
    r"|\s*[0-9]+"  # sayı
    r"|\s*[^\sA-Za-zÇĞİÖŞÜçğıöşüâîû0-9]"  # tek noktalama/sembol
    r"|\s+"  # kalan boşluk
)
_HARF = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüâîû]")

OZEL_ISARETLER = ("<|bos|>", "<|eos|>", "<|pad|>", "<|kullanici|>", "<|asistan|>")


def on_isleme(metin: str, morfolojik: bool = True) -> list[str]:
    """Metni BPE'nin birleştirme yapamayacağı parçalara böler."""
    parcalar: list[str] = []
    for p in _ON_ISLEME.findall(metin):
        if morfolojik and _HARF.search(p):
            bosluk = p[: len(p) - len(p.lstrip())]
            harfler = p.lstrip()
            morfemler = parcala(harfler)
            # ilk morfemin başına boşluk eklenir; böylece boşluk bir morfemden ayrılmaz
            ilk = bosluk + morfemler[0]
            parcalar.append(ilk)
            parcalar.extend(morfemler[1:])
        else:
            parcalar.append(p)
    return parcalar


class MorfBPE:
    """Morfeme duyarlı (ya da kelime bazlı) byte-level BPE."""

    def __init__(self, morfolojik: bool = True):
        self.morfolojik = morfolojik
        self.birlestirmeler: list[tuple[int, int]] = []  # sıra = öncelik
        self._sira: dict[tuple[int, int], int] = {}
        self.ozel: dict[str, int] = {}
        self._onbellek: dict[str, tuple[int, ...]] = {}

    # ----- boyut ve sözlük
    @property
    def taban(self) -> int:
        return 256 + len(self.birlestirmeler)

    @property
    def boyut(self) -> int:
        return self.taban + len(self.ozel)

    def _bayt_sozlugu(self) -> dict[int, bytes]:
        sozluk = {i: bytes([i]) for i in range(256)}
        for k, (a, b) in enumerate(self.birlestirmeler):
            sozluk[256 + k] = sozluk[a] + sozluk[b]
        return sozluk

    # ----- eğitim
    def egit(self, metinler: Iterable[str], hedef_boyut: int = 4096) -> "MorfBPE":
        """Birleştirmeleri öğrenir. hedef_boyut: özel işaretler dahil toplam sözlük boyutu."""
        if hedef_boyut <= 256 + len(OZEL_ISARETLER):
            raise ValueError("hedef_boyut 256 + özel işaret sayısından büyük olmalı")
        sayac: Counter[tuple[int, ...]] = Counter()
        for metin in metinler:
            for parca in on_isleme(metin, self.morfolojik):
                sayac[tuple(parca.encode("utf-8"))] += 1
        kelimeler = [[list(k), v] for k, v in sayac.items() if len(k) > 1]

        self.birlestirmeler = []
        self._sira = {}
        self._onbellek = {}
        hedef_birlestirme = hedef_boyut - 256 - len(OZEL_ISARETLER)
        while len(self.birlestirmeler) < hedef_birlestirme:
            cift: Counter[tuple[int, int]] = Counter()
            for ids, n in kelimeler:
                for a, b in zip(ids, ids[1:]):
                    cift[(a, b)] += n
            if not cift:
                break
            # En sık çift; eşitlikte küçük çift (deterministik sonuç)
            en_iyi, adet = max(cift.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
            if adet < 2:
                break
            yeni = 256 + len(self.birlestirmeler)
            self._sira[en_iyi] = len(self.birlestirmeler)
            self.birlestirmeler.append(en_iyi)
            for kelime in kelimeler:
                kelime[0] = _birlestir(kelime[0], en_iyi, yeni)
            kelimeler = [k for k in kelimeler if len(k[0]) > 1]

        self.ozel = {isaret: self.taban + i for i, isaret in enumerate(OZEL_ISARETLER)}
        return self

    # ----- kodlama / çözme
    def _parca_kodla(self, parca: str) -> tuple[int, ...]:
        if parca in self._onbellek:
            return self._onbellek[parca]
        ids = list(parca.encode("utf-8"))
        while len(ids) > 1:
            en_iyi, konum = None, None
            for i in range(len(ids) - 1):
                sira = self._sira.get((ids[i], ids[i + 1]))
                if sira is not None and (en_iyi is None or sira < en_iyi):
                    en_iyi, konum = sira, i
            if en_iyi is None:
                break
            ids = ids[:konum] + [256 + en_iyi] + ids[konum + 2 :]
        self._onbellek[parca] = tuple(ids)
        return self._onbellek[parca]

    def kodla(self, metin: str) -> list[int]:
        sonuc: list[int] = []
        for parca in on_isleme(metin, self.morfolojik):
            sonuc.extend(self._parca_kodla(parca))
        return sonuc

    def coz(self, ids: Iterable[int]) -> str:
        sozluk = self._bayt_sozlugu()
        ozel_ters = {v: k for k, v in self.ozel.items()}
        bayt = bytearray()
        for i in ids:
            if i in ozel_ters:
                continue  # özel işaretler çıktıya yazılmaz
            bayt.extend(sozluk[i])
        return bytes(bayt).decode("utf-8", errors="replace")

    def dogurganlik(self, metinler: Iterable[str]) -> float:
        """Kelime başına token sayısı (düşük = daha verimli). Türkçe harf dizileri sayılır."""
        token = kelime = 0
        for metin in metinler:
            kelime += len(_HARF_KELIME.findall(metin))
            token += len(self.kodla(metin))
        return token / max(kelime, 1)

    # ----- kayıt
    def kaydet(self, yol: str | Path) -> None:
        veri = {
            "tur": "morf_bpe_v1",
            "morfolojik": self.morfolojik,
            "birlestirmeler": self.birlestirmeler,
            "ozel": self.ozel,
        }
        Path(yol).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path) -> "MorfBPE":
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        if veri.get("tur") != "morf_bpe_v1":
            raise ValueError("Bilinmeyen tokenizer biçimi")
        t = cls(morfolojik=veri["morfolojik"])
        t.birlestirmeler = [tuple(x) for x in veri["birlestirmeler"]]
        t._sira = {p: i for i, p in enumerate(t.birlestirmeler)}
        t._onbellek = {}
        t.ozel = {k: int(v) for k, v in veri["ozel"].items()}
        return t


_HARF_KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüâîû]+")


def _birlestir(ids: list[int], cift: tuple[int, int], yeni: int) -> list[int]:
    a, b = cift
    cikti: list[int] = []
    i = 0
    while i < len(ids):
        if i < len(ids) - 1 and ids[i] == a and ids[i + 1] == b:
            cikti.append(yeni)
            i += 2
        else:
            cikti.append(ids[i])
            i += 1
    return cikti
