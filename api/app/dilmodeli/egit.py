"""Eğitim döngüsü, kontrol noktası kaydı/yükleme ve doğrulama kaybı.

Kontrol noktası tek dosyadır: model ağırlıkları, model ayarı, tokenizer sözlüğü ve
eğitim geçmişi birlikte saklanır. Böylece üretim için ayrıca bir yapılandırma gerekmez.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import torch

from .model import DilModeli, ModelAyar, ONCEDEN_AYARLAR
from .optim import lr_carpani, optimizer_kur
from .tokenizer import MorfemBPE
from .veri import BatchUretici, akis_olustur, bolunmus, metin_dosyalari


@dataclass
class EgitAyar:
    adim: int = 500
    batch: int = 8
    adam_lr: float = 3e-3
    muon_lr: float = 0.02
    wd: float = 0.1
    clip: float = 1.0
    isinma: float = 0.05
    taban_oran: float = 0.1       # kosinüsün indiği oran (modded-nanogpt: LR tabanı 0.1)
    sozluk_boyutu: int = 2000
    log_her: int = 50
    dogrulama_her: int = 100
    seed: int = 0
    cihaz: str = "cpu"


@dataclass
class EgitSonuc:
    model: DilModeli
    tok: MorfemBPE
    gecmis: list[dict] = field(default_factory=list)


@torch.no_grad()
def dogrulama_kaybi(model: DilModeli, akis: torch.Tensor, ctx: int, batch: int, cihaz: str, ornek: int = 8) -> float:
    model.eval()
    ort = BatchUretici(akis, ctx, batch, seed=123)
    toplam = 0.0
    for _ in range(ornek):
        idx, hedef = ort.al()
        _, kayip = model(idx.to(cihaz), hedef.to(cihaz))
        toplam += kayip.item()
    model.train()
    return toplam / ornek


def egit(
    kaynak: list[str | Path],
    ayar_adi: str | ModelAyar = "kucuk",
    egit_ayar: EgitAyar | None = None,
    cikti: str | Path | None = None,
) -> EgitSonuc:
    egit_ayar = egit_ayar or EgitAyar()
    torch.manual_seed(egit_ayar.seed)
    temel = ayar_adi if isinstance(ayar_adi, ModelAyar) else ONCEDEN_AYARLAR[ayar_adi]
    metinler = metin_dosyalari(kaynak)
    tok = MorfemBPE().egit(metinler, boyut=egit_ayar.sozluk_boyutu)
    model_ayar = replace(temel, vocab_size=tok.boyut)  # önceden tanımlı ayarı değiştirme
    akis = akis_olustur(tok, metinler)
    egitim, dogrulama = bolunmus(akis)

    model = DilModeli(model_ayar).to(egit_ayar.cihaz)
    optimizerler = optimizer_kur(model, egit_ayar.adam_lr, egit_ayar.muon_lr, egit_ayar.wd)
    tabanlar = [[g["lr"] for g in o.param_groups] for o in optimizerler]
    ort = BatchUretici(egitim, model_ayar.ctx_len, egit_ayar.batch, seed=egit_ayar.seed)

    gecmis: list[dict] = []
    t0 = time.time()
    en_iyi_dk, en_iyi_durum = float("inf"), None  # doğrulama kaybı en düşük olan ağırlıklar
    model.train()
    for adim in range(egit_ayar.adim):
        carpan = lr_carpani(adim, egit_ayar.adim, egit_ayar.isinma, egit_ayar.taban_oran)
        for o, taban in zip(optimizerler, tabanlar):
            for g, b in zip(o.param_groups, taban):
                g["lr"] = b * carpan

        idx, hedef = ort.al()
        _, kayip = model(idx.to(egit_ayar.cihaz), hedef.to(egit_ayar.cihaz))
        for o in optimizerler:
            o.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), egit_ayar.clip)
        for o in optimizerler:
            o.step()

        if adim % egit_ayar.log_her == 0 or adim == egit_ayar.adim - 1:
            kayit = {"adim": adim, "egitim_kaybi": round(kayip.item(), 4), "lr_carpan": round(carpan, 4),
                     "sure_sn": round(time.time() - t0, 1)}
            if adim % egit_ayar.dogrulama_her == 0 or adim == egit_ayar.adim - 1:
                dk = dogrulama_kaybi(model, dogrulama, model_ayar.ctx_len, egit_ayar.batch, egit_ayar.cihaz)
                kayit["dogrulama_kaybi"] = round(dk, 4)
                kayit["dogrulama_perplexity"] = round(math.exp(min(dk, 50)), 2)
                if dk < en_iyi_dk:
                    en_iyi_dk = dk
                    en_iyi_durum = {k: v.detach().clone() for k, v in model.state_dict().items()}
            gecmis.append(kayit)

    # Küçük veride son adım ezberlemiş olabilir: doğrulamada en iyi noktayı geri yükle.
    if en_iyi_durum is not None:
        model.load_state_dict(en_iyi_durum)
        gecmis.append({"en_iyi_dogrulama_kaybi": round(en_iyi_dk, 4)})

    if cikti is not None:
        kaydet(cikti, model, tok, gecmis)
    return EgitSonuc(model=model, tok=tok, gecmis=gecmis)


def kaydet(yol: str | Path, model: DilModeli, tok: MorfemBPE, gecmis: list[dict]) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "ayar": asdict(model.ayar),
            "durum": model.state_dict(),
            "tokenizer": tok.sozluge(),
            "gecmis": gecmis,
        },
        yol,
    )
    return yol


def yukle(yol: str | Path, cihaz: str = "cpu") -> EgitSonuc:
    veri = torch.load(yol, map_location=cihaz, weights_only=False)
    ayar = ModelAyar(**veri["ayar"])
    model = DilModeli(ayar)
    model.load_state_dict(veri["durum"])
    model.to(cihaz).eval()
    return EgitSonuc(model=model, tok=MorfemBPE.sozlukten(veri["tokenizer"]), gecmis=veri.get("gecmis", []))


def gecmisi_yaz(gecmis: list[dict], yol: str | Path) -> None:
    Path(yol).write_text(json.dumps(gecmis, ensure_ascii=False, indent=2), encoding="utf-8")
