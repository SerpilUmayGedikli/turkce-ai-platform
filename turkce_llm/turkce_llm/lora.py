"""Bağımlılıksız LoRA / QLoRA'sız hafif ince-ayar + SFT (sohbet biçimi, yalnız asistan kaybı).
Ayarlar: r=16, alpha=32, dropout 0.05 (QLoRA/Turkcell-LLM pratiği), lr 2e-4, tüm doğrusal katmanlar."""
from __future__ import annotations
import json
import math
import random

import torch
import torch.nn as nn

from .model import TurkceLM
from .tokenizer import TurkceTokenizer


class LoRALinear(nn.Module):
    def __init__(self, taban: nn.Linear, r=16, alpha=32, dropout=0.05):
        super().__init__()
        self.taban = taban; taban.weight.requires_grad_(False)
        self.A = nn.Parameter(torch.randn(r, taban.in_features) / math.sqrt(taban.in_features))
        self.B = nn.Parameter(torch.zeros(taban.out_features, r))
        self.s = alpha / r; self.d = nn.Dropout(dropout)

    def forward(self, x):
        return self.taban(x) + (self.d(x) @ self.A.t() @ self.B.t()) * self.s


def lora_ekle(model: TurkceLM, r=16, alpha=32, dropout=0.05) -> list[nn.Parameter]:
    for p in model.parameters(): p.requires_grad_(False)
    hedefler = ("q", "k", "v", "o", "g", "u", "d")
    for b in model.bloklar:
        for mod in (b.a, b.m):
            for ad in hedefler:
                if hasattr(mod, ad) and isinstance(getattr(mod, ad), nn.Linear):
                    setattr(mod, ad, LoRALinear(getattr(mod, ad), r, alpha, dropout))
    return [p for n, p in model.named_parameters() if n.endswith(".A") or n.endswith(".B")]


def lora_birlestir(model: TurkceLM):
    for b in model.bloklar:
        for mod in (b.a, b.m):
            for ad, m in list(mod.named_children()):
                if isinstance(m, LoRALinear):
                    m.taban.weight.data += (m.B @ m.A) * m.s
                    setattr(mod, ad, m.taban)


def sohbet_kodla(tok: TurkceTokenizer, mesajlar: list[dict], max_len: int):
    """[{'rol':'kullanici'|'asistan'|'sistem','icerik':...}] -> (ids, etiketler). Kayıp yalnız asistan."""
    o = tok.ozel_id; ids = [tok.bos_id]; et = [-100]
    for m in mesajlar:
        r = o["<|" + m["rol"] + "|>"]
        govde = tok.kodla(m["icerik"]) + [o["<|son|>"]]
        ids += [r] + govde
        et += [-100] + (govde if m["rol"] == "asistan" else [-100] * len(govde))
    return ids[:max_len], et[:max_len]


def sft(model, tok, jsonl: str, cikti: str, epoch=3, lr=2e-4, batch=8, max_len=1024, r=16, birlestir=True):
    cihaz = next(model.parameters()).device
    par = lora_ekle(model, r, 2 * r)
    model.to(cihaz); opt = torch.optim.AdamW(par, lr=lr, betas=(0.9, 0.999), weight_decay=0.0)
    veri = [sohbet_kodla(tok, json.loads(s)["mesajlar"], max_len) for s in open(jsonl, encoding="utf-8") if s.strip()]
    adim_toplam = epoch * math.ceil(len(veri) / batch); a = 0
    model.train()
    for _ in range(epoch):
        random.shuffle(veri)
        for i in range(0, len(veri), batch):
            parti = veri[i:i + batch]; L = max(len(x) for x, _ in parti)
            x = torch.tensor([x + [tok.pad_id] * (L - len(x)) for x, _ in parti], device=cihaz)
            y = torch.tensor([e + [-100] * (L - len(e)) for _, e in parti], device=cihaz)
            g = lr * 0.5 * (1 + math.cos(math.pi * a / adim_toplam)) * min(1, (a + 1) / max(1, int(0.03 * adim_toplam)))
            for gr in opt.param_groups: gr["lr"] = g
            _, kayip = model(x[:, :-1], y[:, 1:])
            kayip.backward(); torch.nn.utils.clip_grad_norm_(par, 1.0); opt.step(); opt.zero_grad(); a += 1
            if a % 10 == 0: print(f"sft {a}/{adim_toplam} kayıp {kayip.item():.4f}")
    if birlestir: lora_birlestir(model)
    torch.save({"model": model.state_dict(), "cfg": model.c.__dict__}, cikti)
