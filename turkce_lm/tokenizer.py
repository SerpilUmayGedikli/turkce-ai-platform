"""Biçimbirim-bilinçli bayt-düzeyi BPE tokenizer (saf Python, bağımlılık yok).

Fikir (arXiv 2508.14292 / 2602.06942 ile uyumlu, basit sürüm):
  1. Metin Türkçe kurala göre küçültülür; büyük harf bilgisi <B>/<BB> belirteciyle taşınır
     (böylece "Ev", "ev", "EV" tek bir sözcük sembolünü paylaşır, sözlük israfı olmaz).
  2. Her sözcük korpustan öğrenilen sözlük + ünlü uyumlu ek listesiyle kök+ek parçalarına ayrılır.
  3. BPE birleştirmeleri parça sınırını ASLA geçmez; böylece "-lar", "-dan", "-yor" gibi ekler
     bütün belirteç olarak öğrenilir. Bayt düzeyinde olduğu için <unk> yoktur, kayıpsızdır.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import turkce as tr

ÖZEL = ["<pad>", "<bos>", "<eos>", "<B>", "<BB>"]
PAD, BOS, EOS, BÜYÜK1, BÜYÜK2 = range(5)
BAYT_ISLEM = len(ÖZEL)  # bayt b -> id BAYT_ISLEM + b

_PARCA = re.compile(r" ?[^\W\d_]+|\d| ?\d|[^\S\n]*\n+|\s+(?!\S)|\s| ?[^\s\w]+", re.UNICODE)
_KELİME = re.compile(r"( ?)([^\W\d_]+)$", re.UNICODE)


def _biçim(kelime: str) -> tuple[str, int]:
    """Küçültülmüş sözcük + büyük harf bayrağı (0 yok, 1 ilk harf, 2 tümü). Kayıpsız değilse (-1)."""
    k = tr.kucult(kelime)
    if k == kelime:
        return k, 0
    if tr.basharf_buyut(k) == kelime:
        return k, 1
    if len(kelime) > 1 and tr.buyut(k) == kelime:
        return k, 2
    return kelime, 0  # iPhone gibi karışık: olduğu gibi bırak


class TurkceTokenizer:
    def __init__(self, birlesmeler: list[tuple[int, int]] | None = None,
                 sozluk: set[str] | None = None, bicimbilim: bool = True):
        self.birlesmeler = birlesmeler or []
        self.sozluk = sozluk or set()
        self.bicimbilim = bicimbilim
        self._ekler = tr.ek_listesi()
        self._hazırla()

    def _hazırla(self):
        self.sira = {p: BAYT_ISLEM + 256 + i for i, p in enumerate(self.birlesmeler)}
        self.vocab_size = BAYT_ISLEM + 256 + len(self.birlesmeler)
        self._bayt = {i: bytes([i - BAYT_ISLEM]) for i in range(BAYT_ISLEM, BAYT_ISLEM + 256)}
        for p, i in self.sira.items():
            self._bayt[i] = self._bayt[p[0]] + self._bayt[p[1]]
        self._onbellek: dict[str, list[int]] = {}

    # ---- biçimbilim ----
    def kok_ek(self, kelime: str) -> list[str]:
        """'evlerinizden' -> ['ev','lerin','izden'] gibi; sözlük yoksa bölmez."""
        if not self.bicimbilim or len(kelime) < 4 or not self.sozluk:
            return [kelime]
        def ara(kalan: str, derinlik: int):
            if kalan in self.sozluk:
                return []
            if derinlik == 0:
                return None
            for ek in self._ekler:
                if len(kalan) - len(ek) >= 2 and kalan.endswith(ek):
                    kok = kalan[: -len(ek)]
                    if not tr.unlu_uyumlu_ek_mi(kok, ek):
                        continue
                    r = ara(kok, derinlik - 1)
                    if r is not None:
                        return r + [ek]
            return None

        zincir = ara(kelime, 4)
        if not zincir:
            return [kelime]
        kok = kelime[: len(kelime) - len("".join(zincir))]
        return [kok] + zincir

    def _segmentler(self, metin: str):
        """Metni (bayt dizisi, bayrak) segmentlerine böler; bayrak yalnızca sözcük başında."""
        for m in _PARCA.finditer(metin):
            p = m.group()
            w = _KELİME.fullmatch(p)
            if not w:
                yield p.encode(), 0
                continue
            boşluk, kelime = w.group(1), w.group(2)
            kucuk, bayrak = _biçim(kelime)
            parcalar = self.kok_ek(kucuk)
            for i, s in enumerate(parcalar):
                önek = boşluk if i == 0 else ""
                yield (önek + s).encode(), (bayrak if i == 0 else 0)

    # ---- BPE ----
    def _bpe(self, b: bytes) -> list[int]:
        ids = [BAYT_ISLEM + x for x in b]
        while len(ids) > 1:
            en = min(((self.sira.get((a, c), 1 << 60), i) for i, (a, c) in enumerate(zip(ids, ids[1:]))))
            if en[0] == 1 << 60:
                break
            r, i = en
            ids[i:i + 2] = [r]
        return ids

    def encode(self, metin: str, bos: bool = False, eos: bool = False) -> list[int]:
        metin = tr.normallestir(metin)
        out = [BOS] if bos else []
        for b, bayrak in self._segmentler(metin):
            if bayrak:
                out.append(BÜYÜK1 if bayrak == 1 else BÜYÜK2)
            c = self._onbellek.get(b)
            if c is None:
                c = self._bpe(b)
                if len(self._onbellek) < 500_000:
                    self._onbellek[b] = c
            out.extend(c)
        if eos:
            out.append(EOS)
        return out

    def decode(self, ids: list[int]) -> str:
        parcalar: list[bytes] = []
        bayrak = 0
        for i in ids:
            if i < BAYT_ISLEM:
                if i == BÜYÜK1:
                    bayrak = 1
                elif i == BÜYÜK2:
                    bayrak = 2
                continue
            b = self._bayt[i]
            if bayrak:
                parcalar.append((b, bayrak))  # type: ignore[arg-type]
                bayrak = 0
            else:
                parcalar.append(b)
        # bayrak, bayrağı izleyen ilk parçanın ilk SÖZCÜĞÜNE uygulanır; kelime sonu bir sonraki
        # boşluk/noktalama olan parçadır. Bayt kümesini birleştirip sonradan işleriz.
        return self._birlestir(parcalar)

    def _birlestir(self, parcalar) -> str:
        # Bayrakları işaretçi karakterlerle metne gömüp tek geçişte uygula.
        ham = bytearray()
        for p in parcalar:
            if isinstance(p, tuple):
                ham += b"\x01" if p[1] == 1 else b"\x02"
                ham += p[0]
            else:
                ham += p
        s = ham.decode("utf-8", errors="replace")

        def uygula(m: re.Match) -> str:
            boşluk, kelime = m.group(2), m.group(3)
            return boşluk + (tr.basharf_buyut(kelime) if m.group(1) == "\x01" else tr.buyut(kelime))

        return re.sub(r"([\x01\x02])( ?)([^\W\d_]+)", uygula, s)

    # ---- eğitim ----
    @classmethod
    def egit(cls, metinler, vocab_size: int = 16000, bicimbilim: bool = True,
             min_kok: int = 5, maks_sozluk: int = 80000, ilerleme: bool = True) -> "TurkceTokenizer":
        """`metinler`: str üreten yinelenebilir (bir kez dolaşılır, bellekte tutulur)."""
        metinler = [tr.normallestir(m) for m in metinler]
        sayac: Counter = Counter()
        for m in metinler:
            for w in re.findall(r"[^\W\d_]+", m):
                sayac[tr.kucult(w)] += 1
        sozluk = {w for w, c in sayac.most_common(maks_sozluk) if c >= min_kok and len(w) >= 2} if bicimbilim else set()
        tok = cls([], sozluk, bicimbilim)

        segs: Counter = Counter()
        for m in metinler:
            for b, _ in tok._segmentler(m):
                segs[b] += 1
        kelimeler = [([BAYT_ISLEM + x for x in b], c) for b, c in segs.items()]
        n_birlesme = max(0, vocab_size - BAYT_ISLEM - 256)
        birlesmeler = _bpe_egit(kelimeler, n_birlesme, ilerleme)
        return cls(birlesmeler, sozluk, bicimbilim)

    # ---- kayıt ----
    def kaydet(self, yol: str | Path):
        Path(yol).write_text(json.dumps({
            "birlesmeler": self.birlesmeler, "sozluk": sorted(self.sozluk),
            "bicimbilim": self.bicimbilim, "ozel": ÖZEL}, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path) -> "TurkceTokenizer":
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
        return cls([tuple(p) for p in d["birlesmeler"]], set(d["sozluk"]), d["bicimbilim"])


def _bpe_egit(kelimeler: list[tuple[list[int], int]], n: int, ilerleme: bool) -> list[tuple[int, int]]:
    """Artımlı BPE: çift sayıları ve çift->sözcük indeksi tutulur."""
    kel = [w for w, _ in kelimeler]
    frek = [c for _, c in kelimeler]
    sayim: dict[tuple[int, int], int] = defaultdict(int)
    yer: dict[tuple[int, int], set[int]] = defaultdict(set)
    for i, w in enumerate(kel):
        for p in zip(w, w[1:]):
            sayim[p] += frek[i]
            yer[p].add(i)
    birlesmeler: list[tuple[int, int]] = []
    sonraki = BAYT_ISLEM + 256
    for adim in range(n):
        if not sayim:
            break
        en = max(sayim.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
        p, c = en
        if c < 2:
            break
        birlesmeler.append(p)
        for i in list(yer[p]):
            w = kel[i]
            yeni, j = [], 0
            while j < len(w):
                if j < len(w) - 1 and w[j] == p[0] and w[j + 1] == p[1]:
                    yeni.append(sonraki)
                    j += 2
                else:
                    yeni.append(w[j])
                    j += 1
            for q in zip(w, w[1:]):
                sayim[q] -= frek[i]
                if sayim[q] <= 0:
                    del sayim[q]
            for q in zip(yeni, yeni[1:]):
                sayim[q] += frek[i]
                yer[q].add(i)
            kel[i] = yeni
        yer.pop(p, None)
        sayim.pop(p, None)
        sonraki += 1
        if ilerleme and (adim + 1) % 1000 == 0:
            print(f"  BPE birleştirme {adim + 1}/{n}", flush=True)
    return birlesmeler
