"""Ön eğitim (pretraining) döngüsü, değerlendirme ve kayıt.

Ölçek kuralı: Chinchilla (Hoffmann ve ark., 2022) yaklaşık olarak optimal eğitim için
token sayısını parametre sayısının ~20 katı olarak verir. `butce_token` bu oranı kullanır.
Bu proje CPU'da da çalışacak kadar küçük ayarlarla gelir; gerçek bir model için büyük ve
ücretsiz bir Türkçe derlem gerekir (bkz. YONTEMLER.md).
"""

from __future__ import annotations

import math
import random
import time
from pathlib import Path
from typing import Iterable

import torch

from .model import Ayarlar, TurkceDilModeli
from .optim import hibrit_optimizer, lr_carpani
from .tokenizer import MorfBPE

CHINCHILLA_ORANI = 20


def butce_token(parametre: int, oran: int = CHINCHILLA_ORANI) -> int:
    return parametre * oran


def veri_hazirla(metinler: Iterable[str], tok: MorfBPE) -> torch.Tensor:
    """Belgeleri <|eos|> ile ayırıp tek bir token dizisine dönüştürür."""
    eos = tok.ozel["<|eos|>"]
    ids: list[int] = []
    for metin in metinler:
        ids.extend(tok.kodla(metin))
        ids.append(eos)
    return torch.tensor(ids, dtype=torch.long)


def ornek_al(veri: torch.Tensor, baglam: int, batch: int, rng: random.Random):
    son = len(veri) - baglam - 1
    if son <= 0:
        raise ValueError("Veri, bağlam uzunluğundan kısa")
    baslar = [rng.randrange(0, son) for _ in range(batch)]
    x = torch.stack([veri[b : b + baglam] for b in baslar])
    y = torch.stack([veri[b + 1 : b + baglam + 1] for b in baslar])
    return x, y


@torch.no_grad()
def perplexity(model: TurkceDilModeli, veri: torch.Tensor, baglam: int | None = None) -> float:
    """Kaydırmalı pencerelerle token başına perplexity (düşük = iyi)."""
    model.eval()
    baglam = baglam or model.ayar.baglam
    toplam, adet = 0.0, 0
    for b in range(0, len(veri) - baglam - 1, baglam):
        x = veri[b : b + baglam][None]
        y = veri[b + 1 : b + baglam + 1][None]
        _, kayip = model(x, y)
        toplam += float(kayip) * baglam
        adet += baglam
    model.train()
    return math.exp(toplam / max(adet, 1))


def egit(
    model: TurkceDilModeli,
    veri: torch.Tensor,
    adim: int = 500,
    batch: int = 16,
    lr_muon: float = 0.02,
    lr_adam: float = 1e-3,
    kirpma: float = 1.0,
    tohum: int = 0,
    gunluk_her: int = 50,
    log=print,
) -> list[float]:
    """Ön eğitim. Kayıp geçmişini döndürür."""
    torch.manual_seed(tohum)
    rng = random.Random(tohum)
    muon, adam = hibrit_optimizer(model, lr_muon=lr_muon, lr_adam=lr_adam)
    temel_muon = [g["lr"] for g in muon.param_groups]
    temel_adam = [g["lr"] for g in adam.param_groups]
    gecmis: list[float] = []
    baslangic = time.time()
    model.train()
    for a in range(adim):
        carpan = lr_carpani(a, adim)
        for g, t in zip(muon.param_groups, temel_muon):
            g["lr"] = t * carpan
        for g, t in zip(adam.param_groups, temel_adam):
            g["lr"] = t * carpan
        x, y = ornek_al(veri, model.ayar.baglam, batch, rng)
        _, kayip = model(x, y)
        muon.zero_grad(set_to_none=True)
        adam.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), kirpma)
        muon.step()
        adam.step()
        gecmis.append(float(kayip.detach()))
        if gunluk_her and (a + 1) % gunluk_her == 0:
            log(f"adım {a + 1}/{adim}  kayıp {gecmis[-1]:.3f}  ({time.time() - baslangic:.0f} sn)")
    return gecmis


def kaydet(model: TurkceDilModeli, yol: str | Path) -> None:
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"ayar": model.ayar.to_dict(), "durum": model.state_dict()}, yol)


def yukle(yol: str | Path, cihaz: str = "cpu") -> TurkceDilModeli:
    veri = torch.load(yol, map_location=cihaz, weights_only=False)
    model = TurkceDilModeli(Ayarlar(**veri["ayar"]))
    model.load_state_dict(veri["durum"])
    return model.to(cihaz)
