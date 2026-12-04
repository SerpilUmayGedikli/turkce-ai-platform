"""Ön-eğitim döngüsü: bf16 autocast, gradyan birikimi, cosine/WSD çizelgesi, kontrol noktası + devam."""
from __future__ import annotations
import json
import math
import os
import time
from dataclasses import asdict

import torch

from .model import TurkceLM
from .veri import BinVeri
from .yapilandirma import EgitimCfg, ModelCfg


def lr_at(adim: int, e: EgitimCfg) -> float:
    mn = e.lr * e.min_lr_orani
    if adim < e.warmup_adim:
        return e.lr * (adim + 1) / e.warmup_adim
    if e.cizelge == "wsd":                       # warmup - sabit - son %10'da doğrusal/kosinüs düşüş
        dus = int(e.toplam_adim * (1 - e.wsd_decay_orani))
        if adim < dus:
            return e.lr
        t = (adim - dus) / max(e.toplam_adim - dus, 1)
        return mn + (e.lr - mn) * (1 - t)
    if adim >= e.toplam_adim:
        return mn
    t = (adim - e.warmup_adim) / max(e.toplam_adim - e.warmup_adim, 1)
    return mn + 0.5 * (1 + math.cos(math.pi * t)) * (e.lr - mn)


@torch.no_grad()
def val_kaybi(model, veri, e, cihaz, n=20):
    model.eval(); L = []
    for _ in range(n):
        x, y = veri.parti(e.mikro_batch, cihaz)
        with torch.autocast(cihaz.type, dtype=getattr(torch, e.dtype), enabled=cihaz.type == "cuda"):
            L.append(model(x, y)[1].item())
    model.train()
    return sum(L) / len(L)


def egit(model_cfg: ModelCfg, e: EgitimCfg, veri_klasor: str, cikti: str, devam: bool = True):
    torch.manual_seed(e.tohum)
    cihaz = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    os.makedirs(cikti, exist_ok=True)
    model = TurkceLM(model_cfg).to(cihaz)
    opt = model.optimizer(e.lr, e.weight_decay, (e.beta1, e.beta2), e.eps, cihaz.type == "cuda")
    adim0 = 0
    ck = os.path.join(cikti, "son.pt")
    if devam and os.path.exists(ck):
        d = torch.load(ck, map_location=cihaz)
        model.load_state_dict(d["model"]); opt.load_state_dict(d["opt"]); adim0 = d["adim"]
        print(f"devam: adım {adim0}")
    egit_m = torch.compile(model) if cihaz.type == "cuda" and hasattr(torch, "compile") else model
    tr, va = BinVeri(os.path.join(veri_klasor, "train.bin"), e.seq), BinVeri(os.path.join(veri_klasor, "val.bin"), e.seq)
    birikim = max(1, e.batch_token // (e.mikro_batch * e.seq))
    print(f"parametre {model_cfg.parametre_sayisi()/1e6:.1f}M | birikim {birikim} | token/adım {birikim*e.mikro_batch*e.seq:,}")
    with open(os.path.join(cikti, "yapilandirma.json"), "w") as f:
        json.dump({"model": asdict(model_cfg), "egitim": asdict(e)}, f, indent=1)
    model.train(); t0 = time.time()
    for adim in range(adim0, e.toplam_adim):
        lr = lr_at(adim, e)
        for g in opt.param_groups: g["lr"] = lr
        toplam = 0.0
        for _ in range(birikim):
            x, y = tr.parti(e.mikro_batch, cihaz)
            with torch.autocast(cihaz.type, dtype=getattr(torch, e.dtype), enabled=cihaz.type == "cuda"):
                _, kayip = egit_m(x, y, e.z_loss)
            (kayip / birikim).backward(); toplam += kayip.item() / birikim
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), e.grad_clip)
        opt.step(); opt.zero_grad(set_to_none=True)
        if adim % 20 == 0:
            dt = time.time() - t0; t0 = time.time()
            print(f"adım {adim} kayıp {toplam:.4f} lr {lr:.2e} |g| {gn:.2f} {dt:.1f}s")
        if adim and adim % e.degerlendirme_aralik == 0:
            v = val_kaybi(model, va, e, cihaz); print(f"  val {v:.4f} ppl {math.exp(v):.1f}")
        if adim and adim % e.kayit_aralik == 0:
            torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "adim": adim + 1,
                        "cfg": asdict(model_cfg)}, ck)
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "adim": e.toplam_adim, "cfg": asdict(model_cfg)}, ck)
    return model
