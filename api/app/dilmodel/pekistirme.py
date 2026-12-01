"""Pekiştirmeli öğrenme: GRPO (DeepSeek-R1, arXiv:2501.12948) ile Türkçe akıl yürütme.

GRPO fikri: her istem için G yanıt üret, ödülleri aynı gruptaki ortalama ve std ile normalleştir
(kritik ağ yok, ayrı değer modeli yok). Kayıp kırpılmış oran hedefi + referans modele KL cezasıdır.
R1-Zero'da kullanılan değerler: öğrenme oranı 3e-6, KL katsayısı 0.001 (makalede raporlanır).
Küçük modeller için bu değerler çok düşük kalabilir; varsayılan β burada 0.04'tür.

Türkçe ödül bileşenleri:
  - biçim: <düşünce>...</düşünce> ardından <cevap>...</cevap> var mı?
  - dil:   metnin Türkçe kanıtı oranı (dil_puani); İngilizce ağırlıklı yanıtlar cezalanır
  - doğruluk: kullanıcı tarafından verilen isteğe bağlı fonksiyon (ör. aritmetik kontrolü)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import torch
import torch.nn.functional as F

from .model import DilModeli
from .turkce import dil_puani
from .uretim import uret

BICIM_DESENI = re.compile(r"<düşünce>(.+?)</düşünce>\s*<cevap>(.+?)</cevap>", re.DOTALL)


@dataclass
class OdulAgirliklari:
    biçim: float = 0.4
    dil: float = 0.6
    dogruluk: float = 0.0  # doğruluk_fn verilirse ödül toplamı yeniden ölçeklenir


def turkce_odul(
    metin: str,
    dogruluk_fn: Callable[[str], float] | None = None,
    agirlik: OdulAgirliklari | None = None,
) -> float:
    """0..1 arası ödül. Doğruluk fonksiyonu varsa ağırlıkları 1'e tamamlar."""
    a = agirlik or OdulAgirliklari()
    biçim = 1.0 if BICIM_DESENI.search(metin) else 0.0
    dil = dil_puani(metin)
    if dogruluk_fn is None:
        toplam = a.biçim + a.dil
        return (a.biçim * biçim + a.dil * dil) / toplam
    d = max(0.0, min(1.0, float(dogruluk_fn(metin))))
    toplam = a.biçim + a.dil + a.dogruluk
    return (a.biçim * biçim + a.dil * dil + a.dogruluk * d) / toplam


def grup_avantaji(odul: torch.Tensor, eps: float = 1e-4) -> torch.Tensor:
    """odul: (P, G). Her istem grubu içinde (ödül - ortalama) / std. Ayrı değer ağı gerekmez."""
    ortalama = odul.mean(dim=1, keepdim=True)
    std = odul.std(dim=1, unbiased=False, keepdim=True)
    return (odul - ortalama) / (std + eps)


def dizi_log_olasiliklari(model: DilModeli, dizi: torch.Tensor) -> torch.Tensor:
    """dizi: (B, T). Döndürür: (B, T-1), her hedef token için log p."""
    logits, _ = model(dizi[:, :-1])
    logp = F.log_softmax(logits.float(), dim=-1)
    return logp.gather(-1, dizi[:, 1:].unsqueeze(-1)).squeeze(-1)


def grpo_kaybi(
    lp_yeni: torch.Tensor,
    lp_eski: torch.Tensor,
    lp_ref: torch.Tensor,
    avantaj: torch.Tensor,
    maske: torch.Tensor,
    kirpma: float = 0.2,
    beta: float = 0.04,
) -> tuple[torch.Tensor, dict[str, float]]:
    """GRPO kaybı. Tüm girdiler (B, T-1); avantaj (B,); maske: yalnızca yanıt tokenları 1."""
    oran = torch.exp(lp_yeni - lp_eski)
    a = avantaj.unsqueeze(1)
    hedef = torch.min(oran * a, torch.clamp(oran, 1 - kirpma, 1 + kirpma) * a)
    # k3 KL tahmincisi (DeepSeekMath): her token için pozitif ve yanlılığı düşük.
    fark = lp_ref - lp_yeni
    kl = torch.exp(fark) - fark - 1
    token_kaybi = -(hedef - beta * kl)
    dizi_basi = (token_kaybi * maske).sum(1) / maske.sum(1).clamp(min=1.0)
    kayip = dizi_basi.mean()
    m = maske.sum().clamp(min=1.0)
    kirpilan = (((oran < 1 - kirpma) | (oran > 1 + kirpma)).float() * maske).sum() / m
    return kayip, {
        "kl": float((kl * maske).sum() / m),
        "kirpilan_oran": float(kirpilan),
    }


@torch.no_grad()
def _yanit_uret(model: DilModeli, istem: list[int], grup: int, max_yeni: int,
                sicaklik: float, eos_id: int | None) -> list[list[int]]:
    return [uret(model, istem, max_yeni=max_yeni, sicaklik=sicaklik, top_p=1.0,
                 tekrar_cezasi=1.0, eos_id=eos_id) for _ in range(grup)]


def grpo_adimi(
    model: DilModeli,
    referans: DilModeli,
    optimizer: torch.optim.Optimizer,
    istemler: list[list[int]],
    tok_coz: Callable[[list[int]], str],
    dogruluk_fn: Callable[[str], float] | None = None,
    grup: int = 4,
    max_yeni: int = 64,
    sicaklik: float = 1.0,
    eos_id: int | None = None,
    pad_id: int = 0,
    beta: float = 0.04,
) -> dict[str, float]:
    """Tek GRPO güncellemesi. Her istem için `grup` yanıt üretir, ödüllendirir, kaybı geri yayar."""
    model.eval()
    cihaz = next(model.parameters()).device
    diziler: list[list[int]] = []
    prompt_uzunluklari: list[int] = []
    odul_listesi: list[float] = []
    for istem in istemler:
        for yanit in _yanit_uret(model, istem, grup, max_yeni, sicaklik, eos_id):
            dizi = list(istem) + yanit
            diziler.append(dizi)
            prompt_uzunluklari.append(len(istem))
            odul_listesi.append(turkce_odul(tok_coz(yanit), dogruluk_fn))

    if not diziler:
        return {"odul": 0.0}
    tmax = max(len(d) for d in diziler)
    x = torch.full((len(diziler), tmax), pad_id, dtype=torch.long, device=cihaz)
    maske = torch.zeros((len(diziler), tmax - 1), dtype=torch.float32, device=cihaz)
    for i, d in enumerate(diziler):
        x[i, : len(d)] = torch.tensor(d, device=cihaz)
        # Hedef j, dizi[j+1]'dir. Yanıt tokenları dizi[len(istem):] olduğundan j >= len(istem)-1.
        maske[i, prompt_uzunluklari[i] - 1 : len(d) - 1] = 1.0

    odul = torch.tensor(odul_listesi, dtype=torch.float32, device=cihaz).view(len(istemler), grup)
    avantaj = grup_avantaji(odul).view(-1)

    with torch.no_grad():
        lp_eski = dizi_log_olasiliklari(model, x)
        lp_ref = dizi_log_olasiliklari(referans, x)
    model.train()
    lp_yeni = dizi_log_olasiliklari(model, x)
    kayip, istatistik = grpo_kaybi(lp_yeni, lp_eski, lp_ref, avantaj, maske, beta=beta)
    optimizer.zero_grad()
    kayip.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()
    model.eval()
    istatistik["kayip"] = float(kayip.detach())
    istatistik["odul"] = float(odul.mean())
    return istatistik
