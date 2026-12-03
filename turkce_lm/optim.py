"""Muon (2B gizli matrisler için) + AdamW (gömme/norm). Kaynak fikir: KellerJordan/modded-nanogpt."""
from __future__ import annotations

import torch

# Newton–Schulz quintic katsayıları (Muon makale/blogundaki standart değerler)
NS_A, NS_B, NS_C = 3.4445, -4.7750, 2.0315


def ortogonallestir(G: torch.Tensor, adim: int = 5, eps: float = 1e-7) -> torch.Tensor:
    X = G.bfloat16() if G.is_cuda else G.float()
    X = X / (X.norm() + eps)
    devir = X.size(0) > X.size(1)
    if devir:
        X = X.T
    for _ in range(adim):
        A = X @ X.T
        B = NS_B * A + NS_C * A @ A
        X = NS_A * X + B @ X
    if devir:
        X = X.T
    return X.to(G.dtype)


class Muon(torch.optim.Optimizer):
    def __init__(self, params, lr=0.02, momentum=0.95, nesterov=True, ns_adim=5, wd=0.0):
        super().__init__(params, dict(lr=lr, momentum=momentum, nesterov=nesterov, ns_adim=ns_adim, wd=wd))

    @torch.no_grad()
    def step(self):
        for g in self.param_groups:
            for p in g["params"]:
                if p.grad is None:
                    continue
                st = self.state[p]
                if "buf" not in st:
                    st["buf"] = torch.zeros_like(p.grad)
                buf = st["buf"]
                buf.lerp_(p.grad, 1 - g["momentum"])
                u = p.grad.lerp(buf, g["momentum"]) if g["nesterov"] else buf
                u = ortogonallestir(u, g["ns_adim"])
                u = u * max(1.0, p.size(0) / p.size(1)) ** 0.5
                if g["wd"]:
                    p.mul_(1 - g["lr"] * g["wd"])
                p.add_(u, alpha=-g["lr"])


def optimizer_kur(model, muon_lr=0.02, adam_lr=6e-4, wd=0.1):
    """2B ağırlıklar (gömme hariç) -> Muon; gömme + norm -> AdamW."""
    muon_p, adam_dec, adam_nodec = [], [], []
    for n, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.ndim == 2 and "emb" not in n and "cikis" not in n:
            muon_p.append(p)
        elif p.ndim >= 2:
            adam_dec.append(p)
        else:
            adam_nodec.append(p)
    muon = Muon(muon_p, lr=muon_lr)
    adam = torch.optim.AdamW(
        [dict(params=adam_dec, weight_decay=wd), dict(params=adam_nodec, weight_decay=0.0)],
        lr=adam_lr, betas=(0.9, 0.95), eps=1e-8)
    return muon, adam


def wsd(adim, toplam, warmup=200, bozunma_oran=0.2):
    """Warmup–Stable–Decay çarpanı (0..1)."""
    if adim < warmup:
        return (adim + 1) / warmup
    bas = int(toplam * (1 - bozunma_oran))
    if adim < bas:
        return 1.0
    return max(0.0, (toplam - adim) / max(1, toplam - bas)) * 0.9 + 0.1 * (adim < toplam)
