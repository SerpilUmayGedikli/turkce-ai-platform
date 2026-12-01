"""Optimizer'lar: Muon (iç 2B ağırlıklar) + AdamW (embedding, normlar).

Muon: gradyanı Nesterov momentumuyla biriktirir, sonra Newton-Schulz iterasyonuyla
yaklaşık ortogonal hale getirir. Katsayılar (3.4445, -4.7750, 2.0315), 5 adım ve
momentum 0.95 modded-nanogpt'nin koduyla aynı değerlerdir (ARASTIRMA.md).
"""

from __future__ import annotations

import torch
from torch.optim import Optimizer

NS_KATSAYI = (3.4445, -4.7750, 2.0315)


def newton_schulz(g: torch.Tensor, adim: int = 5, eps: float = 1e-7) -> torch.Tensor:
    """G'nin yaklaşık ortogonal polar faktörünü hesaplar (tekil değerler ~1'e çekilir)."""
    a, b, c = NS_KATSAYI
    x = g.float()
    devrik = x.size(0) > x.size(1)
    if devrik:
        x = x.T
    x = x / (x.norm() + eps)
    for _ in range(adim):
        A = x @ x.T
        B = b * A + c * A @ A
        x = a * x + B @ x
    if devrik:
        x = x.T
    return x.to(g.dtype)


class Muon(Optimizer):
    def __init__(self, params, lr: float = 0.02, momentum: float = 0.95, adim: int = 5, weight_decay: float = 0.0):
        super().__init__(params, dict(lr=lr, momentum=momentum, adim=adim, weight_decay=weight_decay))

    @torch.no_grad()
    def step(self, closure=None):
        for grup in self.param_groups:
            for p in grup["params"]:
                if p.grad is None:
                    continue
                durum = self.state[p]
                if "buf" not in durum:
                    durum["buf"] = torch.zeros_like(p)
                buf = durum["buf"]
                buf.mul_(grup["momentum"]).add_(p.grad)
                g = p.grad.add(buf, alpha=grup["momentum"])  # Nesterov
                guncelleme = newton_schulz(g, grup["adim"])
                olcek = max(1.0, p.size(0) / p.size(1)) ** 0.5
                if grup["weight_decay"]:
                    p.mul_(1 - grup["lr"] * grup["weight_decay"])
                p.add_(guncelleme, alpha=-grup["lr"] * olcek)
        return None


def optimizer_kur(model, adam_lr: float, muon_lr: float, wd: float):
    """Modeli iki gruba böler: 2B iç ağırlıklar -> Muon; embedding ve 1B parametreler -> AdamW."""
    muon_params, adam_params = [], []
    for ad, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.dim() == 2 and "emb" not in ad:
            muon_params.append(p)
        else:
            adam_params.append(p)
    muon = Muon(muon_params, lr=muon_lr, weight_decay=wd) if muon_params else None
    adam = torch.optim.AdamW(adam_params, lr=adam_lr, betas=(0.9, 0.95), weight_decay=wd)
    return [o for o in (adam, muon) if o is not None]


def lr_carpani(adim: int, toplam: int, isinma: float = 0.05, en_dusuk: float = 0.1) -> float:
    """Doğrusal ısınma, ardından kosinüs ile taban oranına (en_dusuk) inme."""
    import math

    isinma_adim = max(1, int(toplam * isinma))
    if adim < isinma_adim:
        return (adim + 1) / isinma_adim
    ilerleme = min(1.0, (adim - isinma_adim) / max(1, toplam - isinma_adim))
    return en_dusuk + (1 - en_dusuk) * 0.5 * (1 + math.cos(math.pi * ilerleme))
