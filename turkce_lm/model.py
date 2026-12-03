"""Modern küçük GPT: RMSNorm, RoPE, GQA, QK-norm, SwiGLU, bağlı gömme, bias yok."""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class Ayar:
    vocab_size: int = 16000
    bağlam: int = 512
    d_model: int = 384
    n_katman: int = 8
    n_kafa: int = 6
    n_kv_kafa: int = 2          # GQA: n_kafa % n_kv_kafa == 0
    ffn_carpan: float = 8 / 3   # SwiGLU gizli boyut ≈ 8/3·d
    rope_teta: float = 10000.0
    dropout: float = 0.0

    def sozluk(self):
        return asdict(self)


class RMSNorm(nn.Module):
    def __init__(self, d, eps=1e-6):
        super().__init__()
        self.w = nn.Parameter(torch.ones(d))
        self.eps = eps

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.w


def rope_tablosu(uzun, hd, teta, device=None):
    f = 1.0 / (teta ** (torch.arange(0, hd, 2, device=device).float() / hd))
    t = torch.arange(uzun, device=device).float()
    a = torch.outer(t, f)
    return a.cos(), a.sin()


def rope_uygula(x, cos, sin):
    # x: (B, H, T, hd)
    x1, x2 = x[..., ::2], x[..., 1::2]
    cos, sin = cos[: x.size(2)], sin[: x.size(2)]
    return torch.stack((x1 * cos - x2 * sin, x1 * sin + x2 * cos), -1).flatten(-2).type_as(x)


class Dikkat(nn.Module):
    def __init__(self, a: Ayar):
        super().__init__()
        assert a.n_kafa % a.n_kv_kafa == 0 and a.d_model % a.n_kafa == 0
        self.nk, self.nkv, self.hd = a.n_kafa, a.n_kv_kafa, a.d_model // a.n_kafa
        self.q = nn.Linear(a.d_model, self.nk * self.hd, bias=False)
        self.kv = nn.Linear(a.d_model, 2 * self.nkv * self.hd, bias=False)
        self.o = nn.Linear(self.nk * self.hd, a.d_model, bias=False)
        self.qn, self.kn = RMSNorm(self.hd), RMSNorm(self.hd)  # QK-norm
        self.dropout = a.dropout

    def forward(self, x, cos, sin):
        B, T, _ = x.shape
        q = self.q(x).view(B, T, self.nk, self.hd).transpose(1, 2)
        k, v = self.kv(x).view(B, T, 2, self.nkv, self.hd).unbind(2)
        k, v = k.transpose(1, 2), v.transpose(1, 2)
        q, k = rope_uygula(self.qn(q), cos, sin), rope_uygula(self.kn(k), cos, sin)
        rep = self.nk // self.nkv
        k, v = k.repeat_interleave(rep, 1), v.repeat_interleave(rep, 1)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True,
                                           dropout_p=self.dropout if self.training else 0.0)
        return self.o(y.transpose(1, 2).reshape(B, T, -1))


class SwiGLU(nn.Module):
    def __init__(self, a: Ayar):
        super().__init__()
        h = int(a.d_model * a.ffn_carpan)
        h = (h + 63) // 64 * 64
        self.gu = nn.Linear(a.d_model, 2 * h, bias=False)
        self.d = nn.Linear(h, a.d_model, bias=False)

    def forward(self, x):
        g, u = self.gu(x).chunk(2, -1)
        return self.d(F.silu(g) * u)


class Blok(nn.Module):
    def __init__(self, a):
        super().__init__()
        self.n1, self.n2 = RMSNorm(a.d_model), RMSNorm(a.d_model)
        self.att, self.ffn = Dikkat(a), SwiGLU(a)

    def forward(self, x, cos, sin):
        x = x + self.att(self.n1(x), cos, sin)
        return x + self.ffn(self.n2(x))


class TurkceGPT(nn.Module):
    def __init__(self, a: Ayar):
        super().__init__()
        self.a = a
        self.emb = nn.Embedding(a.vocab_size, a.d_model)
        self.bloklar = nn.ModuleList(Blok(a) for _ in range(a.n_katman))
        self.norm = RMSNorm(a.d_model)
        self.cikis = nn.Linear(a.d_model, a.vocab_size, bias=False)
        self.cikis.weight = self.emb.weight  # bağlı gömme
        cos, sin = rope_tablosu(a.bağlam, a.d_model // a.n_kafa, a.rope_teta)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        self.apply(self._ilk)
        for n, p in self.named_parameters():  # çıkış izdüşümlerini derinliğe göre küçült (GPT-2)
            if n.endswith("o.weight") or n.endswith("d.weight"):
                nn.init.normal_(p, 0.0, 0.02 / math.sqrt(2 * a.n_katman))

    @staticmethod
    def _ilk(m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, 0.0, 0.02)

    def parametre_sayisi(self):
        return sum(p.numel() for p in self.parameters())

    def forward(self, ids, hedef=None):
        x = self.emb(ids)
        for b in self.bloklar:
            x = b(x, self.cos, self.sin)
        logit = self.cikis(self.norm(x))
        kayip = None
        if hedef is not None:
            kayip = F.cross_entropy(logit.float().view(-1, logit.size(-1)), hedef.reshape(-1), ignore_index=-100)
        return logit, kayip

    @torch.no_grad()
    def uret(self, ids, maks_yeni=100, sicaklik=0.8, top_k=50, top_p=0.95, tekrar_cezasi=1.1, eos=None):
        self.eval()
        for _ in range(maks_yeni):
            x = ids[:, -self.a.bağlam:]
            logit = self(x)[0][:, -1].float()
            if tekrar_cezasi != 1.0:
                for i in range(ids.size(0)):
                    g = ids[i, -128:].unique()
                    l = logit[i, g]
                    logit[i, g] = torch.where(l > 0, l / tekrar_cezasi, l * tekrar_cezasi)
            if sicaklik <= 0:
                sonraki = logit.argmax(-1, keepdim=True)
            else:
                logit = logit / sicaklik
                if top_k:
                    v, _ = logit.topk(min(top_k, logit.size(-1)))
                    logit[logit < v[:, -1:]] = -float("inf")
                p = F.softmax(logit, -1)
                if top_p < 1.0:
                    sp, si = p.sort(-1, descending=True)
                    kes = sp.cumsum(-1) - sp > top_p
                    sp[kes] = 0
                    p = torch.zeros_like(p).scatter_(-1, si, sp)
                    p = p / p.sum(-1, keepdim=True)
                sonraki = torch.multinomial(p, 1)
            ids = torch.cat([ids, sonraki], 1)
            if eos is not None and (sonraki == eos).all():
                break
        return ids
