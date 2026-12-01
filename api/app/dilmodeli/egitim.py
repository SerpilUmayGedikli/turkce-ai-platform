"""Veri hazırlama, eğitim döngüsü, kayıt/yükleme ve üretim.

Öğrenme oranı programı (modded-nanogpt'ye benzer): kısa ısınma, sabit, son %45'te
doğrusal düşüş; taban oranı 0.1 (sıfır değil). Muon ve AdamW aynı programı paylaşır.
"""

from __future__ import annotations

import json
import math
import os
import random
import time
from pathlib import Path

import torch
import torch.nn.functional as F

from .model import Ayar, TurkceDilModeli
from .optim import optimizer_kur
from .tokenizer import MorfemTokenizer

METIN_UZANTILARI = (".txt", ".md")


def metinleri_oku(yollar: list[str]) -> list[str]:
    """Dosya ya da klasörlerden metin toplar (.txt, .md). Boş dosyalar atlanır."""
    metinler: list[str] = []
    for yol in yollar:
        p = Path(yol)
        dosyalar = sorted(p.rglob("*")) if p.is_dir() else [p]
        for d in dosyalar:
            if d.suffix.lower() in METIN_UZANTILARI and d.is_file():
                metin = d.read_text(encoding="utf-8").strip()
                if metin:
                    metinler.append(metin)
    if not metinler:
        raise ValueError(f"Hiç metin bulunamadı: {yollar}")
    return metinler


def ogrenme_carpani(adim: int, toplam: int, isinma: float = 0.02, sogutma: float = 0.45, taban: float = 0.1) -> float:
    if adim < isinma * toplam:
        return max(adim / max(1, isinma * toplam), 1e-3)
    if adim < (1 - sogutma) * toplam:
        return 1.0
    kalan = (toplam - adim) / max(1, sogutma * toplam)
    return taban + (1 - taban) * max(0.0, kalan)


def _parti(veri: torch.Tensor, b: int, t: int, gen: random.Random) -> tuple[torch.Tensor, torch.Tensor]:
    basl = torch.tensor([gen.randint(0, len(veri) - t - 2) for _ in range(b)])
    x = torch.stack([veri[i : i + t] for i in basl])
    y = torch.stack([veri[i + 1 : i + 1 + t] for i in basl])
    return x, y


@torch.no_grad()
def dogrulama_kaybi(model: TurkceDilModeli, veri: torch.Tensor, b: int = 16, parti: int = 8) -> float:
    model.eval()
    gen = random.Random(0)
    toplam = 0.0
    for _ in range(parti):
        x, y = _parti(veri, b, model.ayar.baglam, gen)
        _, kayip = model(x, y)
        toplam += float(kayip.detach())
    model.train()
    return toplam / parti


def egit(
    yollar: list[str],
    cikti: str,
    ayar: Ayar | None = None,
    adim: int = 1500,
    parti: int = 16,
    sozluk: int = 1000,
    lr_adam: float = 3e-3,
    lr_muon: float = 0.02,
    tohum: int = 0,
    log=print,
) -> dict:
    torch.manual_seed(tohum)
    gen = random.Random(tohum)
    os.makedirs(cikti, exist_ok=True)

    metinler = metinleri_oku(yollar)
    tok = MorfemTokenizer.egit(metinler, hedef_boyut=sozluk)
    tok.kaydet(os.path.join(cikti, "tokenizer.json"))

    ayar = ayar or Ayar()
    ayar.sozluk = tok.boyut
    model = TurkceDilModeli(ayar)

    ids: list[int] = []
    for metin in metinler:
        ids.extend(tok.kodla(metin))
        ids.append(tok.kimlik["<eos>"])
    veri = torch.tensor(ids, dtype=torch.long)
    ayrim = int(0.9 * len(veri))
    egitim_veri, dogrulama_veri = veri[:ayrim], veri[ayrim:]
    if len(dogrulama_veri) < ayar.baglam + 2:
        dogrulama_veri = egitim_veri  # çok küçük veri: doğrulama eğitim verisiyle yapılır (uyarı)
        log("uyarı: veri çok küçük, doğrulama eğitim verisi üzerinden ölçülüyor")

    adam, muon = optimizer_kur(model, lr_adam, lr_muon)
    for g in adam.param_groups + muon.param_groups:
        g["baz_lr"] = g["lr"]

    log(f"tokenizer: {tok.boyut} token | model: {model.parametre_sayisi():,} parametre | veri: {len(veri):,} token")
    gecmis = {"adim": [], "egitim_kaybi": [], "dogrulama_kaybi": []}
    t0 = time.time()
    for a in range(adim):
        carpan = ogrenme_carpani(a, adim)
        for g in adam.param_groups + muon.param_groups:
            g["lr"] = g["baz_lr"] * carpan
        x, y = _parti(egitim_veri, parti, ayar.baglam, gen)
        _, kayip = model(x, y)
        adam.zero_grad(set_to_none=True)
        muon.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        adam.step()
        muon.step()
        if a % 100 == 0 or a == adim - 1:
            dk = dogrulama_kaybi(model, dogrulama_veri)
            gecmis["adim"].append(a)
            gecmis["egitim_kaybi"].append(float(kayip.detach()))
            gecmis["dogrulama_kaybi"].append(dk)
            log(f"adım {a:5d} | eğitim {float(kayip.detach()):.3f} | doğrulama {dk:.3f} | {time.time() - t0:.0f} sn")

    torch.save({"durum": model.state_dict(), "ayar": ayar.to_dict()}, os.path.join(cikti, "model.pt"))
    with open(os.path.join(cikti, "egitim_gecmisi.json"), "w", encoding="utf-8") as f:
        json.dump(gecmis, f, ensure_ascii=False, indent=2)
    return gecmis


def yukle(cikti: str) -> tuple[TurkceDilModeli, MorfemTokenizer]:
    tok = MorfemTokenizer.yukle(os.path.join(cikti, "tokenizer.json"))
    kayit = torch.load(os.path.join(cikti, "model.pt"), map_location="cpu", weights_only=False)
    ayar = Ayar(**kayit["ayar"])
    model = TurkceDilModeli(ayar)
    model.load_state_dict(kayit["durum"])
    model.eval()
    return model, tok


@torch.no_grad()
def uret(
    model: TurkceDilModeli,
    tok: MorfemTokenizer,
    istem: str,
    en_fazla: int = 80,
    sicaklik: float = 0.8,
    top_k: int = 40,
    tohum: int | None = 0,
) -> str:
    if tohum is not None:
        torch.manual_seed(tohum)
    ids = tok.kodla(istem)
    baglam = model.ayar.baglam
    for _ in range(en_fazla):
        girdi = torch.tensor([ids[-baglam:]], dtype=torch.long)
        logit, _ = model(girdi)
        son = logit[0, -1]
        if sicaklik <= 0:
            yeni = int(son.argmax())
        else:
            son = son / sicaklik
            if top_k:
                esik = torch.topk(son, min(top_k, son.numel())).values[-1]
                son = son.masked_fill(son < esik, float("-inf"))
            yeni = int(torch.multinomial(F.softmax(son, dim=-1), 1))
        if yeni == tok.kimlik["<eos>"]:
            break
        ids.append(yeni)
    return tok.coz(ids)
