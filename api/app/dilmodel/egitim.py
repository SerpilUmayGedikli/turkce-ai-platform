"""Ön eğitim (next-token), denetimli ince ayar (SFT) ve model kaydetme/yükleme.

Chinchilla bütçesi (Hoffmann ve ark., 2022, arXiv:2203.15556): hesaplama-optimal eğitimde
token sayısı ≈ 20 x parametre sayısı; eğitim maliyeti ≈ 6 x N x D FLOP.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

import torch
import torch.nn.functional as F

from .model import DilModeli, Yapilandirma
from .optimizasyon import BirlesikOptimizer, ogrenme_orani
from .tokenizer import TurkceTokenizer

CHINCHILLA_ORANI = 20


def chinchilla_butcesi(parametre_sayisi: int) -> dict[str, float]:
    token = CHINCHILLA_ORANI * parametre_sayisi
    flop = 6.0 * parametre_sayisi * token
    return {"token": float(token), "flop": flop}


@dataclass
class EgitimAyari:
    adim: int = 200
    toplu: int = 8
    lr_muon: float = 0.02
    lr_adam: float = 1e-3
    kirpma: float = 1.0
    cihaz: str | None = None
    log_aralik: int = 50


def _cihaz_sec(cihaz: str | None) -> torch.device:
    if cihaz:
        return torch.device(cihaz)
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def pretrain(
    model: DilModeli,
    veri: torch.Tensor,
    ayar: EgitimAyari,
    gunluk=print,
) -> list[float]:
    """veri: token kimliklerinden oluşan 1B LongTensor. Rastgele pencerelerle next-token eğitimi."""
    cihaz = _cihaz_sec(ayar.cihaz)
    model.to(cihaz).train()
    t = model.cfg.baglam
    if veri.numel() <= t + 1:
        raise ValueError(f"Veri çok kısa: {veri.numel()} token, en az {t + 2} gerekli")
    veri = veri.to(cihaz)
    opt = BirlesikOptimizer(model, ayar.lr_muon, ayar.lr_adam)
    kayiplar: list[float] = []
    ust = veri.numel() - t - 1
    for adim in range(ayar.adim):
        opt.oran_uygula(ogrenme_orani(adim, ayar.adim))
        ind = torch.randint(0, ust, (ayar.toplu,), device=cihaz)
        x = torch.stack([veri[i : i + t] for i in ind.tolist()])
        y = torch.stack([veri[i + 1 : i + t + 1] for i in ind.tolist()])
        _, kayip = model(x, y)
        opt.zero_grad()
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), ayar.kirpma)
        opt.step()
        kayiplar.append(float(kayip.detach()))
        if ayar.log_aralik and (adim + 1) % ayar.log_aralik == 0:
            gunluk(f"adim {adim + 1}/{ayar.adim} kayip {kayiplar[-1]:.4f}")
    model.eval()
    return kayiplar


# --- Denetimli ince ayar (sohbet biçimi) ---------------------------------------------------------

def sohbet_ornegi(
    tok: TurkceTokenizer, kullanici: str, dusunce: str, cevap: str
) -> tuple[list[int], list[int]]:
    """Dizi ve etiketleri döndürür. Etiketlerde yalnızca asistan kısmı öğrenilir (diğerleri -100).

    Biçim: <kullanıcı> soru <eos> <asistan> <düşünce> akıl yürütme </düşünce> <cevap> yanıt </cevap> <eos>
    """
    def ozel(ad: str) -> int:
        kim = tok.kimlik(ad)
        if kim is None:
            raise ValueError(f"Özel belirteç yok: {ad}")
        return kim

    giris = [ozel("<kullanıcı>")] + tok.kodla(kullanici) + [ozel("<eos>")]
    asistan_basi = [ozel("<asistan>")]
    asistan = (
        [ozel("<düşünce>")] + tok.kodla(dusunce) + [ozel("</düşünce>")]
        + [ozel("<cevap>")] + tok.kodla(cevap) + [ozel("</cevap>")] + [ozel("<eos>")]
    )
    dizi = giris + asistan_basi + asistan
    etiket = [-100] * (len(giris) + len(asistan_basi)) + asistan
    return dizi, etiket


def sft_egit(
    model: DilModeli,
    ornekler: list[tuple[list[int], list[int]]],
    epoch: int = 1,
    lr: float = 5e-4,
    cihaz: str | None = None,
    gunluk=print,
) -> list[float]:
    cihaz_ = _cihaz_sec(cihaz)
    model.to(cihaz_).train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95))
    t = model.cfg.baglam
    kayiplar: list[float] = []
    for ep in range(epoch):
        sira = list(range(len(ornekler)))
        random.shuffle(sira)
        for i in sira:
            dizi, etiket = ornekler[i]
            dizi = dizi[: t + 1]
            etiket = etiket[: t + 1]
            if len(dizi) < 2:
                continue
            x = torch.tensor([dizi[:-1]], device=cihaz_)
            y = torch.tensor([etiket[1:]], device=cihaz_)
            if (y != -100).sum() == 0:
                continue
            _, kayip = model(x, y)
            opt.zero_grad()
            kayip.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            kayiplar.append(float(kayip.detach()))
        gunluk(f"sft epoch {ep + 1}/{epoch} son kayip {kayiplar[-1] if kayiplar else float('nan'):.4f}")
    model.eval()
    return kayiplar


# --- Kaydetme / yükleme -------------------------------------------------------------------------

def kaydet(model: DilModeli, tok: TurkceTokenizer, dizin: str | Path) -> None:
    yol = Path(dizin)
    yol.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), yol / "model.pt")
    (yol / "yapilandirma.json").write_text(
        json.dumps(model.cfg.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tok.kaydet(yol / "tokenizer.json")


def yukle(dizin: str | Path, cihaz: str | None = None) -> tuple[DilModeli, TurkceTokenizer]:
    yol = Path(dizin)
    cfg = Yapilandirma(**json.loads((yol / "yapilandirma.json").read_text(encoding="utf-8")))
    model = DilModeli(cfg)
    model.load_state_dict(torch.load(yol / "model.pt", map_location=_cihaz_sec(cihaz)))
    model.eval()
    return model, TurkceTokenizer.yukle(yol / "tokenizer.json")
