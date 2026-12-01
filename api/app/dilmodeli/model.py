"""Küçük bir Türkçe dil modeli: modern decoder-only Transformer (Llama tarzı).

Kullanılan yöntemler ve kaynakları:

- RMSNorm (Zhang & Sennrich 2019), ön-normalizasyon (pre-norm), eps = 1e-5
- RoPE: döndürmeli konum kodlaması (Su ve ark. 2021), taban frekans theta = 10000
- SwiGLU: kapılı MLP (Shazeer 2020), gizli boyut ~ 8/3 * dim, 64'ün katına yuvarlanır
- GQA: gruplandırılmış sorgu dikkati (Ainslie ve ark. 2023); k/v başı sayısı < sorgu başı sayısı
- Bağlı girdi/çıktı gömmeleri (weight tying, Press & Wolf 2017)
- GPT-2 tarzı başlatma: std 0.02; artık (residual) çıkış projeksiyonları 1/sqrt(2L) ile ölçeklenir
- Dikkat: torch.nn.functional.scaled_dot_product_attention (FlashAttention'ı kullanabilir)

Hiçbir dış model ağırlığı indirilmez; her şey sıfırdan eğitilir.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class Ayarlar:
    sozluk: int = 4096  # tokenizer boyutu (MorfBPE.boyut ile eşleşmeli)
    baglam: int = 256  # en fazla dizi uzunluğu
    katman: int = 4
    boyut: int = 256  # gizli boyut
    sorgu_basi: int = 8
    kv_basi: int = 2  # GQA: sorgu_basi / kv_basi grup
    rope_taban: float = 10000.0
    norm_eps: float = 1e-5

    def __post_init__(self) -> None:
        if self.boyut % self.sorgu_basi:
            raise ValueError("boyut, sorgu_basi'ye bölünmeli")
        if self.sorgu_basi % self.kv_basi:
            raise ValueError("sorgu_basi, kv_basi'ye bölünmeli")
        if (self.boyut // self.sorgu_basi) % 2:
            raise ValueError("baş boyutu çift olmalı (RoPE)")

    @property
    def gizli_mlp(self) -> int:
        h = int(8 * self.boyut / 3)
        return ((h + 63) // 64) * 64

    def parametre_tahmini(self) -> int:
        hd = self.boyut // self.sorgu_basi
        attn = self.boyut * (self.sorgu_basi * hd) + 2 * self.boyut * (self.kv_basi * hd) + (self.sorgu_basi * hd) * self.boyut
        mlp = 3 * self.boyut * self.gizli_mlp
        return self.sozluk * self.boyut + self.katman * (attn + mlp + 2 * self.boyut) + self.boyut

    def to_dict(self) -> dict:
        return asdict(self)


class RMSNorm(nn.Module):
    def __init__(self, boyut: int, eps: float = 1e-5):
        super().__init__()
        self.eps = eps
        self.agirlik = nn.Parameter(torch.ones(boyut))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        olcek = x.float().pow(2).mean(-1, keepdim=True).add(self.eps).rsqrt()
        return (x.float() * olcek).type_as(x) * self.agirlik


def rope_hazirla(baglam: int, hd: int, taban: float) -> tuple[torch.Tensor, torch.Tensor]:
    frekans = 1.0 / (taban ** (torch.arange(0, hd, 2).float() / hd))
    t = torch.arange(baglam).float()
    aci = torch.outer(t, frekans)  # (baglam, hd/2)
    return aci.cos(), aci.sin()


def rope_uygula(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """x: (B, H, T, hd). Çiftleri (x1, x2) bir açı kadar döndürür."""
    t = x.shape[-2]
    cos = cos[:t][None, None]
    sin = sin[:t][None, None]
    x1, x2 = x[..., 0::2], x[..., 1::2]
    o1 = x1 * cos - x2 * sin
    o2 = x1 * sin + x2 * cos
    return torch.stack((o1, o2), dim=-1).flatten(-2)


class Dikkat(nn.Module):
    def __init__(self, ayar: Ayarlar):
        super().__init__()
        self.sorgu_basi = ayar.sorgu_basi
        self.kv_basi = ayar.kv_basi
        self.hd = ayar.boyut // ayar.sorgu_basi
        self.q = nn.Linear(ayar.boyut, ayar.sorgu_basi * self.hd, bias=False)
        self.k = nn.Linear(ayar.boyut, ayar.kv_basi * self.hd, bias=False)
        self.v = nn.Linear(ayar.boyut, ayar.kv_basi * self.hd, bias=False)
        self.o = nn.Linear(ayar.sorgu_basi * self.hd, ayar.boyut, bias=False)
        self.o.is_residual = True  # başlatmada 1/sqrt(2L) ölçeklenir

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        b, t, _ = x.shape
        q = self.q(x).view(b, t, self.sorgu_basi, self.hd).transpose(1, 2)
        k = self.k(x).view(b, t, self.kv_basi, self.hd).transpose(1, 2)
        v = self.v(x).view(b, t, self.kv_basi, self.hd).transpose(1, 2)
        q = rope_uygula(q, cos, sin)
        k = rope_uygula(k, cos, sin)
        tekrar = self.sorgu_basi // self.kv_basi
        k = k.repeat_interleave(tekrar, dim=1)
        v = v.repeat_interleave(tekrar, dim=1)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.o(y.transpose(1, 2).reshape(b, t, -1))


class SwiGLU(nn.Module):
    def __init__(self, ayar: Ayarlar):
        super().__init__()
        h = ayar.gizli_mlp
        self.w1 = nn.Linear(ayar.boyut, h, bias=False)  # kapı
        self.w3 = nn.Linear(ayar.boyut, h, bias=False)  # değer
        self.w2 = nn.Linear(h, ayar.boyut, bias=False)
        self.w2.is_residual = True

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w2(F.silu(self.w1(x)) * self.w3(x))


class Blok(nn.Module):
    def __init__(self, ayar: Ayarlar):
        super().__init__()
        self.n1 = RMSNorm(ayar.boyut, ayar.norm_eps)
        self.dikkat = Dikkat(ayar)
        self.n2 = RMSNorm(ayar.boyut, ayar.norm_eps)
        self.mlp = SwiGLU(ayar)

    def forward(self, x, cos, sin):
        x = x + self.dikkat(self.n1(x), cos, sin)
        return x + self.mlp(self.n2(x))


class TurkceDilModeli(nn.Module):
    def __init__(self, ayar: Ayarlar):
        super().__init__()
        self.ayar = ayar
        self.gomme = nn.Embedding(ayar.sozluk, ayar.boyut)
        self.bloklar = nn.ModuleList(Blok(ayar) for _ in range(ayar.katman))
        self.norm = RMSNorm(ayar.boyut, ayar.norm_eps)
        self.cikis = nn.Linear(ayar.boyut, ayar.sozluk, bias=False)
        self.cikis.weight = self.gomme.weight  # bağlı ağırlıklar
        hd = ayar.boyut // ayar.sorgu_basi
        cos, sin = rope_hazirla(ayar.baglam, hd, ayar.rope_taban)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        self._baslat()

    def _baslat(self) -> None:
        derinlik = self.ayar.katman
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, mean=0.0, std=0.02)
                if getattr(m, "is_residual", False):
                    nn.init.normal_(m.weight, mean=0.0, std=0.02 / math.sqrt(2 * derinlik))
        nn.init.normal_(self.gomme.weight, mean=0.0, std=0.02)

    def forward(self, idx: torch.Tensor, hedef: torch.Tensor | None = None):
        """idx: (B, T) token kimlikleri. hedef verilirse (B, T) çapraz entropi kaybı döner.

        hedef içinde -100 olan konumlar kayıp hesabına girmez (SFT'de kullanıcı kısmı için).
        """
        if idx.shape[1] > self.ayar.baglam:
            raise ValueError("dizi bağlam uzunluğunu aşıyor")
        x = self.gomme(idx)
        for blok in self.bloklar:
            x = blok(x, self.cos, self.sin)
        logit = self.cikis(self.norm(x))
        if hedef is None:
            return logit, None
        kayip = F.cross_entropy(
            logit.reshape(-1, logit.size(-1)), hedef.reshape(-1), ignore_index=-100
        )
        return logit, kayip

    @torch.no_grad()
    def uret(
        self,
        idx: torch.Tensor,
        en_fazla_yeni: int = 64,
        sicaklik: float = 0.8,
        top_p: float = 0.9,
        durdur_id: int | None = None,
    ) -> torch.Tensor:
        """Nükleus (top-p) örneklemesi. KV önbelleği yok: küçük modeller için yeterli."""
        bitti = torch.zeros(idx.shape[0], dtype=torch.bool, device=idx.device)
        for _ in range(en_fazla_yeni):
            kirp = idx[:, -self.ayar.baglam :]
            logit = self(kirp)[0][:, -1, :]
            if sicaklik <= 0:
                sonraki = logit.argmax(-1, keepdim=True)
            else:
                olasilik = F.softmax(logit / sicaklik, dim=-1)
                sirali, indis = torch.sort(olasilik, descending=True, dim=-1)
                kumulatif = sirali.cumsum(-1)
                sirali[(kumulatif - sirali) > top_p] = 0.0
                sirali = sirali / sirali.sum(-1, keepdim=True)
                secim = torch.multinomial(sirali, 1)
                sonraki = indis.gather(-1, secim)
            if durdur_id is not None:
                # bitmiş satırlar eos'tan sonra eos üretmeye devam eder (çağıran maskeler)
                sonraki = torch.where(bitti[:, None], torch.full_like(sonraki, durdur_id), sonraki)
                bitti |= sonraki[:, 0] == durdur_id
            idx = torch.cat([idx, sonraki], dim=1)
            if durdur_id is not None and bool(bitti.all()):
                break
        return idx
