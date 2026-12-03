"""Eğitim: python -m turkce_lm.egit --veri veri/ --cikti ckpt/ [--boyut kucuk]"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import numpy as np
import torch

from .model import Ayar, TurkceGPT
from .optim import optimizer_kur, wsd
from .tokenizer import TurkceTokenizer

BOYUTLAR = {
    "mini": dict(d_model=256, n_katman=6, n_kafa=4, n_kv_kafa=2),     # ~10M, CPU/Colab hızlı deneme
    "kucuk": dict(d_model=512, n_katman=10, n_kafa=8, n_kv_kafa=2),   # ~40M
    "orta": dict(d_model=768, n_katman=12, n_kafa=12, n_kv_kafa=4),   # ~110M
}


def yukle_bin(yol):
    bilgi = dict(l.split("=") for l in (Path(yol).parent / "bilgi.txt").read_text().split())
    return np.memmap(yol, dtype=np.dtype(bilgi["dtype"]), mode="r")


def parti(veri, B, T, cihaz, rng):
    ix = rng.integers(0, len(veri) - T - 1, B)
    x = torch.from_numpy(np.stack([veri[i:i + T] for i in ix]).astype(np.int64))
    y = torch.from_numpy(np.stack([veri[i + 1:i + 1 + T] for i in ix]).astype(np.int64))
    return x.to(cihaz), y.to(cihaz)


@torch.no_grad()
def degerlendir(model, veri, B, T, cihaz, n=20, bayt_basina_token=None):
    model.eval()
    rng = np.random.default_rng(123)
    k = sum(model(*parti(veri, B, T, cihaz, rng))[1].item() for _ in range(n)) / n
    model.train()
    bpb = k / math.log(2) / bayt_basina_token if bayt_basina_token else None  # bits-per-byte
    return k, bpb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--veri", required=True, help="train.bin/val.bin/tokenizer.json klasörü")
    ap.add_argument("--cikti", default="ckpt")
    ap.add_argument("--boyut", choices=BOYUTLAR, default="mini")
    ap.add_argument("--bağlam", type=int, default=512)
    ap.add_argument("--parti", type=int, default=16)
    ap.add_argument("--birikim", type=int, default=4, help="gradyan biriktirme adımı")
    ap.add_argument("--adim", type=int, default=5000)
    ap.add_argument("--muon_lr", type=float, default=0.02)
    ap.add_argument("--adam_lr", type=float, default=6e-4)
    ap.add_argument("--kirp", type=float, default=1.0)
    ap.add_argument("--degerlendir_arasi", type=int, default=250)
    ap.add_argument("--devam", action="store_true")
    ap.add_argument("--derle", action="store_true", help="torch.compile")
    a = ap.parse_args()

    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(1337)
    veri_dir = Path(a.veri)
    tok = TurkceTokenizer.yukle(veri_dir / "tokenizer.json")
    tr_v, va_v = yukle_bin(veri_dir / "train.bin"), yukle_bin(veri_dir / "val.bin")
    cfg = Ayar(vocab_size=tok.vocab_size, bağlam=a.bağlam, **BOYUTLAR[a.boyut])
    model = TurkceGPT(cfg).to(cihaz)
    print(f"parametre: {model.parametre_sayisi()/1e6:.1f}M  cihaz: {cihaz}")
    muon, adam = optimizer_kur(model, a.muon_lr, a.adam_lr)
    taban = [g["lr"] for o in (muon, adam) for g in o.param_groups]
    cikti = Path(a.cikti); cikti.mkdir(parents=True, exist_ok=True)
    adim0 = 0
    if a.devam and (cikti / "son.pt").exists():
        ck = torch.load(cikti / "son.pt", map_location=cihaz)
        model.load_state_dict(ck["model"]); muon.load_state_dict(ck["muon"]); adam.load_state_dict(ck["adam"])
        adim0 = ck["adim"]
    f = torch.compile(model) if a.derle else model
    # bayt/token oranı: bits-per-byte için (doğrulama ilk 200k tokenın metninden)
    ornek = tok.decode([int(i) for i in va_v[:200_000]])
    bpt = len(ornek.encode()) / min(200_000, len(va_v))
    rng = np.random.default_rng(0)
    amp = torch.autocast(cihaz, dtype=torch.bfloat16) if cihaz == "cuda" else torch.autocast("cpu", enabled=False)
    t0 = time.time()
    for adim in range(adim0, a.adim):
        c = wsd(adim, a.adim)
        i = 0
        for o in (muon, adam):
            for g in o.param_groups:
                g["lr"] = taban[i] * c; i += 1
        for g in muon.param_groups:  # Muon momentum ısınması 0.85 -> 0.95
            g["momentum"] = 0.85 + 0.10 * min(1.0, adim / 300)
        for _ in range(a.birikim):
            x, y = parti(tr_v, a.parti, a.bağlam, cihaz, rng)
            with amp:
                _, kayip = f(x, y)
            (kayip / a.birikim).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), a.kirp)
        muon.step(); adam.step()
        muon.zero_grad(set_to_none=True); adam.zero_grad(set_to_none=True)
        if adim % 20 == 0:
            print(f"adım {adim} kayıp {kayip.item():.3f} lr× {c:.2f} {time.time()-t0:.0f}s", flush=True)
        if (adim + 1) % a.degerlendir_arasi == 0 or adim + 1 == a.adim:
            k, bpb = degerlendir(model, va_v, a.parti, a.bağlam, cihaz, bayt_basina_token=bpt)
            print(f"== doğrulama kayıp {k:.3f} bpb {bpb:.3f}")
            torch.save(dict(model=model.state_dict(), muon=muon.state_dict(), adam=adam.state_dict(),
                            adim=adim + 1, ayar=cfg.sozluk()), cikti / "son.pt")


if __name__ == "__main__":
    main()
