"""Optimizer'lar: Muon (2 boyutlu gizli ağırlıklar) + AdamW (gömme, normalizasyon) hibriti.

Muon (Jordan ve ark., 2024; modded-nanogpt deposu): gradyanın momentum güncellemesini
Newton-Schulz iterasyonuyla yaklaşık ortogonal matrise çevirir. Böylece tek bir yönde
aşırı büyüyen güncellemeler sınırlanır. Yalnızca 2 boyutlu gizli ağırlıklar için kullanılır.
Gömme tablosu ve çıkış başı AdamW ile güncellenir (bağlı ağırlık olduğu için ayrılamaz).

Katsayılar (kaynak notları):
  - Newton-Schulz beşinci dereceden polinom: (a, b, c) = (3.4445, -4.7750, 2.0315).
    İlk iki değer arama sonuçlarında (leloykun'un notu) teyit edildi; c değeri Keller Jordan'ın
    uygulamasından bilinen değerdir, kod incelemesiyle yeniden teyit edilmeli.
  - lr = 0.02, momentum = 0.95, nesterov = True: modded-nanogpt varsayılanı. Doğrulanamadı,
    yalnızca bu projenin başlangıç değeridir; küçük modelde taramayla ayarlanmalıdır.
  - Güncelleme ölçeği: max(1, satır/sütun)^0.5 (şekle bağlı normalizasyon).
AdamW: betas = (0.9, 0.95), weight decay = 0.1 (Llama tarzı; küçük modelde de sık kullanılır).
Öğrenme oranı takvimi: doğrusal ısınma, ardından kosinüsle en düşük değere (min_oran * lr).
"""

from __future__ import annotations

import math

import torch
from torch.optim import AdamW

NS_KATSAYI = (3.4445, -4.7750, 2.0315)


@torch.no_grad()
def newton_schulz(g: torch.Tensor, adim: int = 5, eps: float = 1e-7) -> torch.Tensor:
    a, b, c = NS_KATSAYI
    x = g.float()
    devrik = x.shape[0] > x.shape[1]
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


class Muon(torch.optim.Optimizer):
    def __init__(self, params, lr: float = 0.02, momentum: float = 0.95,
                 nesterov: bool = True, adim: int = 5, wd: float = 0.0):
        super().__init__(params, dict(lr=lr, momentum=momentum, nesterov=nesterov, adim=adim, wd=wd))

    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()
        for grup in self.param_groups:
            for p in grup["params"]:
                if p.grad is None:
                    continue
                g = p.grad
                durum = self.state[p]
                if "buf" not in durum:
                    durum["buf"] = torch.zeros_like(g)
                buf = durum["buf"]
                buf.mul_(grup["momentum"]).add_(g)
                g_guncel = g.add(buf, alpha=grup["momentum"]) if grup["nesterov"] else buf
                upd = newton_schulz(g_guncel, grup["adim"])
                upd = upd * max(1.0, p.shape[0] / p.shape[1]) ** 0.5
                if grup["wd"]:
                    p.mul_(1 - grup["lr"] * grup["wd"])
                p.add_(upd, alpha=-grup["lr"])
        return loss


def hibrit_optimizer(model: torch.nn.Module, lr_muon: float = 0.02, lr_adam: float = 1e-3,
                     wd: float = 0.1) -> tuple[Muon, AdamW]:
    matris, diger = [], []
    for ad, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.ndim == 2 and "gomme" not in ad and "cikis" not in ad:
            matris.append(p)
        else:
            diger.append(p)
    muon = Muon(matris, lr=lr_muon)
    adam = AdamW(diger, lr=lr_adam, betas=(0.9, 0.95), weight_decay=wd)
    return muon, adam


def lr_carpani(adim: int, toplam: int, isinma: float = 0.05, min_oran: float = 0.1) -> float:
    """0..1 arası çarpan: doğrusal ısınma, sonra kosinüs düşüşü (min_oran'a kadar)."""
    isinma_adim = max(1, int(toplam * isinma))
    if adim < isinma_adim:
        return (adim + 1) / isinma_adim
    ilerleme = min(1.0, (adim - isinma_adim) / max(1, toplam - isinma_adim))
    return min_oran + (1 - min_oran) * 0.5 * (1 + math.cos(math.pi * ilerleme))
