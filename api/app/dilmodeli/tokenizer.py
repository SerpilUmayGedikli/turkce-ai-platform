"""Morfem-farkındalıklı BPE tokenizer.

Fikir: BPE birleştirmeleri kelime sınırlarını ve ek sınırlarını aşmaz. Önce her kelime
(kök, ek1, ek2, ...) olarak ayrılır (morfoloji.ek_ayir), birleştirmeler sadece tek bir
morfemin içinde yapılır. Böylece "ev", "ler", "imiz", "den" gibi parçalar sözcük
dağarcığında kendi kimliğini korur ve model "-ler" ekini her kökle yeniden öğrenmek
zorunda kalmaz. Türkçe bu konuda BPE'nin zorlandığı bir dildir (eklemeli yapı).

Kayıpsızlık: küçük harf, Büyük harf ("İstanbul") ve tamamı büyük ("TÜRKİYE") kelimeler
bayrak tokenlarıyla geri kazanılır. Karışık büyük/küçük harf ("iPhone") küçük harfe
normalize edilir; bu bilinen bir sınırlamadır.

Özel karakterler (U+E000-U+E002) iç işaretler için ayrılmıştır; girdide geçerlerse silinir.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from functools import lru_cache

from .morfoloji import ek_ayir, tr_lower, tr_upper

OZEL = ["<pad>", "<bos>", "<eos>", "<unk>"]
SINIR = ""   # morfem sınırı (kökle ek arası)
BUYUK = ""   # kelimenin ilk harfi büyük
TUMU = ""    # kelimenin tamamı büyük
ISARET_KARAKTERLER = "".join([SINIR, BUYUK, TUMU])
_PARCA = re.compile(r"\w+|[^\w]")  # kelime ya da tek bir karakter (boşluk ve noktalama dahil)


def _buyuk_mu(kelime: str) -> bool:
    return kelime[:1].isupper() or kelime[:1] == "İ"


def _kelime_bicimi(kelime: str) -> tuple[int, str]:
    """(bayrak, küçük harfli kelime). Bayrak: 0 yok, 1 ilk harf büyük, 2 tamamı büyük."""
    if len(kelime) > 1 and kelime.isupper():
        return 2, tr_lower(kelime)
    if _buyuk_mu(kelime):
        return 1, tr_lower(kelime)
    return 0, tr_lower(kelime)


class MorfemTokenizer:
    def __init__(self, tokenler: list[str], birlestirmeler: list[tuple[str, str]]):
        self.tokenler = list(tokenler)
        self.kimlik = {t: i for i, t in enumerate(self.tokenler)}
        self.sira = {p: i for i, p in enumerate(birlestirmeler)}
        self.birlestirmeler = list(birlestirmeler)
        self._onbellek: dict[str, list[str]] = {}

    # ------------------------------------------------------------------ eğitim
    @classmethod
    def egit(cls, metinler: list[str], hedef_boyut: int = 2000, en_az_sayi: int = 2) -> "MorfemTokenizer":
        sayac: Counter[str] = Counter()  # morfem -> frekans
        karakterler: set[str] = set()
        for metin in metinler:
            for parca in _PARCA.findall(_temiz(metin)):
                if parca.isalnum() or "_" in parca:
                    _, kucuk = _kelime_bicimi(parca)
                    kok, ekler = ek_ayir(kucuk)
                    for morfem in [kok, *ekler]:
                        sayac[morfem] += 1
                        karakterler.update(morfem)
                else:
                    karakterler.add(parca)
        # Bayt geri dönüşü: eğitimde görülmeyen karakter UTF-8 baytlarına ayrılır (<0xNN>).
        baytlar = [f"<0x{b:02X}>" for b in range(256)]
        tokenler = OZEL + [SINIR, BUYUK, TUMU] + baytlar + sorted(karakterler)
        tokenler = list(dict.fromkeys(tokenler))
        seqler = {m: list(m) for m in sayac}  # her morfem bir sembol dizisi
        birlestirmeler: list[tuple[str, str]] = []
        while len(tokenler) < hedef_boyut:
            cift: Counter[tuple[str, str]] = Counter()
            for m, seq in seqler.items():
                f = sayac[m]
                for a, b in zip(seq, seq[1:]):
                    cift[(a, b)] += f
            if not cift:
                break
            en_iyi, adet = max(cift.items(), key=lambda kv: (kv[1], kv[0]))
            if adet < en_az_sayi:
                break
            birlestirmeler.append(en_iyi)
            yeni = en_iyi[0] + en_iyi[1]
            tokenler.append(yeni)
            for m, seq in seqler.items():
                seqler[m] = _birlestir(seq, en_iyi, yeni)
        return cls(tokenler, birlestirmeler)

    # ------------------------------------------------------------ kodlama
    def _morfem_kodla(self, morfem: str) -> list[str]:
        if morfem in self._onbellek:
            return self._onbellek[morfem]
        seq = list(morfem)
        while len(seq) > 1:
            adaylar = [(self.sira[(a, b)], i) for i, (a, b) in enumerate(zip(seq, seq[1:])) if (a, b) in self.sira]
            if not adaylar:
                break
            _, i = min(adaylar)
            a, b = seq[i], seq[i + 1]
            seq = seq[:i] + [a + b] + seq[i + 2:]
        self._onbellek[morfem] = seq
        return seq

    def parcala(self, metin: str) -> list[str]:
        """Token dizgilerini döndürür (kimlik değil). Analiz ve hata ayıklama için."""
        return [t for t in self._dizi(metin)]

    def _dizi(self, metin: str) -> list[str]:
        cikti: list[str] = []
        for parca in _PARCA.findall(_temiz(metin)):
            if parca.isalnum() or "_" in parca:
                bayrak, kucuk = _kelime_bicimi(parca)
                if bayrak == 1:
                    cikti.append(BUYUK)
                elif bayrak == 2:
                    cikti.append(TUMU)
                kok, ekler = ek_ayir(kucuk)
                for i, morfem in enumerate([kok, *ekler]):
                    if i > 0:
                        cikti.append(SINIR)
                    cikti.extend(self._morfem_kodla(morfem))
            else:
                cikti.append(parca)
        return cikti

    def _kimlik_listesi(self, dizi: list[str]) -> list[int]:
        ids: list[int] = []
        for t in dizi:
            if t in self.kimlik:
                ids.append(self.kimlik[t])
            else:  # bilinmeyen karakter: UTF-8 baytları
                ids.extend(self.kimlik[f"<0x{b:02X}>"] for b in t.encode("utf-8"))
        return ids

    def kodla(self, metin: str, bos_eos: bool = False) -> list[int]:
        ids = self._kimlik_listesi(self._dizi(metin))
        if bos_eos:
            ids = [self.kimlik["<bos>"], *ids, self.kimlik["<eos>"]]
        return ids

    # ------------------------------------------------------------ çözme
    def coz(self, ids: list[int]) -> str:
        parcalar: list[str] = []
        bayt: list[int] = []
        for i in ids:
            t = self.tokenler[i] if 0 <= i < len(self.tokenler) else "<unk>"
            if t.startswith("<0x") and len(t) == 6:
                bayt.append(int(t[3:5], 16))
                continue
            if bayt:
                parcalar.append(bytes(bayt).decode("utf-8", errors="replace"))
                bayt = []
            if t in ("<pad>", "<bos>", "<eos>"):
                continue
            if t == "<unk>":
                t = "?"
            parcalar.append(t)
        if bayt:
            parcalar.append(bytes(bayt).decode("utf-8", errors="replace"))
        metin = "".join(parcalar).replace(SINIR, "")
        metin = re.sub(BUYUK + r"(\w+)", lambda m: tr_upper(m.group(1)[:1]) + m.group(1)[1:], metin)
        metin = re.sub(TUMU + r"(\w+)", lambda m: tr_upper(m.group(1)), metin)
        return metin

    @property
    def boyut(self) -> int:
        return len(self.tokenler)

    # ------------------------------------------------------------ kayıt
    def kaydet(self, yol: str) -> None:
        with open(yol, "w", encoding="utf-8") as f:
            json.dump({"tokenler": self.tokenler, "birlestirmeler": self.birlestirmeler}, f, ensure_ascii=False)

    @classmethod
    def yukle(cls, yol: str) -> "MorfemTokenizer":
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
        return cls(veri["tokenler"], [tuple(p) for p in veri["birlestirmeler"]])


def _temiz(metin: str) -> str:
    return "".join(c for c in metin if c not in ISARET_KARAKTERLER)


def _birlestir(seq: list[str], cift: tuple[str, str], yeni: str) -> list[str]:
    cikti: list[str] = []
    i = 0
    while i < len(seq):
        if i + 1 < len(seq) and (seq[i], seq[i + 1]) == cift:
            cikti.append(yeni)
            i += 2
        else:
            cikti.append(seq[i])
            i += 1
    return cikti
