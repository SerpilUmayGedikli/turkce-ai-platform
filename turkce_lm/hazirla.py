"""Veri hazırla: python -m turkce_lm.hazirla --kaynak wiki|culturax|fineweb2|yerel:<yol> --cikti veri/"""
from __future__ import annotations

import argparse
from itertools import islice
from pathlib import Path

from . import veri
from .tokenizer import TurkceTokenizer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", required=True)
    ap.add_argument("--cikti", default="veri")
    ap.add_argument("--maks_belge", type=int, default=200_000)
    ap.add_argument("--vocab", type=int, default=16000)
    ap.add_argument("--tokenizer_belge", type=int, default=30_000, help="tokenizer eğitimi için belge sayısı")
    ap.add_argument("--duz_bpe", action="store_true", help="biçimbilimsiz karşılaştırma tokenizer'ı")
    a = ap.parse_args()
    kaynak = (veri.yerel_belgeler(a.kaynak[6:]) if a.kaynak.startswith("yerel:")
              else veri.hf_belgeler(a.kaynak, a.maks_belge))
    belgeler = list(veri.temizle(kaynak))
    print(f"temiz belge: {len(belgeler)}")
    tok = TurkceTokenizer.egit(islice(belgeler, a.tokenizer_belge), a.vocab, bicimbilim=not a.duz_bpe)
    out = Path(a.cikti); out.mkdir(parents=True, exist_ok=True)
    tok.kaydet(out / "tokenizer.json")
    print("token sayıları (train, val):", veri.bin_yaz(belgeler, tok, out))


if __name__ == "__main__":
    main()
