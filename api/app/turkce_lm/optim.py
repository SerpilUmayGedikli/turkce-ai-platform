"""Optimizasyon: Muon (ortogonalize güncelleme) + AdamW karışımı ve WSD öğrenme oranı programı.

Muon (Jordan ve ark., 2024): 2 boyutlu ağırlık matrisinin momentum güncellemesini, Newton–Schulz
iterasyonuyla yaklaşık ortogonal bir matrise dönüştürür. Yani güncellemenin tekil değerlerini
eşitler; bu, yönü daha dengeli ve öğrenme hızını daha öngörülebilir kılar. Son yıllarda büyük
açık modellerin eğitiminde AdamW'nin yerine geçmeye başlamıştır. Gömme ve normalizasyon
ağırlıklarında Muon uygun değildir; bu yüzden onlar AdamW ile eğitilir.

WSD (Warmup–Stable–Decay): ısınma, sabit tepe, sonra doğrusal düşüş. Sürekli eğitime
devam edilebilmesi (checkpoint'ten yeniden başlatma) bakımından cosine'den pratiktir.
"""

from __future__ import annotations

import torch
from torch.optim import Optimizer

# Newton–Schulz katsayıları (Muon ile yayımlanan, 5 adımlık yaklaşım)
_NS_KATSAYI = (3.4445, -4.7750, 2.0315)


@torch.no_grad()
def newton_schulz(G: torch.Tensor, adim: int = 5) -> torch.Tensor:
    """G'ye en yakın ortogonal matrise yakın bir matris döndürür (tekil değerleri ~1'e çeker)."""
    a, b, c = _NS_KATSAYI
    X = G.float()
    dondurulmus = X.size(0) > X.size(1)
    if dondurulmus:
        X = X.T
    X = X / (X.norm() + 1e-7)
    for _ in range(adim):
        A = X @ X.T
        B = b * A + c * A @ A
        X = a * X + B @ X
    return X.T if dondurulmus else X


class Muon(Optimizer):
    def __init__(self, parametreler, lr: float = 0.02, momentum: float = 0.95,
                 agirlik_azalmasi: float = 0.0, adim: int = 5):
        super().__init__(parametreler, dict(lr=lr, momentum=momentum,
                                            agirlik_azalmasi=agirlik_azalmasi, adim=adim))

    @torch.no_grad()
    def step(self, closure=None):
        for grup in self.param_groups:
            for p in grup["params"]:
                if p.grad is None:
                    continue
                durum = self.state[p]
                if "tampon" not in durum:
                    durum["tampon"] = torch.zeros_like(p)
                tampon = durum["tampon"]
                tampon.mul_(grup["momentum"]).add_(p.grad)
                # Nesterov tarzı: güncelleme = g + momentum * tampon
                guncelleme = p.grad.add(tampon, alpha=grup["momentum"])
                o = newton_schulz(guncelleme.reshape(guncelleme.size(0), -1), grup["adim"])
                o = o.reshape(p.shape)
                olcek = max(1.0, p.size(0) / p.size(1)) ** 0.5
                if grup["agirlik_azalmasi"]:
                    p.mul_(1 - grup["lr"] * grup["agirlik_azalmasi"])
                p.add_(o, alpha=-grup["lr"] * olcek)
        return None


def karisik_optimizer(model: torch.nn.Module, muon_lr: float = 0.02, adam_lr: float = 3e-3,
                      agirlik_azalmasi: float = 0.1):
    """Muon: gizli 2B ağırlık matrisleri. AdamW: gömme, normalizasyon ve diğer her şey."""
    gomme_kimlik = {id(model.gomme.weight)}
    muon_p, adam_p = [], []
    for ad, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.ndim == 2 and id(p) not in gomme_kimlik and ad.startswith("bloklar"):
            muon_p.append(p)
        else:
            adam_p.append(p)
    muon = Muon(muon_p, lr=muon_lr, agirlik_azalmasi=agirlik_azalmasi)
    adam = torch.optim.AdamW(adam_p, lr=adam_lr, betas=(0.9, 0.95),
                             weight_decay=agirlik_azalmasi, fused=False)
    return [muon, adam]


def wsd_carpani(adim: int, toplam: int, isinma: int, sogma_orani: float = 0.2,
                taban: float = 0.05) -> float:
    """Öğrenme oranı çarpanı, [taban, 1] aralığında. Isınma -> sabit -> doğrusal düşüş."""
    if toplam <= 0:
        return 1.0
    if adim < isinma:
        return (adim + 1) / max(1, isinma)
    sogma_bas = int(toplam * (1 - sogma_orani))
    if adim < sogma_bas:
        return 1.0
    ilerleme = (adim - sogma_bas) / max(1, toplam - sogma_bas)
    return max(taban, 1.0 - (1.0 - taban) * min(1.0, ilerleme))


def ogrenme_oranini_ayarla(optimizerler, carpan: float, temel: list[float]) -> None:
    for opt in optimizerler:
        for grup, t in zip(opt.param_groups, temel):
            grup["lr"] = t * carpan
