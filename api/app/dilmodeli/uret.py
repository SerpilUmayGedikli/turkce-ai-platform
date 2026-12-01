"""Metin üretimi: sıcaklık, top-k, top-p (nucleus) ve KV önbellekli artımlı kod çözme."""

from __future__ import annotations

import torch

from .egit import EgitSonuc
from .model import KVOnbellek


def _ornekle(logit: torch.Tensor, sicaklik: float, top_k: int, top_p: float, jen: torch.Generator) -> int:
    if sicaklik <= 0:  # açgözlü (greedy)
        return int(torch.argmax(logit).item())
    logit = logit / sicaklik
    if top_k > 0:
        esik = torch.topk(logit, min(top_k, logit.numel())).values[-1]
        logit = logit.masked_fill(logit < esik, float("-inf"))
    if top_p < 1.0:
        sirali, indeks = torch.sort(logit, descending=True)
        olasilik = torch.softmax(sirali, dim=-1)
        kumulatif = olasilik.cumsum(dim=-1)
        sil = kumulatif - olasilik > top_p  # ilk token her zaman kalır
        sirali = sirali.masked_fill(sil, float("-inf"))
        logit = torch.full_like(logit, float("-inf")).scatter(0, indeks, sirali)
    olasilik = torch.softmax(logit, dim=-1)
    return int(torch.multinomial(olasilik, 1, generator=jen).item())


@torch.no_grad()
def uret(
    sonuc: EgitSonuc,
    istem: str,
    azami_yeni: int = 100,
    sicaklik: float = 0.8,
    top_k: int = 40,
    top_p: float = 0.95,
    tohum: int = 0,
) -> str:
    model, tok = sonuc.model.eval(), sonuc.tok
    jen = torch.Generator().manual_seed(tohum)
    ids = [tok.bos_id] + tok.kodla(istem)
    ids = ids[-model.ayar.ctx_len + 1:]  # bağlam sınırına sığdır

    onbellek = KVOnbellek(model.ayar.n_layers)
    logit, _ = model(torch.tensor([ids]), onbellek=onbellek)  # prefill
    yeni: list[int] = []
    for _ in range(azami_yeni):
        if onbellek.uzunluk >= model.ayar.ctx_len:
            break  # bağlam dolduğunda dur (kayan pencere bu sürümde yok)
        sonraki = _ornekle(logit[0, -1], sicaklik, top_k, top_p, jen)
        if sonraki == tok.eos_id:
            break
        yeni.append(sonraki)
        logit, _ = model(torch.tensor([[sonraki]]), onbellek=onbellek)
    return tok.coz(yeni)
