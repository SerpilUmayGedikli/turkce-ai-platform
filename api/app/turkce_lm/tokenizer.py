"""Morfem sınırına saygılı byte-BPE tokenizer'ı (Türkçe için).

Fikir: standart BPE, "evlerimizden" gibi bir sözcüğü istatistiğe göre rastgele keser
(ör. "evl|eri|mizd|en"). Türkçede ise anlam ekten gelir; token sınırları morfem sınırlarıyla
çakışırsa model ek ve kökleri daha kolay öğrenir. Bu tokenizer:

  1. Her sözcüğü morfemlerine böler (morfoloji.bol).
  2. BPE birleştirmelerini yalnızca AYNI morfem içinde yapar: iki morfem bir token olamaz.
  3. Temel alfabe 256 byte'tır: her UTF-8 metni kayıpsız kodlar ve çözer (bilinmeyen karakter yok).

Ödün: aynı kelime sayısında token sayısı biraz artar (morfem sınırları birleştirmeyi keser).
Bunu bilerek ölçüyoruz: degerlendirme.py "token başına byte" ve "sınır hizası" metriklerini raporlar.

Kullanım:
    tok = MorfolojikTokenizer.egit(metinler, boyut=4000, morfolojik=True)
    ids = tok.kodla("Evlerimizden geldik.")
    tok.coz(ids) == "Evlerimizden geldik."
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .morfoloji import bol_onbellekli

# Ön işleme: boşlukla başlayan sözcük / sayı / tek noktalama / boşluk dizisi. Tüm parçaların
# birleşimi girdi metnine eşittir (kayıpsız).
_ON_ISLEME = re.compile(r"\s*[^\W\d_]+|\s*\d+|\s*[^\w\s]|\s*_|\s+")

BASLANGIC_OZEL = ("<|bos|>", "<|kullanici|>", "<|asistan|>", "<|dusunce|>", "<|son|>")


def _segmentler(parca: str, morfolojik: bool) -> list[bytes]:
    """Bir ön-işleme parçasını BPE'nin birleştirme yapacağı segmentlere böler."""
    bas = len(parca) - len(parca.lstrip())
    onek, govde = parca[:bas], parca[bas:]
    if not govde:
        return [parca.encode("utf-8")]
    if not morfolojik or not govde.isalpha():
        return [(onek + govde).encode("utf-8")]
    parcalar = bol_onbellekli(govde)
    segmentler = [onek + parcalar[0][0]] + [p for p, _ in parcalar[1:]]
    return [s.encode("utf-8") for s in segmentler]


class MorfolojikTokenizer:
    def __init__(self, merges: list[tuple[int, int]], ozel: list[str] | None = None,
                 morfolojik: bool = True):
        self.merges = list(merges)
        self.ozel = list(ozel or BASLANGIC_OZEL)
        self.morfolojik = morfolojik
        self._rank = {pair: i for i, pair in enumerate(self.merges)}
        self._bayt = [bytes([i]) for i in range(256)]
        for a, b in self.merges:
            self._bayt.append(self._bayt[a] + self._bayt[b])
        self.temel_boyut = 256 + len(self.merges)
        self.ozel_id = {s: self.temel_boyut + i for i, s in enumerate(self.ozel)}
        self._onbellek: dict[bytes, list[int]] = {}
        self._ozel_desen = (re.compile("(" + "|".join(re.escape(s) for s in self.ozel) + ")")
                            if self.ozel else None)

    # ------------------------------------------------------------- boyut
    @property
    def boyut(self) -> int:
        return self.temel_boyut + len(self.ozel)

    # ------------------------------------------------------------- eğitim
    @classmethod
    def egit(cls, metinler, boyut: int = 4000, morfolojik: bool = True,
             ozel: list[str] | None = None) -> "MorfolojikTokenizer":
        """BPE birleştirmelerini öğrenir. boyut: temel 256 + birleştirme sayısı (özel tokenlar hariç)."""
        if boyut <= 256:
            raise ValueError("boyut 256'dan büyük olmalı")
        frekans: Counter = Counter()
        for metin in metinler:
            for parca in _ON_ISLEME.findall(metin):
                for seg in _segmentler(parca, morfolojik):
                    frekans[tuple(seg)] += 1
        # Her segment bir simge listesi (ilk başta byte değerleri)
        kelimeler = [list(seg) for seg in frekans]
        agirliklar = list(frekans.values())

        cift_say: Counter = Counter()
        cift_yer: dict[tuple[int, int], set[int]] = defaultdict(set)
        for i, k in enumerate(kelimeler):
            for a, b in zip(k, k[1:]):
                cift_say[(a, b)] += agirliklar[i]
                cift_yer[(a, b)].add(i)

        merges: list[tuple[int, int]] = []
        yeni_id = 256
        while yeni_id < boyut and cift_say:
            en_iyi, sayi = max(cift_say.items(), key=lambda kv: (kv[1], kv[0]))
            if sayi < 2:
                break
            merges.append(en_iyi)
            for i in list(cift_yer.get(en_iyi, ())):
                k, w = kelimeler[i], agirliklar[i]
                # eski çiftleri çıkar
                for a, b in zip(k, k[1:]):
                    cift_say[(a, b)] -= w
                    if cift_say[(a, b)] <= 0:
                        del cift_say[(a, b)]
                # birleştir
                yeni, j = [], 0
                while j < len(k):
                    if j + 1 < len(k) and (k[j], k[j + 1]) == en_iyi:
                        yeni.append(yeni_id)
                        j += 2
                    else:
                        yeni.append(k[j])
                        j += 1
                kelimeler[i] = yeni
                for a, b in zip(yeni, yeni[1:]):
                    cift_say[(a, b)] += w
                    cift_yer[(a, b)].add(i)
            cift_yer.pop(en_iyi, None)
            yeni_id += 1
        return cls(merges, ozel=ozel, morfolojik=morfolojik)

    # ------------------------------------------------------------- kodlama
    def _bpe(self, bayt: bytes) -> list[int]:
        onb = self._onbellek.get(bayt)
        if onb is not None:
            return onb
        simgeler = list(bayt)
        while len(simgeler) >= 2 and self._rank:
            en_dusuk = None
            for a, b in zip(simgeler, simgeler[1:]):
                r = self._rank.get((a, b))
                if r is not None and (en_dusuk is None or r < en_dusuk[0]):
                    en_dusuk = (r, (a, b))
            if en_dusuk is None:
                break
            a, b = en_dusuk[1]
            yeni_id = 256 + en_dusuk[0]
            yeni, j = [], 0
            while j < len(simgeler):
                if j + 1 < len(simgeler) and simgeler[j] == a and simgeler[j + 1] == b:
                    yeni.append(yeni_id)
                    j += 2
                else:
                    yeni.append(simgeler[j])
                    j += 1
            simgeler = yeni
        if len(self._onbellek) < 200_000:
            self._onbellek[bayt] = simgeler
        return simgeler

    def kodla(self, metin: str, ozel: bool = False) -> list[int]:
        """Metni token id'lerine çevirir. ozel=True ise <|...|> özel tokenlarını da tanır."""
        parcalar = [metin]
        if ozel and self._ozel_desen is not None:
            parcalar = [p for p in self._ozel_desen.split(metin) if p != ""]
        ids: list[int] = []
        for p in parcalar:
            if p in self.ozel_id and ozel:
                ids.append(self.ozel_id[p])
                continue
            for parca in _ON_ISLEME.findall(p):
                for seg in _segmentler(parca, self.morfolojik):
                    ids.extend(self._bpe(seg))
        return ids

    def sinirlar(self, metin: str) -> list[tuple[int, int]]:
        """Her token için (başlangıç, bitiş) bayt konumları. Hizalama ölçümü için."""
        out, konum = [], 0
        for tid in self.kodla(metin):
            uzunluk = len(self._bayt[tid]) if tid < self.temel_boyut else 0
            out.append((konum, konum + uzunluk))
            konum += uzunluk
        return out

    # ------------------------------------------------------------- çözme
    def coz(self, ids, ozel_goster: bool = False) -> str:
        """Token id'lerini metne çevirir. Özel tokenlar varsayılan olarak atlanır."""
        ters = {v: k for k, v in self.ozel_id.items()}
        bayt: list[bytes] = []
        for tid in ids:
            if tid in ters:
                if ozel_goster:
                    bayt.append(ters[tid].encode("utf-8"))
                continue
            if 0 <= tid < self.temel_boyut:
                bayt.append(self._bayt[tid])
        return b"".join(bayt).decode("utf-8", errors="replace")

    # ------------------------------------------------------------- kayıt
    def kaydet(self, klasor: str | Path) -> None:
        klasor = Path(klasor)
        klasor.mkdir(parents=True, exist_ok=True)
        veri = {"tip": "morfolojik-bpe" if self.morfolojik else "bpe",
                "merges": [list(p) for p in self.merges], "ozel": self.ozel,
                "morfolojik": self.morfolojik}
        (klasor / "tokenizer.json").write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def yukle(cls, klasor: str | Path) -> "MorfolojikTokenizer":
        veri = json.loads((Path(klasor) / "tokenizer.json").read_text(encoding="utf-8"))
        return cls([tuple(p) for p in veri["merges"]], ozel=veri["ozel"],
                   morfolojik=veri["morfolojik"])
