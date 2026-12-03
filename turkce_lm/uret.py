"""Metin üret: python -m turkce_lm.uret --ckpt ckpt/son.pt --veri veri/ --istem "Türkiye'nin"""
from __future__ import annotations

import argparse

import torch

from .model import Ayar, TurkceGPT
from .tokenizer import EOS, TurkceTokenizer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--veri", required=True)
    ap.add_argument("--istem", default="Türkiye")
    ap.add_argument("--yeni", type=int, default=120)
    ap.add_argument("--sicaklik", type=float, default=0.8)
    a = ap.parse_args()
    tok = TurkceTokenizer.yukle(f"{a.veri}/tokenizer.json")
    ck = torch.load(a.ckpt, map_location="cpu")
    m = TurkceGPT(Ayar(**ck["ayar"]))
    m.load_state_dict(ck["model"])
    ids = torch.tensor([tok.encode(a.istem, bos=True)])
    print(tok.decode(m.uret(ids, a.yeni, a.sicaklik, eos=EOS)[0].tolist()))


if __name__ == "__main__":
    main()
