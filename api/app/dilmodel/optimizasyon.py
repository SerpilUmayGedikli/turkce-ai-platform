"""Optimizer: Muon (2B gizli matrisler) + AdamW (embedding, normalizasyon, kalan parametreler).

Muon fikri (modded-nanogpt / Keller Jordan): gradyanın momentum ile birikmiş hâlini,
Newton-Schulz yineleme ile yaklaşık ortogonal bir matrise çevirmek. Bu, ağırlık güncellemesinin
tekil değerlerini ~1'e yaklaştırır. Katsayılar (3.4445, -4.7750, 2.0315) modded-nanogpt
kodundaki beş adımlık quintic yinelemeden alınmıştır; kaynakta doğrulanması önerilir.
"""

from __future__ import annotations

import math

import torch
from torch.optim import AdamW, Optimizer

NS_KATSAYILAR = (3.4445, -4.7750, 2.0315)


@torch.no_grad()
def newton_schulz(g: torch.Tensor, adim: int = 5) -> torch.Tensor:
    """Bir 2B matrisi yaklaşık ortogonal matrise (tekil değerler ~1) yakınlaştırır."""
    a, b, c = NS_KATSAYILAR
    x = g.float()
    devrik = x.size(0) > x.size(1)
    if devrik:
        x = x.T
    x = x / (x.norm() + 1e-7)
    for _ in range(adim):
        a_mat = x @ x.T
        b_mat = b * a_mat + c * (a_mat @ a_mat)
        x = a * x + b_mat @ x
    if devrik:
        x = x.T
    return x


class Muon(Optimizer):
    def __init__(self, params, lr: float = 0.02, momentum: float = 0.95, adim: int = 5) -> None:
        super().__init__(params, dict(lr=lr, momentum=momentum, adim=adim))

    @torch.no_grad()
    def step(self, closure=None):  # type: ignore[override]
        for grup in self.param_groups:
            for p in grup["params"]:
                if p.grad is None:
                    continue
                g = p.grad
                durum = self.state[p]
                if "tampon" not in durum:
                    durum["tampon"] = torch.zeros_like(g)
                tampon = durum["tampon"]
                tampon.mul_(grup["momentum"]).add_(g)
                nesterov = g.add(tampon, alpha=grup["momentum"])
                ortogonal = newton_schulz(nesterov, grup["adim"])
                olcek = max(1.0, p.size(0) / p.size(1)) ** 0.5
                p.add_(ortogonal.view_as(p), alpha=-grup["lr"] * olcek)
        return None


class BirlesikOptimizer:
    """Muon ve AdamW'yi tek arayüzde toplar; öğrenme oranı oranını iki gruba birden uygular."""

    def __init__(self, model: torch.nn.Module, lr_muon: float = 0.02, lr_adam: float = 1e-3) -> None:
        gizli, diger = [], []
        for ad, p in model.named_parameters():
            if not p.requires_grad:
                continue
            if p.ndim == 2 and "emb" not in ad and "lm_head" not in ad:
                gizli.append(p)
            else:
                diger.append(p)
        self.optimizerler: list[Optimizer] = []
        if gizli:
            self.optimizerler.append(Muon(gizli, lr=lr_muon))
        self.optimizerler.append(AdamW(diger, lr=lr_adam, betas=(0.9, 0.95), weight_decay=0.0))
        for opt in self.optimizerler:
            for grup in opt.param_groups:
                grup["taban_lr"] = grup["lr"]

    def oran_uygula(self, oran: float) -> None:
        for opt in self.optimizerler:
            for grup in opt.param_groups:
                grup["lr"] = grup["taban_lr"] * oran

    def zero_grad(self) -> None:
        for opt in self.optimizerler:
            opt.zero_grad(set_to_none=True)

    def step(self) -> None:
        for opt in self.optimizerler:
            opt.step()


def ogrenme_orani(adim: int, toplam: int, isinma_orani: float = 0.05, en_az: float = 0.1) -> float:
    """Doğrusal ısınma, ardından kosinüs ile en az %10'a düşüş."""
    if toplam <= 0:
        return 1.0
    isinma = max(1, int(isinma_orani * toplam))
    if adim < isinma:
        return (adim + 1) / isinma
    ilerleme = min(1.0, (adim - isinma) / max(1, toplam - isinma))
    return en_az + (1 - en_az) * 0.5 * (1 + math.cos(math.pi * ilerleme))
