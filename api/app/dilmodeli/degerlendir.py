"""Ölçümler: doğrulama kaybı/perplexity, token/kelime oranı (fertility) ve Türkçe morfoloji skoru.

Morfoloji skoru: metindeki kelimelerin ne kadarı ünlü uyumuna aykırı bir ek taşıyor?
Üretilen metin için bu oran, eğitim metninin oranına yakınsa model uyumu öğrenmiş demektir.
Bu bir yaklaşık ölçüttür (kural tabanlı ayırma), dilbilgisi değerlendirmesi değildir.
"""

from __future__ import annotations

import math
import re

import torch

from .egitim import dogrulama_kaybi
from .model import TurkceDilModeli
from .morfoloji import harmoni_ihlali
from .tokenizer import MorfemTokenizer

_TURKCE_KELIME = re.compile(r"[a-zçğıöşüA-ZÇĞİÖŞÜ]+")


def perplexity(model: TurkceDilModeli, tok: MorfemTokenizer, metinler: list[str]) -> dict:
    ids: list[int] = []
    for m in metinler:
        ids.extend(tok.kodla(m))
    veri = torch.tensor(ids, dtype=torch.long)
    kayip = dogrulama_kaybi(model, veri)  # nat / token
    karakter = sum(len(m) for m in metinler)
    tokenler_per_karakter = len(ids) / max(1, karakter)
    bit_per_karakter = kayip / math.log(2) * tokenler_per_karakter
    return {
        "kayip": kayip,
        "perplexity": math.exp(min(kayip, 50)),
        "bit_per_karakter": bit_per_karakter,
    }


def fertility(tok: MorfemTokenizer, metinler: list[str]) -> dict:
    """Kelime başına token sayısı. Düşük = daha verimli tokenizer."""
    kelime = sum(len(_TURKCE_KELIME.findall(m)) for m in metinler)
    token = sum(len(tok.kodla(m)) for m in metinler)
    return {"kelime": kelime, "token": token, "token_per_kelime": token / max(1, kelime)}


def morfoloji_skoru(metin: str) -> dict:
    """Ünlü uyumuna aykırı kelime oranı (düşük = iyi)."""
    kelimeler = [k for k in _TURKCE_KELIME.findall(metin) if len(k) > 2]
    if not kelimeler:
        return {"kelime": 0, "uyumsuz_oran": 0.0}
    ihlalli = sum(1 for k in kelimeler if harmoni_ihlali(k))
    return {"kelime": len(kelimeler), "uyumsuz_oran": ihlalli / len(kelimeler)}


def tum_olcumler(model: TurkceDilModeli, tok: MorfemTokenizer, referans: list[str], uretilen: str) -> dict:
    return {
        "dil_modeli": perplexity(model, tok, referans),
        "tokenizer": fertility(tok, referans),
        "morfoloji_referans": morfoloji_skoru(" ".join(referans)),
        "morfoloji_uretilen": morfoloji_skoru(uretilen),
    }
