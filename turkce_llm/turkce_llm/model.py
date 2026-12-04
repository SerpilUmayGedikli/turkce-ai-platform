"""Llama-3 tarzı decoder-only Transformer (saf PyTorch): RMSNorm, RoPE, GQA, SwiGLU, bağlı gömme,
Flash/SDPA dikkat, KV önbellekli üretim. Bağımlılık: yalnız torch."""
from __future__ import annotations
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

from .yapilandirma import ModelCfg


class RMSNorm(nn.Module):
    def __init__(self, d, eps):
        super().__init__()
        self.w = nn.Parameter(torch.ones(d)); self.eps = eps

    def forward(self, x):
        xf = x.float()
        return (xf * torch.rsqrt(xf.pow(2).mean(-1, keepdim=True) + self.eps)).type_as(x) * self.w


def rope_tablosu(hd: int, n: int, theta: float, device=None):
    f = 1.0 / (theta ** (torch.arange(0, hd, 2, device=device).float() / hd))
    ang = torch.outer(torch.arange(n, device=device).float(), f)
    return ang.cos(), ang.sin()


def rope_uygula(x, cos, sin):                 # x: B,H,T,hd
    x1, x2 = x[..., ::2].float(), x[..., 1::2].float()
    o = torch.stack([x1 * cos - x2 * sin, x1 * sin + x2 * cos], -1).flatten(-2)
    return o.type_as(x)


class Dikkat(nn.Module):
    def __init__(self, c: ModelCfg):
        super().__init__()
        self.h, self.kv, self.hd = c.bas, c.kv_bas, c.d_model // c.bas
        self.q = nn.Linear(c.d_model, self.h * self.hd, bias=False)
        self.k = nn.Linear(c.d_model, self.kv * self.hd, bias=False)
        self.v = nn.Linear(c.d_model, self.kv * self.hd, bias=False)
        self.o = nn.Linear(self.h * self.hd, c.d_model, bias=False)
        self.drop = c.dropout

    def forward(self, x, cos, sin, onbellek=None):
        B, T, _ = x.shape
        q = self.q(x).view(B, T, self.h, self.hd).transpose(1, 2)
        k = self.k(x).view(B, T, self.kv, self.hd).transpose(1, 2)
        v = self.v(x).view(B, T, self.kv, self.hd).transpose(1, 2)
        q, k = rope_uygula(q, cos, sin), rope_uygula(k, cos, sin)
        if onbellek is not None:
            if "k" in onbellek:
                k = torch.cat([onbellek["k"], k], 2); v = torch.cat([onbellek["v"], v], 2)
            onbellek["k"], onbellek["v"] = k, v
        r = self.h // self.kv
        if r > 1:
            k = k.repeat_interleave(r, 1); v = v.repeat_interleave(r, 1)
        T_, S = q.shape[2], k.shape[2]
        dp = self.drop if self.training else 0.0
        if S == T_:
            y = F.scaled_dot_product_attention(q, k, v, is_causal=True, dropout_p=dp)
        elif T_ == 1:
            y = F.scaled_dot_product_attention(q, k, v, dropout_p=dp)
        else:
            y = F.scaled_dot_product_attention(q, k, v, attn_mask=self._maske(T_, S, x.device), dropout_p=dp)
        return self.o(y.transpose(1, 2).reshape(B, T, -1))

    @staticmethod
    def _maske(T, S, dev):
        return torch.ones(T, S, dtype=torch.bool, device=dev).tril(S - T)


class MLP(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.g = nn.Linear(c.d_model, c.d_ff, bias=False)
        self.u = nn.Linear(c.d_model, c.d_ff, bias=False)
        self.d = nn.Linear(c.d_ff, c.d_model, bias=False)

    def forward(self, x):
        return self.d(F.silu(self.g(x)) * self.u(x))


class Blok(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.n1, self.a = RMSNorm(c.d_model, c.norm_eps), Dikkat(c)
        self.n2, self.m = RMSNorm(c.d_model, c.norm_eps), MLP(c)

    def forward(self, x, cos, sin, onbellek=None):
        x = x + self.a(self.n1(x), cos, sin, onbellek)
        return x + self.m(self.n2(x))


class TurkceLM(nn.Module):
    def __init__(self, c: ModelCfg):
        super().__init__()
        self.c = c
        self.emb = nn.Embedding(c.sozluk, c.d_model)
        self.bloklar = nn.ModuleList(Blok(c) for _ in range(c.katman))
        self.norm = RMSNorm(c.d_model, c.norm_eps)
        self.cikis = nn.Linear(c.d_model, c.sozluk, bias=False)
        if c.bagla:
            self.cikis.weight = self.emb.weight
        self.apply(self._init)
        # GPT-2/Llama: artık katkı projeksiyonlarını 1/sqrt(2L) ile küçült
        for n, p in self.named_parameters():
            if n.endswith("o.weight") or n.endswith("d.weight"):
                nn.init.normal_(p, 0.0, 0.02 / math.sqrt(2 * c.katman))
        cos, sin = rope_tablosu(c.d_model // c.bas, c.maks_uzunluk, c.rope_theta)
        self.register_buffer("cos", cos, persistent=False); self.register_buffer("sin", sin, persistent=False)

    @staticmethod
    def _init(m):
        if isinstance(m, nn.Linear):
            nn.init.normal_(m.weight, 0.0, 0.02)
        elif isinstance(m, nn.Embedding):
            nn.init.normal_(m.weight, 0.0, 0.02)

    def forward(self, ids, hedef=None, z_loss: float = 0.0, onbellek=None, konum0: int = 0):
        T = ids.shape[1]
        x = self.emb(ids)
        cos, sin = self.cos[konum0:konum0 + T], self.sin[konum0:konum0 + T]
        for i, b in enumerate(self.bloklar):
            x = b(x, cos, sin, None if onbellek is None else onbellek[i])
        logits = self.cikis(self.norm(x))
        if hedef is None:
            return logits, None
        lf = logits.float()
        kayip = F.cross_entropy(lf.view(-1, lf.size(-1)), hedef.view(-1), ignore_index=-100)
        if z_loss:
            lse = torch.logsumexp(lf, -1)
            mask = (hedef != -100).float()
            kayip = kayip + z_loss * ((lse ** 2) * mask).sum() / mask.sum().clamp(min=1)
        return logits, kayip

    def optimizer(self, lr, wd, betas, eps, cihaz_cuda: bool):
        """Ağırlık azaltma yalnız 2B+ matrislere (gömme dahil değil: Llama pratiği ≈ nanoGPT)."""
        dec = [p for n, p in self.named_parameters() if p.requires_grad and p.dim() >= 2]
        nod = [p for n, p in self.named_parameters() if p.requires_grad and p.dim() < 2]
        gruplar = [{"params": dec, "weight_decay": wd}, {"params": nod, "weight_decay": 0.0}]
        return torch.optim.AdamW(gruplar, lr=lr, betas=betas, eps=eps, fused=cihaz_cuda)

    @torch.no_grad()
    def uret(self, ids, yeni: int = 128, sicaklik: float = 0.8, top_k: int = 50, top_p: float = 0.95,
             tekrar_cezasi: float = 1.1, eos_id: int | None = None):
        self.eval()
        onb = [{} for _ in self.bloklar]
        x, konum, cikti = ids, 0, ids
        for _ in range(yeni):
            logits, _ = self(x, onbellek=onb, konum0=konum)
            konum += x.shape[1]
            l = logits[:, -1].float()
            if tekrar_cezasi != 1.0:
                for b in range(l.shape[0]):
                    g = cikti[b].unique()
                    s = l[b, g]; l[b, g] = torch.where(s > 0, s / tekrar_cezasi, s * tekrar_cezasi)
            l = l / max(sicaklik, 1e-5)
            if top_k:
                v, _ = l.topk(min(top_k, l.size(-1))); l[l < v[:, -1:]] = -float("inf")
            p = F.softmax(l, -1)
            if top_p < 1.0:
                sp, si = p.sort(-1, descending=True)
                kes = sp.cumsum(-1) - sp > top_p
                sp[kes] = 0; p = torch.zeros_like(p).scatter(-1, si, sp / sp.sum(-1, keepdim=True))
            nxt = torch.multinomial(p, 1)
            cikti = torch.cat([cikti, nxt], 1); x = nxt
            if eos_id is not None and (nxt == eos_id).all():
                break
        return cikti
