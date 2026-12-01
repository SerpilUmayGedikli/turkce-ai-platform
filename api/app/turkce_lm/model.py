"""Türkçe dil modeli: modern decoder-only transformer (küçük boyutlu, CPU'da eğitilebilir).

Kullanılan yöntemler (ve neden):
  - RMSNorm (ön-normalizasyon): LayerNorm'dan daha az hesap, LLaMA/Qwen ailesinde standart.
  - RoPE (döndürmeli konum kodlaması): uzunluk genellemesi, mutlak konum tablosu yok.
  - SwiGLU MLP: GELU'ya göre daha iyi kayıp/hesap oranı (Shazeer 2020).
  - QK-normalizasyonu: dikkat logitlerini sınırlar, büyük modellerde kararsızlığı azaltır.
  - GQA (gruplu sorgu dikkati): anahtar/değer başlık sayısı < sorgu başlık sayısı; çıkarımda
    KV-önbelleğini küçültür.
  - Bağlı gömme (tied embeddings): küçük modellerde parametre tasarrufu.
  - Bayraklı MoE YOK: küçük ölçekte yönlendirme yükü faydasını geçer; ölçek büyürse eklenebilir.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class Ayarlar:
    sozluk: int = 4000          # tokenizer boyutu (özel tokenlar dahil)
    baglam: int = 256           # en fazla dizi uzunluğu
    derinlik: int = 6           # transformer katmanı sayısı
    boyut: int = 256            # gizli boyut
    bas: int = 8                # sorgu başlığı sayısı
    anahtar_bas: int = 4        # anahtar/değer başlığı (GQA)
    kapi_boyutu: int = 0        # 0 => ~ (8/3)*boyut, 64'ün katına yuvarlanır
    taban_frekansi: float = 10000.0
    dusme: float = 0.0          # eğitimde dropout (küçük veride 0 önerilir)

    def mlp_boyutu(self) -> int:
        if self.kapi_boyutu:
            return self.kapi_boyutu
        h = int(8 * self.boyut / 3)
        return ((h + 63) // 64) * 64

    def to_dict(self) -> dict:
        return asdict(self)


class RMSNorm(nn.Module):
    def __init__(self, boyut: int, eps: float = 1e-6):
        super().__init__()
        self.agirlik = nn.Parameter(torch.ones(boyut))
        self.eps = eps

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        olcek = torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps)
        return (x * olcek) * self.agirlik


def _rope_tablosu(baglam: int, bas_boyut: int, taban: float, cihaz) -> tuple[torch.Tensor, torch.Tensor]:
    yari = bas_boyut // 2
    frekans = 1.0 / (taban ** (torch.arange(0, yari, device=cihaz).float() / yari))
    t = torch.arange(baglam, device=cihaz).float()
    aci = torch.outer(t, frekans)
    return aci.cos(), aci.sin()


def _rope_uygula(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    # x: (B, H, T, D). Çift/tek boyutları döndür (yarı-bölme düzeni).
    x1, x2 = x[..., : x.shape[-1] // 2], x[..., x.shape[-1] // 2 :]
    cos = cos[None, None, : x.shape[2]]
    sin = sin[None, None, : x.shape[2]]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1)


class Dikkat(nn.Module):
    def __init__(self, a: Ayarlar):
        super().__init__()
        self.bas, self.anahtar_bas = a.bas, a.anahtar_bas
        self.bas_boyut = a.boyut // a.bas
        self.sorgu = nn.Linear(a.boyut, a.bas * self.bas_boyut, bias=False)
        self.anahtar = nn.Linear(a.boyut, a.anahtar_bas * self.bas_boyut, bias=False)
        self.deger = nn.Linear(a.boyut, a.anahtar_bas * self.bas_boyut, bias=False)
        self.cikis = nn.Linear(a.bas * self.bas_boyut, a.boyut, bias=False)
        self.q_norm = RMSNorm(self.bas_boyut)
        self.k_norm = RMSNorm(self.bas_boyut)
        self.dusme = a.dusme

    def forward(self, x, cos, sin, onbellek=None):
        B, T, _ = x.shape
        q = self.sorgu(x).view(B, T, self.bas, self.bas_boyut).transpose(1, 2)
        k = self.anahtar(x).view(B, T, self.anahtar_bas, self.bas_boyut).transpose(1, 2)
        v = self.deger(x).view(B, T, self.anahtar_bas, self.bas_boyut).transpose(1, 2)
        q, k = self.q_norm(q), self.k_norm(k)
        ofset = 0 if onbellek is None else onbellek[0].shape[2]
        q = _rope_uygula(q, cos[ofset:], sin[ofset:])
        k = _rope_uygula(k, cos[ofset:], sin[ofset:])
        if onbellek is not None:
            k = torch.cat([onbellek[0], k], dim=2)
            v = torch.cat([onbellek[1], v], dim=2)
        yeni_onbellek = (k, v)
        tekrar = self.bas // self.anahtar_bas            # GQA: anahtar/değerleri başlıklara yay
        k_t = k.repeat_interleave(tekrar, dim=1)
        v_t = v.repeat_interleave(tekrar, dim=1)
        duzen = self.dusme if self.training else 0.0
        if onbellek is None:
            cikti = F.scaled_dot_product_attention(q, k_t, v_t, is_causal=T > 1, dropout_p=duzen)
        else:
            # Önbellekli: her sorgu, geçmişin tamamını ve kendinden önceki yeni tokenleri görür.
            P = k_t.shape[2]
            maske = None
            if T > 1:
                maske = torch.ones(T, P, dtype=torch.bool, device=x.device).tril(diagonal=P - T)
            cikti = F.scaled_dot_product_attention(q, k_t, v_t, attn_mask=maske)
        cikti = cikti.transpose(1, 2).contiguous().view(B, T, -1)
        return self.cikis(cikti), yeni_onbellek


class SwiGLU(nn.Module):
    def __init__(self, a: Ayarlar):
        super().__init__()
        h = a.mlp_boyutu()
        self.w1 = nn.Linear(a.boyut, h, bias=False)
        self.w3 = nn.Linear(a.boyut, h, bias=False)
        self.w2 = nn.Linear(h, a.boyut, bias=False)

    def forward(self, x):
        return self.w2(F.silu(self.w1(x)) * self.w3(x))


class Blok(nn.Module):
    def __init__(self, a: Ayarlar):
        super().__init__()
        self.norm1 = RMSNorm(a.boyut)
        self.dikkat = Dikkat(a)
        self.norm2 = RMSNorm(a.boyut)
        self.mlp = SwiGLU(a)

    def forward(self, x, cos, sin, onbellek=None):
        h, yeni = self.dikkat(self.norm1(x), cos, sin, onbellek)
        x = x + h
        x = x + self.mlp(self.norm2(x))
        return x, yeni


class TurkceLM(nn.Module):
    def __init__(self, a: Ayarlar):
        super().__init__()
        self.a = a
        self.gomme = nn.Embedding(a.sozluk, a.boyut)
        self.bloklar = nn.ModuleList(Blok(a) for _ in range(a.derinlik))
        self.son_norm = RMSNorm(a.boyut)
        self.cikis = nn.Linear(a.boyut, a.sozluk, bias=False)
        self.cikis.weight = self.gomme.weight  # bağlı gömme
        cos, sin = _rope_tablosu(a.baglam * 2, a.boyut // a.bas, a.taban_frekansi, "cpu")
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        self.apply(self._ilk_deger)

    @staticmethod
    def _ilk_deger(m):
        if isinstance(m, nn.Linear):
            nn.init.normal_(m.weight, std=0.02)
        elif isinstance(m, nn.Embedding):
            nn.init.normal_(m.weight, std=0.02)

    def parametre_sayisi(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(self, idx: torch.Tensor, hedef: torch.Tensor | None = None,
                onbellekler=None, ozel_z_kaybi: float = 0.0):
        """Kayıp (hedef verilirse) ve logitleri döndürür. hedef -100 olan konumlar yok sayılır."""
        x = self.gomme(idx)
        yeni = []
        for i, blok in enumerate(self.bloklar):
            x, o = blok(x, self.cos, self.sin, None if onbellekler is None else onbellekler[i])
            yeni.append(o)
        x = self.son_norm(x)
        logits = self.cikis(x)
        if hedef is None:
            return logits, yeni
        kayip = F.cross_entropy(logits.reshape(-1, logits.size(-1)), hedef.reshape(-1),
                                ignore_index=-100)
        if ozel_z_kaybi > 0:
            # z-kaybı: softmax normalizasyon sabitini (log-sum-exp) sıfıra çeker; eğitim kararlılığı
            z = torch.logsumexp(logits.float(), dim=-1)
            mask = (hedef != -100).reshape(-1)
            kayip = kayip + ozel_z_kaybi * (z.reshape(-1)[mask] ** 2).mean()
        return logits, kayip

    @torch.no_grad()
    def uret_adim(self, idx, onbellekler=None):
        """KV-önbellekli tek adım: yalnızca son tokenin logitlerini döndürür."""
        logits, yeni = self.forward(idx, None, onbellekler)
        return logits[:, -1], yeni
