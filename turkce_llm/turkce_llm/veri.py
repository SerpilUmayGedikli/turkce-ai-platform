"""Ücretsiz Türkçe veri hattı: HF akışı -> temizlik -> tekilleştirme -> token -> uint16 .bin.

Kaynaklar (hepsi ücretsiz): wikimedia/wikipedia (20231101.tr), HuggingFaceFW/fineweb-2 (tur_Latn, ODC-By),
isteğe bağlı yerel .txt klasörü. Kalite süzgeçleri FineWeb/Gopher kurallarından uyarlandı.
"""
from __future__ import annotations
import hashlib
import os
import re
from typing import Iterator

import numpy as np

from . import dilbilgisi as dg

KAYNAKLAR = {
    "wiki": ("wikimedia/wikipedia", "20231101.tr", "train", "text"),
    "fineweb2": ("HuggingFaceFW/fineweb-2", "tur_Latn", "train", "text"),
}
TR_HARF = set("abcçdefgğhıijklmnoöprsştuüvyz")


def kalite_ok(m: str) -> bool:
    if not (200 <= len(m) <= 200_000):
        return False
    harfler = [h for h in dg.kucuk_harf(m) if h.isalpha()]
    if len(harfler) < 0.6 * len(m):
        return False
    tr = sum(h in TR_HARF for h in harfler) / max(len(harfler), 1)
    if tr < 0.92:                                   # Türkçe olmayan alfabe/dil
        return False
    satirlar = [s for s in m.split("\n") if s.strip()]
    if satirlar and len(set(satirlar)) < 0.7 * len(satirlar):   # tekrarlı satır (Gopher)
        return False
    kelimeler = m.split()
    if kelimeler and len(set(kelimeler)) / len(kelimeler) < 0.2:
        return False
    if re.search(r"lorem ipsum|javascript'i etkinleştir|çerez politikası", m, re.I):
        return False
    return True


def metin_akisi(kaynak: str, azami: int | None = None) -> Iterator[str]:
    if os.path.isdir(kaynak):
        for kok, _, dosyalar in os.walk(kaynak):
            for d in dosyalar:
                if d.endswith(".txt"):
                    with open(os.path.join(kok, d), encoding="utf-8", errors="ignore") as f:
                        yield f.read()
        return
    from datasets import load_dataset
    ad, alt, bolum, alan = KAYNAKLAR[kaynak]
    ds = load_dataset(ad, alt, split=bolum, streaming=True)
    for i, ex in enumerate(ds):
        if azami and i >= azami:
            return
        yield ex[alan]


def hazirla(kaynaklar: list[str], tokenizer, cikti: str, azami_belge: int | None = None,
            val_orani: float = 0.005) -> dict:
    """Belgeleri token'lar, EOS ile ayırır; train.bin / val.bin yazar (uint16 -> sözlük < 65536)."""
    assert tokenizer.sozluk_boyu < 65536
    os.makedirs(cikti, exist_ok=True)
    goruldu: set[bytes] = set()
    tr = open(os.path.join(cikti, "train.bin"), "wb"); va = open(os.path.join(cikti, "val.bin"), "wb")
    n = {"belge": 0, "elenen": 0, "tekrar": 0, "token_train": 0, "token_val": 0}
    for k in kaynaklar:
        for m in metin_akisi(k, azami_belge):
            m = dg.normalize(m)
            if not kalite_ok(m):
                n["elenen"] += 1; continue
            h = hashlib.blake2b(re.sub(r"\W+", "", dg.kucuk_harf(m))[:2000].encode(), digest_size=12).digest()
            if h in goruldu:                       # yaklaşık tekrar: ilk 2000 harf özdeşse at
                n["tekrar"] += 1; continue
            goruldu.add(h)
            ids = np.asarray(tokenizer.kodla(m, eos=True), dtype=np.uint16)
            hedef, anahtar = (va, "token_val") if int(h[0]) < 256 * val_orani else (tr, "token_train")
            hedef.write(ids.tobytes()); n[anahtar] += len(ids); n["belge"] += 1
    tr.close(); va.close()
    return n


class BinVeri:
    """Bellek-eşlemeli rastgele pencere örnekleyici."""
    def __init__(self, yol: str, seq: int):
        self.a = np.memmap(yol, dtype=np.uint16, mode="r"); self.seq = seq

    def parti(self, b: int, cihaz):
        import torch
        ix = np.random.randint(0, len(self.a) - self.seq - 1, b)
        x = torch.from_numpy(np.stack([self.a[i:i + self.seq].astype(np.int64) for i in ix]))
        y = torch.from_numpy(np.stack([self.a[i + 1:i + 1 + self.seq].astype(np.int64) for i in ix]))
        return x.to(cihaz), y.to(cihaz)
