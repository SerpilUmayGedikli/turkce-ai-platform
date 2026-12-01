"""Metin üretimi: sıcaklık, top-p (çekirdek örnekleme) ve tekrar cezası.

KV önbelleği yoktur; küçük modellerde ve test için yeterli, sadelik için bilerek seçildi.
"""

from __future__ import annotations

import torch

from .model import DilModeli


@torch.no_grad()
def uret(
    model: DilModeli,
    istem: list[int],
    max_yeni: int = 64,
    sicaklik: float = 0.8,
    top_p: float = 0.9,
    tekrar_cezasi: float = 1.1,
    eos_id: int | None = None,
) -> list[int]:
    """Yalnızca yeni üretilen kimlikleri döndürür. sicaklik <= 0 ise açgözlü (argmax) seçim yapılır."""
    model.eval()
    cihaz = next(model.parameters()).device
    baglam_siniri = model.cfg.baglam
    ids = list(istem)
    yeni: list[int] = []
    for _ in range(max_yeni):
        x = torch.tensor([ids[-baglam_siniri:]], device=cihaz)
        logits, _ = model(x)
        logit = logits[0, -1].float().clone()

        if tekrar_cezasi != 1.0 and ids:
            idx = torch.unique(torch.tensor(ids[-256:], device=cihaz))
            deger = logit[idx]
            logit[idx] = torch.where(deger > 0, deger / tekrar_cezasi, deger * tekrar_cezasi)

        if sicaklik <= 0:
            nxt = int(torch.argmax(logit))
        else:
            olasilik = torch.softmax(logit / sicaklik, dim=-1)
            if top_p < 1.0:
                sirali, sira = torch.sort(olasilik, descending=True)
                kumulatif = torch.cumsum(sirali, dim=-1)
                # İlk öğe her zaman kalır; kümülatif top_p'yi aşan kuyruk atılır.
                at = kumulatif - sirali > top_p
                sirali = sirali.masked_fill(at, 0.0)
                olasilik = torch.zeros_like(olasilik).scatter(0, sira, sirali)
                olasilik = olasilik / olasilik.sum()
            nxt = int(torch.multinomial(olasilik, 1))

        ids.append(nxt)
        yeni.append(nxt)
        if eos_id is not None and nxt == eos_id:
            break
    return yeni
