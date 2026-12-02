"""Modern decoder-only Transformer (Llama/SmolLM/Qwen3 ailesindeki ortak tarif):
RMSNorm (pre-norm), RoPE, GQA, SwiGLU, QK-norm, bağlı (tied) gömme, biassız doğrusal katmanlar."""
from __future__ import annotations
import math
from dataclasses import dataclass, asdict
import torch, torch.nn as nn, torch.nn.functional as F


@dataclass
class Yapilandirma:
    vocab: int = 32_000
    d: int = 768
    katman: int = 12
    bas: int = 12
    kv_bas: int = 4          # GQA: sorgu başına kv paylaşımı (bas % kv_bas == 0)
    ffn: int = 2048          # SwiGLU gizli boyutu (~8/3 d, 64'ün katı)
    ctx: int = 1024
    rope_tabani: float = 10_000.0
    qk_norm: bool = True
    baglı_gomme: bool = True
    dropout: float = 0.0     # ön-eğitimde 0 (nanoGPT/SmolLM pratiği)


# Ölçek tablosu. 'tiny' CPU/duman testi, 'kucuk' ücretsiz Colab T4/Kaggle P100, 'orta' Kaggle 2xT4 + sabır.
BOYUTLAR = {
    "tiny":  dict(d=256,  katman=6,  bas=4,  kv_bas=2, ffn=704,  ctx=512),
    "kucuk": dict(d=768,  katman=12, bas=12, kv_bas=4, ffn=2048, ctx=1024),   # ~110M (32k vocab)
    "orta":  dict(d=1024, katman=24, bas=16, kv_bas=4, ffn=2816, ctx=1024),   # ~350M
}


def yapilandirma_al(ad: str, vocab: int) -> Yapilandirma:
    return Yapilandirma(vocab=vocab, **BOYUTLAR[ad])


class RMSNorm(nn.Module):
    def __init__(self, d, eps=1e-6):
        super().__init__(); self.w = nn.Parameter(torch.ones(d)); self.eps = eps
    def forward(self, x):
        return (x.float() * torch.rsqrt(x.float().pow(2).mean(-1, keepdim=True) + self.eps)).type_as(x) * self.w


def rope_onbellek(ctx, hd, taban, aygit):
    f = 1.0 / (taban ** (torch.arange(0, hd, 2, device=aygit).float() / hd))
    t = torch.arange(ctx, device=aygit).float()
    a = torch.outer(t, f)
    return a.cos(), a.sin()


def rope_uygula(x, cos, sin):
    # x: (B, H, T, hd)
    T = x.shape[2]
    x1, x2 = x[..., ::2], x[..., 1::2]
    c, s = cos[:T][None, None], sin[:T][None, None]
    return torch.stack((x1 * c - x2 * s, x1 * s + x2 * c), -1).flatten(-2).type_as(x)


class Dikkat(nn.Module):
    def __init__(self, c: Yapilandirma):
        super().__init__()
        self.c, self.hd = c, c.d // c.bas
        self.q = nn.Linear(c.d, c.bas * self.hd, bias=False)
        self.k = nn.Linear(c.d, c.kv_bas * self.hd, bias=False)
        self.v = nn.Linear(c.d, c.kv_bas * self.hd, bias=False)
        self.o = nn.Linear(c.bas * self.hd, c.d, bias=False)
        self.qn = RMSNorm(self.hd) if c.qk_norm else nn.Identity()
        self.kn = RMSNorm(self.hd) if c.qk_norm else nn.Identity()

    def forward(self, x, cos, sin):
        B, T, _ = x.shape; c = self.c
        q = self.q(x).view(B, T, c.bas, self.hd).transpose(1, 2)
        k = self.k(x).view(B, T, c.kv_bas, self.hd).transpose(1, 2)
        v = self.v(x).view(B, T, c.kv_bas, self.hd).transpose(1, 2)
        q, k = rope_uygula(self.qn(q), cos, sin), rope_uygula(self.kn(k), cos, sin)
        r = c.bas // c.kv_bas
        k, v = k.repeat_interleave(r, 1), v.repeat_interleave(r, 1)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True, dropout_p=c.dropout if self.training else 0.0)
        return self.o(y.transpose(1, 2).reshape(B, T, -1))


class SwiGLU(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.g = nn.Linear(c.d, c.ffn, bias=False); self.u = nn.Linear(c.d, c.ffn, bias=False)
        self.d = nn.Linear(c.ffn, c.d, bias=False)
    def forward(self, x):
        return self.d(F.silu(self.g(x)) * self.u(x))


class Blok(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.n1, self.a, self.n2, self.m = RMSNorm(c.d), Dikkat(c), RMSNorm(c.d), SwiGLU(c)
    def forward(self, x, cos, sin):
        x = x + self.a(self.n1(x), cos, sin)
        return x + self.m(self.n2(x))


class TurkceLM(nn.Module):
    def __init__(self, c: Yapilandirma):
        super().__init__()
        assert c.bas % c.kv_bas == 0 and c.d % c.bas == 0
        self.c = c
        self.gomme = nn.Embedding(c.vocab, c.d)
        self.bloklar = nn.ModuleList(Blok(c) for _ in range(c.katman))
        self.norm = RMSNorm(c.d)
        self.cikis = nn.Linear(c.d, c.vocab, bias=False)
        if c.baglı_gomme:
            self.cikis.weight = self.gomme.weight
        self.register_buffer("cos", torch.empty(0), persistent=False)
        self.register_buffer("sin", torch.empty(0), persistent=False)
        self.apply(self._ilk)
        # GPT-2/Llama pratiği: artık çıkışları 1/sqrt(2L) ile küçült
        for n, p in self.named_parameters():
            if n.endswith(("a.o.weight", "m.d.weight")):
                nn.init.normal_(p, 0.0, 0.02 / math.sqrt(2 * c.katman))

    @staticmethod
    def _ilk(m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, 0.0, 0.02)

    def parametre_sayisi(self, gomme_dahil=True):
        n = sum(p.numel() for p in self.parameters())
        return n if gomme_dahil else n - self.gomme.weight.numel()

    def _rope(self, aygit):
        if self.cos.device != aygit or self.cos.shape[0] < self.c.ctx:
            self.cos, self.sin = rope_onbellek(self.c.ctx, self.c.d // self.c.bas, self.c.rope_tabani, aygit)

    def forward(self, ids, hedef=None, maske=None):
        self._rope(ids.device)
        x = self.gomme(ids)
        for b in self.bloklar:
            x = b(x, self.cos, self.sin)
        mantik = self.cikis(self.norm(x))
        if hedef is None:
            return mantik, None
        kayip = F.cross_entropy(mantik.float().view(-1, mantik.size(-1)), hedef.view(-1), reduction="none")
        if maske is not None:
            m = maske.view(-1).float()
            return mantik, (kayip * m).sum() / m.sum().clamp(min=1)
        return mantik, kayip.mean()

    @torch.no_grad()
    def uret(self, ids, azami=128, sicaklik=0.8, top_k=50, top_p=0.95, tekrar_cezasi=1.1, dur_id=None):
        self.eval()
        for _ in range(azami):
            mantik, _ = self(ids[:, -self.c.ctx:])
            l = mantik[:, -1].float()
            if tekrar_cezasi != 1.0:
                for i in set(ids[0, -256:].tolist()):
                    l[0, i] = l[0, i] / tekrar_cezasi if l[0, i] > 0 else l[0, i] * tekrar_cezasi
            if sicaklik <= 0:
                sonraki = l.argmax(-1, keepdim=True)
            else:
                l = l / sicaklik
                if top_k:
                    v, _ = l.topk(min(top_k, l.size(-1))); l[l < v[:, -1:]] = -float("inf")
                p = F.softmax(l, -1)
                if top_p < 1.0:
                    sp, si = p.sort(-1, descending=True); cs = sp.cumsum(-1)
                    sp[cs - sp > top_p] = 0; p = torch.zeros_like(p).scatter(-1, si, sp)
                    p = p / p.sum(-1, keepdim=True)
                sonraki = torch.multinomial(p, 1)
            ids = torch.cat([ids, sonraki], 1)
            if dur_id is not None and sonraki.item() == dur_id:
                break
        return ids
