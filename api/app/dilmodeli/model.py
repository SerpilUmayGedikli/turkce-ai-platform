"""Decoder-only Transformer: RMSNorm, RoPE, GQA, QK-norm, SwiGLU, softcap, KV önbellek.

Mimari kararlar ve kaynakları ARASTIRMA.md dosyasında. Kısaca:
  - Pre-norm RMSNorm (minimind, toprak ve modded-nanogpt'nin ortak seçimi)
  - RoPE, theta=1e6 (minimind yapılandırması)
  - GQA: n_kv_heads < n_heads (minimind 8/4, toprak 12/4)
  - QK-norm: sorgu/anahtar RMSNorm'u (modded-nanogpt)
  - SwiGLU, gizli boyut ~8/3·d, 64'ün katına yuvarlanır
  - Logit softcap: cap·tanh(logit/cap), cap=15 (modded-nanogpt'nin son ayarı)
  - Girdi ve çıktı embedding'i bağlı (weight tying)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class ModelAyar:
    vocab_size: int = 8000
    d_model: int = 384
    n_layers: int = 6
    n_heads: int = 6
    n_kv_heads: int = 2
    ctx_len: int = 256
    rope_theta: float = 1e6
    qk_norm: bool = True
    softcap: float = 15.0      # 0 kapatır
    dropout: float = 0.0

    def __post_init__(self) -> None:
        if self.d_model % self.n_heads:
            raise ValueError("d_model n_heads'e bölünebilmeli")
        if self.n_heads % self.n_kv_heads:
            raise ValueError("n_heads n_kv_heads'in katı olmalı (GQA)")

    @property
    def gizli_boyut(self) -> int:
        h = int(8 * self.d_model / 3)
        return ((h + 63) // 64) * 64


ONCEDEN_AYARLAR: dict[str, ModelAyar] = {
    # Test ve hızlı deneme için.
    "mini": ModelAyar(d_model=64, n_layers=2, n_heads=4, n_kv_heads=2, ctx_len=128),
    # Tek CPU'da birkaç dakikalık deneme.
    "kucuk": ModelAyar(d_model=384, n_layers=6, n_heads=6, n_kv_heads=2, ctx_len=256),
    # Tek GPU'da ciddi eğitim başlangıcı (~100M parametre civarı, vocab'a bağlı).
    "orta": ModelAyar(d_model=768, n_layers=12, n_heads=12, n_kv_heads=4, ctx_len=1024),
}


class RMSNorm(nn.Module):
    def __init__(self, boyut: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(boyut))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        olcek = torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps)
        return x * olcek * self.weight


def rope_onbellek(hd: int, uzunluk: int, theta: float) -> tuple[torch.Tensor, torch.Tensor]:
    frekans = 1.0 / (theta ** (torch.arange(0, hd, 2).float() / hd))
    t = torch.arange(uzunluk).float()
    aci = torch.outer(t, frekans)
    return aci.cos(), aci.sin()


def rope_uygula(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """x: (B, H, T, hd). cos/sin: (T, hd/2). Çift boyutları döndürür."""
    x1, x2 = x[..., 0::2], x[..., 1::2]
    o1 = x1 * cos - x2 * sin
    o2 = x1 * sin + x2 * cos
    return torch.stack((o1, o2), dim=-1).flatten(-2)


class KVOnbellek:
    """Üretim sırasında anahtar/değer önbelleği. Katman başına (k, v) tutar."""

    def __init__(self, n_katman: int) -> None:
        self.k: list[torch.Tensor | None] = [None] * n_katman
        self.v: list[torch.Tensor | None] = [None] * n_katman

    @property
    def uzunluk(self) -> int:
        return 0 if self.k[0] is None else self.k[0].shape[2]

    def ekle(self, katman: int, k: torch.Tensor, v: torch.Tensor):
        if self.k[katman] is None:
            self.k[katman], self.v[katman] = k, v
        else:
            self.k[katman] = torch.cat([self.k[katman], k], dim=2)
            self.v[katman] = torch.cat([self.v[katman], v], dim=2)
        return self.k[katman], self.v[katman]


class Dikkat(nn.Module):
    def __init__(self, ayar: ModelAyar, katman: int) -> None:
        super().__init__()
        self.ayar = ayar
        self.katman = katman
        self.nh, self.nkv = ayar.n_heads, ayar.n_kv_heads
        self.hd = ayar.d_model // ayar.n_heads
        self.wq = nn.Linear(ayar.d_model, self.nh * self.hd, bias=False)
        self.wk = nn.Linear(ayar.d_model, self.nkv * self.hd, bias=False)
        self.wv = nn.Linear(ayar.d_model, self.nkv * self.hd, bias=False)
        self.wo = nn.Linear(self.nh * self.hd, ayar.d_model, bias=False)
        self.qk_norm = ayar.qk_norm
        if self.qk_norm:
            self.q_norm = RMSNorm(self.hd)
            self.k_norm = RMSNorm(self.hd)

    def forward(self, x, cos, sin, onbellek: KVOnbellek | None):
        b, t, _ = x.shape
        q = self.wq(x).view(b, t, self.nh, self.hd).transpose(1, 2)
        k = self.wk(x).view(b, t, self.nkv, self.hd).transpose(1, 2)
        v = self.wv(x).view(b, t, self.nkv, self.hd).transpose(1, 2)
        if self.qk_norm:
            q, k = self.q_norm(q), self.k_norm(k)
        q, k = rope_uygula(q, cos, sin), rope_uygula(k, cos, sin)

        if onbellek is not None:
            k, v = onbellek.ekle(self.katman, k, v)
        kv_uz = k.shape[2]

        tekrar = self.nh // self.nkv
        k = k.repeat_interleave(tekrar, dim=1)
        v = v.repeat_interleave(tekrar, dim=1)

        if t == kv_uz:
            y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        elif t == 1:
            y = F.scaled_dot_product_attention(q, k, v)  # tek token, önbellek hepsine bakabilir
        else:  # önbellekli çoklu token: her sorgu kendinden öncekileri ve kendisini görür
            maske = torch.ones(t, kv_uz, dtype=torch.bool, device=x.device).tril(kv_uz - t)
            y = F.scaled_dot_product_attention(q, k, v, attn_mask=maske)
        y = y.transpose(1, 2).reshape(b, t, self.nh * self.hd)
        return self.wo(y)


class SwiGLU(nn.Module):
    def __init__(self, ayar: ModelAyar) -> None:
        super().__init__()
        h = ayar.gizli_boyut
        self.w_kapi = nn.Linear(ayar.d_model, h, bias=False)
        self.w_yukari = nn.Linear(ayar.d_model, h, bias=False)
        self.w_asagi = nn.Linear(h, ayar.d_model, bias=False)

    def forward(self, x):
        return self.w_asagi(F.silu(self.w_kapi(x)) * self.w_yukari(x))


class Blok(nn.Module):
    def __init__(self, ayar: ModelAyar, katman: int) -> None:
        super().__init__()
        self.norm1 = RMSNorm(ayar.d_model)
        self.dikkat = Dikkat(ayar, katman)
        self.norm2 = RMSNorm(ayar.d_model)
        self.mlp = SwiGLU(ayar)
        self.dropout = nn.Dropout(ayar.dropout)

    def forward(self, x, cos, sin, onbellek):
        x = x + self.dropout(self.dikkat(self.norm1(x), cos, sin, onbellek))
        return x + self.dropout(self.mlp(self.norm2(x)))


class DilModeli(nn.Module):
    def __init__(self, ayar: ModelAyar) -> None:
        super().__init__()
        self.ayar = ayar
        self.emb = nn.Embedding(ayar.vocab_size, ayar.d_model)
        self.bloklar = nn.ModuleList(Blok(ayar, i) for i in range(ayar.n_layers))
        self.norm_son = RMSNorm(ayar.d_model)
        self.lm_head = nn.Linear(ayar.d_model, ayar.vocab_size, bias=False)
        self.lm_head.weight = self.emb.weight  # bağlı embedding
        hd = ayar.d_model // ayar.n_heads
        cos, sin = rope_onbellek(hd, ayar.ctx_len, ayar.rope_theta)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        self._agirlik_ilk_deger()

    def _agirlik_ilk_deger(self) -> None:
        std = 0.02
        for ad, p in self.named_parameters():
            if p.dim() == 2 and "emb" not in ad:
                nn.init.normal_(p, std=std)
        # Artık (residual) çıkış projeksiyonlarını derinlikle ölçekle (GPT-2 tarzı).
        for blok in self.bloklar:
            nn.init.normal_(blok.dikkat.wo.weight, std=std / math.sqrt(2 * self.ayar.n_layers))
            nn.init.normal_(blok.mlp.w_asagi.weight, std=std / math.sqrt(2 * self.ayar.n_layers))
        nn.init.normal_(self.emb.weight, std=std)

    def parametre_sayisi(self, sadece_egitilebilir: bool = True) -> int:
        seti = {id(p): p for p in self.parameters()}
        return sum(p.numel() for p in seti.values() if not sadece_egitilebilir or p.requires_grad)

    def forward(
        self,
        idx: torch.Tensor,
        hedef: torch.Tensor | None = None,
        onbellek: KVOnbellek | None = None,
    ):
        b, t = idx.shape
        poz0 = onbellek.uzunluk if onbellek is not None else 0
        if poz0 + t > self.ayar.ctx_len:
            raise ValueError(f"bağlam uzunluğu aşıldı: {poz0 + t} > {self.ayar.ctx_len}")
        cos = self.cos[poz0:poz0 + t]
        sin = self.sin[poz0:poz0 + t]
        x = self.emb(idx)
        for blok in self.bloklar:
            x = blok(x, cos, sin, onbellek)
        x = self.norm_son(x)
        logit = self.lm_head(x)
        if self.ayar.softcap > 0:
            cap = self.ayar.softcap
            logit = cap * torch.tanh(logit / cap)
        kayip = None
        if hedef is not None:
            kayip = F.cross_entropy(logit.reshape(-1, logit.size(-1)).float(), hedef.reshape(-1))
        return logit, kayip

    def ayar_sozlugu(self) -> dict:
        return asdict(self.ayar)
