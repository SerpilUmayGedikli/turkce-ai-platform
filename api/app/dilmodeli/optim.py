"""Muon optimizer (Newton-Schulz ile ortogonalleştirilmiş momentum) + AdamW karması.

Muon yalnızca 2 boyutlu gizli ağırlıklar için kullanılır (dikkat ve MLP matrisleri).
Gömme, çıkış ve RMSNorm ağırlıkları AdamW ile güncellenir: bu, Muon hattında standart
uygulamadır (Keller Jordan, modded-nanogpt; Kimi ekibi "Muon is Scalable", arXiv:2502.16982).

Newton-Schulz katsayıları (a, b, c) = (3.4445, -4.7750, 2.0315), 5 adım: modded-nanogpt
kaynak kodunda kullanılan değerler. Ölçek: max(1, satır/sütun)^0.5.
"""

from __future__ import annotations

import torch
from torch.optim import Optimizer

NS_KATSAYI = (3.4445, -4.7750, 2.0315)


@torch.no_grad()
def newton_schulz(g: torch.Tensor, adim: int = 5, eps: float = 1e-7) -> torch.Tensor:
    """G'nin ortogonal kutup yaklaşımı (tekil değerleri ~1 yapar)."""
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
    return x.T if devrik else x


class Muon(Optimizer):
    def __init__(self, params, lr: float = 0.02, momentum: float = 0.95, adim: int = 5) -> None:
        super().__init__(params, dict(lr=lr, momentum=momentum, adim=adim))

    @torch.no_grad()
    def step(self, closure=None):
        for grup in self.param_groups:
            for p in grup["params"]:
                if p.grad is None:
                    continue
                durum = self.state[p]
                if "momentum" not in durum:
                    durum["momentum"] = torch.zeros_like(p)
                buf = durum["momentum"]
                buf.lerp_(p.grad, 1 - grup["momentum"])
                g = p.grad.lerp(buf, grup["momentum"])  # Nesterov
                o = newton_schulz(g.reshape(g.size(0), -1), grup["adim"])
                olcek = max(1.0, p.size(-2) / p.size(-1)) ** 0.5
                p.add_(o.reshape(p.shape).to(p.dtype), alpha=-grup["lr"] * olcek)
        return None


def optimizer_kur(model, lr_adam: float = 3e-3, lr_muon: float = 0.02, wd: float = 0.0):
    """Model için (AdamW, Muon) çifti. Muon: blokların 2B ağırlıkları; geri kalanı AdamW."""
    muon_params, adam_params = [], []
    for ad, p in model.named_parameters():
        if not p.requires_grad:
            continue
        (muon_params if p.ndim == 2 and ad.startswith("bloklar.") else adam_params).append(p)
    adam = torch.optim.AdamW(adam_params, lr=lr_adam, betas=(0.9, 0.95), weight_decay=wd)
    muon = Muon(muon_params, lr=lr_muon)
    return adam, muon
