"""Eğitim: ön eğitim (sonraki token), gözetimli ince ayar (SFT) ve checkpoint yönetimi.

Sohbet biçimi (SFT ve GRPO ortak):
    <|bos|><|kullanici|>{soru}<|asistan|>[<|dusunce|>{düşünce}]{cevap}<|son|>
Kayıp yalnızca <|asistan|> SONRASI tokenlar üzerinden hesaplanır (yükleme maskesi): model
soruyu ezberlemek yerine yanıtı üretmeyi öğrenir. "<|dusunce|>" bölümü isteğe bağlıdır: model
önce Türkçe bir akıl yürütme yazıp sonra yanıtlayabilir.
"""

from __future__ import annotations

import json
import math
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import torch

from .model import Ayarlar, TurkceLM
from .optim import karisik_optimizer, ogrenme_oranini_ayarla, wsd_carpani
from .tokenizer import MorfolojikTokenizer

KAYIP_YOK = -100


@dataclass
class EgitimAyari:
    adim: int = 2000
    batch: int = 16
    baglam: int = 256
    muon_lr: float = 0.02
    adam_lr: float = 3e-3
    isinma: int = 100
    sogma_orani: float = 0.2
    z_kaybi: float = 1e-4
    kirpma: float = 1.0
    kayit_her: int = 50
    tohum: int = 0
    cihaz: str = "cpu"

    def to_dict(self) -> dict:
        return asdict(self)


def secin_cihaz(cihaz: str) -> str:
    if cihaz == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return cihaz


# ----------------------------------------------------------------- ön eğitim verisi
def ogeleri_birlestir(tok: MorfolojikTokenizer, metinler: list[str]) -> torch.Tensor:
    """Belgeleri <|bos|> ayırıcısıyla tek bir uzun token dizisine çevirir."""
    bos = tok.ozel_id["<|bos|>"]
    ids: list[int] = []
    for m in metinler:
        ids.append(bos)
        ids.extend(tok.kodla(m))
    return torch.tensor(ids, dtype=torch.long)


def _on_egitim_partisi(veri: torch.Tensor, batch: int, baglam: int, rng: random.Random):
    son = len(veri) - baglam - 1
    if son <= 0:
        raise ValueError("Eğitim verisi bağlamdan kısa; daha çok metin ekleyin veya --baglam düşürün.")
    baslar = [rng.randrange(0, son) for _ in range(batch)]
    x = torch.stack([veri[s : s + baglam] for s in baslar])
    y = torch.stack([veri[s + 1 : s + baglam + 1] for s in baslar])
    return x, y


# ----------------------------------------------------------------- SFT verisi
def sohbet_ornegi(tok: MorfolojikTokenizer, soru: str, cevap: str, dusunce: str | None = None):
    """(ids, labels) döndürür. labels: yükleme kısmı -100; yanıt ve <|son|> hedeftir."""
    istem = [tok.ozel_id["<|bos|>"], tok.ozel_id["<|kullanici|>"]] + tok.kodla(soru)
    istem.append(tok.ozel_id["<|asistan|>"])
    hedef: list[int] = []
    if dusunce:
        hedef.append(tok.ozel_id["<|dusunce|>"])
        hedef += tok.kodla(dusunce)
    hedef += tok.kodla(cevap)
    hedef.append(tok.ozel_id["<|son|>"])
    ids = istem + hedef
    labels = [KAYIP_YOK] * len(istem) + hedef
    return ids, labels


def sft_partisi(ornekler: list[tuple[list[int], list[int]]], dolu_ids: list[int], baglam: int,
                batch: int, rng: random.Random):
    secim = [rng.choice(ornekler) for _ in range(batch)]
    en_uzun = min(max(len(i) for i, _ in secim), baglam + 1)
    x = torch.full((batch, en_uzun - 1), dolu_ids[0], dtype=torch.long)
    y = torch.full((batch, en_uzun - 1), KAYIP_YOK, dtype=torch.long)
    for r, (ids, lab) in enumerate(secim):
        ids, lab = ids[: en_uzun], lab[: en_uzun]
        n = len(ids) - 1
        x[r, :n] = torch.tensor(ids[:-1], dtype=torch.long)
        y[r, :n] = torch.tensor(lab[1:], dtype=torch.long)
    return x, y


# ----------------------------------------------------------------- döngü
def _dongu(model: TurkceLM, ayar: EgitimAyari, parti, adim_sayisi: int, log, ozel_kayit=None):
    cihaz = secin_cihaz(ayar.cihaz)
    model.to(cihaz)
    model.train()
    optimizerler = karisik_optimizer(model, ayar.muon_lr, ayar.adam_lr)
    temel = [[g["lr"] for g in o.param_groups] for o in optimizerler]
    rng = random.Random(ayar.tohum)
    gecmis = []
    t0 = time.time()
    for adim in range(adim_sayisi):
        carpan = wsd_carpani(adim, adim_sayisi, ayar.isinma, ayar.sogma_orani)
        for o, t in zip(optimizerler, temel):
            ogrenme_oranini_ayarla([o], carpan, t)
        x, y = parti(rng)
        x, y = x.to(cihaz), y.to(cihaz)
        _, kayip = model(x, y, ozel_z_kaybi=ayar.z_kaybi)
        for o in optimizerler:
            o.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), ayar.kirpma)
        for o in optimizerler:
            o.step()
        if adim % ayar.kayit_her == 0 or adim == adim_sayisi - 1:
            v = float(kayip.item())
            gecmis.append({"adim": adim, "kayip": v})
            log(f"adim {adim:5d}/{adim_sayisi}  kayıp {v:.4f}  lr çarpanı {carpan:.3f}  "
                f"süre {time.time() - t0:.0f}s")
        if ozel_kayit is not None and adim and adim % 500 == 0:
            ozel_kayit(adim)
    model.eval()
    return gecmis


def egit_on_egitim(model: TurkceLM, tok: MorfolojikTokenizer, metinler: list[str],
                   ayar: EgitimAyari, log=print, ozel_kayit=None):
    veri = ogeleri_birlestir(tok, metinler)
    log(f"Eğitim belirteci sayısı: {len(veri)}")
    parti = lambda rng: _on_egitim_partisi(veri, ayar.batch, ayar.baglam, rng)  # noqa: E731
    return _dongu(model, ayar, parti, ayar.adim, log, ozel_kayit)


def egit_sft(model: TurkceLM, tok: MorfolojikTokenizer, ornekler: list[dict],
             ayar: EgitimAyari, log=print):
    paket = [sohbet_ornegi(tok, o["soru"], o["cevap"], o.get("dusunce")) for o in ornekler]
    if not paket:
        raise ValueError("SFT için örnek yok.")
    dolu = [tok.ozel_id["<|son|>"]]
    parti = lambda rng: sft_partisi(paket, dolu, ayar.baglam, ayar.batch, rng)  # noqa: E731
    log(f"SFT örnek sayısı: {len(paket)}")
    return _dongu(model, ayar, parti, ayar.adim, log)


# ----------------------------------------------------------------- kaydet / yükle
def kaydet(model: TurkceLM, tok: MorfolojikTokenizer, klasor: str | Path, ayar: EgitimAyari | None = None):
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), klasor / "model.pt")
    (klasor / "config.json").write_text(json.dumps(model.a.to_dict(), ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    tok.kaydet(klasor)
    if ayar is not None:
        (klasor / "egitim.json").write_text(json.dumps(ayar.to_dict(), ensure_ascii=False, indent=2),
                                            encoding="utf-8")


def yukle(klasor: str | Path, cihaz: str = "cpu") -> tuple[TurkceLM, MorfolojikTokenizer]:
    klasor = Path(klasor)
    a = Ayarlar(**json.loads((klasor / "config.json").read_text(encoding="utf-8")))
    model = TurkceLM(a)
    model.load_state_dict(torch.load(klasor / "model.pt", map_location=cihaz))
    model.to(cihaz).eval()
    return model, MorfolojikTokenizer.yukle(klasor)


def parametre_ozeti(model: TurkceLM) -> str:
    n = model.parametre_sayisi()
    return f"{n / 1e6:.2f} M parametre (kayıp başlangıcı ~ ln(V) = {math.log(model.a.sozluk):.2f})"
