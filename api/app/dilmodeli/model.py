"""Decoder-only Transformer: modern (2024-2026 açık kaynak eğitim hatlarında yaygın) bileşenler.

  * RMSNorm (LayerNorm yerine, ön-normalizasyon)
  * RoPE: döndürmeli konum kodlaması
  * QK-norm: sorgu ve anahtarlara RMSNorm (dikkat logitlerinin patlamasını önler)
  * ReLU² MLP: relu(x)^2 (modded-nanogpt hattında kullanılır)
  * Logit softcap: 15 * tanh(logit / 15)
  * Bağlı (tied) gömme ve çıkış katmanı; artık çıkış projeksiyonları sıfırla başlatılır
  * Nedensel dikkat: torch scaled_dot_product_attention (is_causal)

Kaynak: Karpathy nanoGPT/nanochat; KellerJordan/modded-nanogpt (QK-norm, ReLU², softcap,
RoPE, sıfır başlatma). Katsayılar README.md'de.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class Ayar:
    sozluk: int = 2000        # tokenizer boyutu (kodlayıcı ile aynı olmalı)
    katman: int = 4           # derinlik
    bas: int = 4              # dikkat başı
    gomme: int = 128          # model genişliği (bas'a tam bölünmeli, baş boyutu çift olmalı)
    baglam: int = 128         # bağlam uzunluğu
    softcap: float = 15.0     # logit yumuşak sınırı; 0 ise kapalı

    def __post_init__(self) -> None:
        if self.gomme % self.bas:
            raise ValueError("gomme, bas'a tam bölünmeli")
        if (self.gomme // self.bas) % 2:
            raise ValueError("baş boyutu çift olmalı (RoPE)")

    def to_dict(self) -> dict:
        return asdict(self)


class RMSNorm(nn.Module):
    def __init__(self, boyut: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.agirlik = nn.Parameter(torch.ones(boyut))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        olcek = x.pow(2).mean(-1, keepdim=True).add(self.eps).rsqrt()
        return x * olcek * self.agirlik


def rope_onbellek(boyut: int, uzunluk: int, taban: float = 10000.0) -> tuple[torch.Tensor, torch.Tensor]:
    yarim = boyut // 2
    frekans = 1.0 / (taban ** (torch.arange(0, yarim).float() / yarim))
    t = torch.arange(uzunluk).float()
    acı = torch.outer(t, frekans)
    return acı.cos(), acı.sin()


def rope_uygula(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    # x: (B, H, T, D). Çift/tek kanalları döndür.
    x1, x2 = x[..., ::2], x[..., 1::2]
    t = x.shape[2]
    c, s = cos[:t][None, None], sin[:t][None, None]
    return torch.stack([x1 * c - x2 * s, x1 * s + x2 * c], dim=-1).flatten(-2)


class Dikkat(nn.Module):
    def __init__(self, ayar: Ayar) -> None:
        super().__init__()
        self.bas = ayar.bas
        self.bas_boyut = ayar.gomme // ayar.bas
        self.qkv = nn.Linear(ayar.gomme, 3 * ayar.gomme, bias=False)
        self.cikis = nn.Linear(ayar.gomme, ayar.gomme, bias=False)
        nn.init.zeros_(self.cikis.weight)  # artık dalı sıfırla başla
        self.q_norm = RMSNorm(self.bas_boyut)
        self.k_norm = RMSNorm(self.bas_boyut)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        b, t, c = x.shape
        q, k, v = self.qkv(x).view(b, t, 3, self.bas, self.bas_boyut).permute(2, 0, 3, 1, 4)
        q, k = rope_uygula(self.q_norm(q), cos, sin), rope_uygula(self.k_norm(k), cos, sin)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.cikis(y.transpose(1, 2).reshape(b, t, c))


class Mlp(nn.Module):
    def __init__(self, gomme: int) -> None:
        super().__init__()
        self.giris = nn.Linear(gomme, 4 * gomme, bias=False)
        self.cikis = nn.Linear(4 * gomme, gomme, bias=False)
        nn.init.zeros_(self.cikis.weight)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.cikis(F.relu(self.giris(x)).square())


class Blok(nn.Module):
    def __init__(self, ayar: Ayar) -> None:
        super().__init__()
        self.n1 = RMSNorm(ayar.gomme)
        self.dikkat = Dikkat(ayar)
        self.n2 = RMSNorm(ayar.gomme)
        self.mlp = Mlp(ayar.gomme)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        x = x + self.dikkat(self.n1(x), cos, sin)
        return x + self.mlp(self.n2(x))


class TurkceDilModeli(nn.Module):
    def __init__(self, ayar: Ayar) -> None:
        super().__init__()
        self.ayar = ayar
        self.gomme = nn.Embedding(ayar.sozluk, ayar.gomme)
        self.bloklar = nn.ModuleList(Blok(ayar) for _ in range(ayar.katman))
        self.son_norm = RMSNorm(ayar.gomme)
        self.cikis = nn.Linear(ayar.gomme, ayar.sozluk, bias=False)
        self.cikis.weight = self.gomme.weight  # bağlı ağırlıklar
        cos, sin = rope_onbellek(ayar.gomme // ayar.bas, ayar.baglam)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)

    def forward(self, idx: torch.Tensor, hedef: torch.Tensor | None = None):
        if idx.size(1) > self.ayar.baglam:
            raise ValueError(f"dizi uzunluğu {idx.size(1)} > bağlam {self.ayar.baglam}")
        x = self.gomme(idx)
        for blok in self.bloklar:
            x = blok(x, self.cos, self.sin)
        logit = self.cikis(self.son_norm(x))
        if self.ayar.softcap > 0:
            logit = self.ayar.softcap * torch.tanh(logit / self.ayar.softcap)
        kayip = None
        if hedef is not None:
            kayip = F.cross_entropy(logit.view(-1, logit.size(-1)), hedef.view(-1), ignore_index=-1)
        return logit, kayip

    def parametre_sayisi(self) -> int:
        return sum(p.numel() for p in self.parameters())
