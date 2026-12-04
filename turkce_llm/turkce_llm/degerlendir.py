"""Türkçe'ye özgü değerlendirme: perplexity, tokenizer fertility, ÜNLÜ UYUMU/ek seçimi minimal çiftleri.
Minimal çift: aynı kök, doğru ek vs yanlış ek; model doğruya daha yüksek olasılık vermeli."""
from __future__ import annotations
import math
import torch
import torch.nn.functional as F

from . import dilbilgisi as dg

KOKLER = ["ev", "okul", "göz", "kitap", "kuş", "gül", "araba", "çocuk", "deniz", "yol", "kalem", "ağaç",
          "köy", "dağ", "öğretmen", "bahçe", "masa", "kapı", "şehir", "mektup", "ördek", "tarla", "gemi", "kız"]
KALIPLAR = {
    "cogul":   ("{} çok güzel. Bütün {} de aynı.", lambda k: dg.cogul(k)),
    "ayrilma": ("Dün sabah {} döndüm.", lambda k: dg.ayrilma(k)),
    "bulunma": ("Şimdi {} bekliyorum.", lambda k: dg.bulunma(k)),
    "yonelme": ("Yarın {} gideceğiz.", lambda k: dg.yonelme(k)),
}


def _yanlis(kok: str, dogru: str) -> str:
    """Ünlü uyumunu bozan ters ek (ince<->kalın) üretir."""
    ek = dogru[len(kok):]
    ters = {"e": "a", "a": "e", "i": "ı", "ı": "i", "ü": "u", "u": "ü"}
    return kok + "".join(ters.get(h, h) if h in "eaiıüu" else h for h in ek)


def minimal_ciftler() -> list[tuple[str, str, str]]:
    out = []
    for tur, (kalip, fn) in KALIPLAR.items():
        for k in KOKLER:
            d = fn(k); y = _yanlis(k, d)
            if d != y:
                out.append((tur, d, y))
    return out


@torch.no_grad()
def log_olasilik(model, tok, metin: str) -> float:
    cihaz = next(model.parameters()).device
    ids = torch.tensor([tok.kodla(metin, bos=True)], device=cihaz)
    lg, _ = model(ids[:, :-1])
    lp = F.log_softmax(lg.float(), -1).gather(-1, ids[:, 1:, None]).squeeze(-1)
    return lp.sum().item()


def unlu_uyumu_testi(model, tok) -> dict:
    model.eval(); sonuc: dict[str, list[int]] = {}
    for tur, dogru, yanlis in minimal_ciftler():
        ok = log_olasilik(model, tok, "Bu " + dogru + ".") > log_olasilik(model, tok, "Bu " + yanlis + ".")
        sonuc.setdefault(tur, []).append(int(ok))
    r = {t: sum(v) / len(v) for t, v in sonuc.items()}
    r["ortalama"] = sum(r.values()) / len(r)
    return r


@torch.no_grad()
def perplexity(model, veri, cihaz, batch=8, n=50) -> float:
    model.eval(); L = []
    for _ in range(n):
        x, y = veri.parti(batch, cihaz); L.append(model(x, y)[1].item())
    return math.exp(sum(L) / len(L))
