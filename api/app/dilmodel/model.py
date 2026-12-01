"""Decoder-only dönüştürücü: Kumru-2B / Llama ailesinin temel bileşenleri.

  - RMSNorm (ön-normalizasyon)                 - RoPE (döndürmeli konum kodlama)
  - GQA (gruplu sorgu dikkati; az KV başı)      - SwiGLU (kapılı ileri besleme)
  - Bağlı embedding (giriş = çıkış matrisi)     - Nedensel dikkat (scaled_dot_product_attention)

Kaynak mimari: Kumru-2B yapılandırması (18 katman, gizli boyut 3072, 16 dikkat / 4 KV başı,
ara boyut 10752, sözlük 50176) Hugging Face config dosyasından okunmuştur. Buradaki
boyutlar CPU'da eğitilebilecek kadar küçüktür.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class Yapilandirma:
    sozluk_boyutu: int
    d_model: int = 384
    katman_sayisi: int = 8
    bas_sayisi: int = 6
    kv_bas_sayisi: int = 2
    baglam: int = 512
    rope_taban: float = 10000.0

    def __post_init__(self) -> None:
        if self.d_model % self.bas_sayisi:
            raise ValueError("d_model, bas_sayisi'na tam bölünmeli")
        if self.bas_sayisi % self.kv_bas_sayisi:
            raise ValueError("bas_sayisi, kv_bas_sayisi'na tam bölünmeli")
        if (self.d_model // self.bas_sayisi) % 2:
            raise ValueError("Baş boyutu RoPE için çift olmalı")

    @property
    def ileri_boyut(self) -> int:
        """SwiGLU ara boyutu: 8/3 * d, 32'nin katına yuvarlanır (Llama geleneği)."""
        ham = int(8 * self.d_model / 3)
        return ((ham + 31) // 32) * 32

    def to_dict(self) -> dict:
        return asdict(self)


BOYUTLAR: dict[str, dict] = {
    # Test ve hızlı deneme için.
    "test": dict(d_model=64, katman_sayisi=2, bas_sayisi=4, kv_bas_sayisi=2, baglam=64),
    # Yaklaşık 3-4 milyon parametre (sözlük 8k ile); dizüstü CPU'da birkaç dakikada bir tur.
    "mini": dict(d_model=256, katman_sayisi=6, bas_sayisi=4, kv_bas_sayisi=2, baglam=256),
    # Yaklaşık 19 milyon parametre (sözlük 16k ile). Chinchilla bütçesi ~380M token ister.
    "kucuk": dict(d_model=384, katman_sayisi=8, bas_sayisi=6, kv_bas_sayisi=2, baglam=512),
}


class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.agirlik = nn.Parameter(torch.ones(d))
        self.eps = eps

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.agirlik


def rope_tablosu(hd: int, baglam: int, taban: float) -> tuple[torch.Tensor, torch.Tensor]:
    inv = 1.0 / (taban ** (torch.arange(0, hd, 2, dtype=torch.float32) / hd))
    t = torch.arange(baglam, dtype=torch.float32)
    frekans = torch.outer(t, inv)
    return frekans.cos(), frekans.sin()


def _rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """x: (B, T, H, hd). Baş boyutu iki yarıya bölünüp döndürülür."""
    x1, x2 = x.chunk(2, dim=-1)
    c = cos[None, :, None, :]
    s = sin[None, :, None, :]
    return torch.cat([x1 * c - x2 * s, x1 * s + x2 * c], dim=-1)


class Dikkat(nn.Module):
    def __init__(self, c: Yapilandirma) -> None:
        super().__init__()
        self.h = c.bas_sayisi
        self.hkv = c.kv_bas_sayisi
        self.hd = c.d_model // c.bas_sayisi
        self.q = nn.Linear(c.d_model, self.h * self.hd, bias=False)
        self.k = nn.Linear(c.d_model, self.hkv * self.hd, bias=False)
        self.v = nn.Linear(c.d_model, self.hkv * self.hd, bias=False)
        self.o = nn.Linear(self.h * self.hd, c.d_model, bias=False)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        b, t, _ = x.shape
        q = self.q(x).view(b, t, self.h, self.hd)
        k = self.k(x).view(b, t, self.hkv, self.hd)
        v = self.v(x).view(b, t, self.hkv, self.hd)
        q = _rope(q, cos, sin)
        k = _rope(k, cos, sin)
        tekrar = self.h // self.hkv
        if tekrar > 1:
            k = k.repeat_interleave(tekrar, dim=2)
            v = v.repeat_interleave(tekrar, dim=2)
        q, k, v = (z.transpose(1, 2) for z in (q, k, v))
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.o(y.transpose(1, 2).reshape(b, t, self.h * self.hd))


class SwiGLU(nn.Module):
    def __init__(self, c: Yapilandirma) -> None:
        super().__init__()
        self.w1 = nn.Linear(c.d_model, c.ileri_boyut, bias=False)
        self.w3 = nn.Linear(c.d_model, c.ileri_boyut, bias=False)
        self.w2 = nn.Linear(c.ileri_boyut, c.d_model, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w2(F.silu(self.w1(x)) * self.w3(x))


class Blok(nn.Module):
    def __init__(self, c: Yapilandirma) -> None:
        super().__init__()
        self.n1 = RMSNorm(c.d_model)
        self.dikkat = Dikkat(c)
        self.n2 = RMSNorm(c.d_model)
        self.mlp = SwiGLU(c)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        x = x + self.dikkat(self.n1(x), cos, sin)
        return x + self.mlp(self.n2(x))


class DilModeli(nn.Module):
    def __init__(self, c: Yapilandirma) -> None:
        super().__init__()
        self.cfg = c
        self.emb = nn.Embedding(c.sozluk_boyutu, c.d_model)
        self.bloklar = nn.ModuleList(Blok(c) for _ in range(c.katman_sayisi))
        self.norm = RMSNorm(c.d_model)
        self.lm_head = nn.Linear(c.d_model, c.sozluk_boyutu, bias=False)
        self.lm_head.weight = self.emb.weight  # bağlı ağırlıklar
        cos, sin = rope_tablosu(c.d_model // c.bas_sayisi, c.baglam, c.rope_taban)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        self._ilk_deger_ata()

    def _ilk_deger_ata(self) -> None:
        for m in self.modules():
            if isinstance(m, (nn.Linear, nn.Embedding)):
                nn.init.normal_(m.weight, std=0.02)
        # Artık bağlantılar: derinlik arttıkça çıkış projeksiyonları küçülür (GPT-2 / Llama geleneği).
        olcek = (2 * self.cfg.katman_sayisi) ** -0.5
        for blok in self.bloklar:
            blok.dikkat.o.weight.data.mul_(olcek)
            blok.mlp.w2.weight.data.mul_(olcek)

    def forward(
        self, idx: torch.Tensor, hedef: torch.Tensor | None = None
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        t = idx.shape[1]
        if t > self.cfg.baglam:
            raise ValueError(f"Dizi uzunluğu {t}, bağlam {self.cfg.baglam} sınırını aşıyor")
        x = self.emb(idx)
        cos, sin = self.cos[:t], self.sin[:t]
        for blok in self.bloklar:
            x = blok(x, cos, sin)
        logits = self.lm_head(self.norm(x))
        kayip = None
        if hedef is not None:
            kayip = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)), hedef.reshape(-1), ignore_index=-100
            )
        return logits, kayip

    def parametre_sayisi(self) -> int:
        return sum(p.numel() for p in self.parameters())


def model_olustur(boyut: str, sozluk_boyutu: int) -> DilModeli:
    if boyut not in BOYUTLAR:
        raise ValueError(f"Bilinmeyen boyut: {boyut}. Seçenekler: {', '.join(BOYUTLAR)}")
    return DilModeli(Yapilandirma(sozluk_boyutu=sozluk_boyutu, **BOYUTLAR[boyut]))
