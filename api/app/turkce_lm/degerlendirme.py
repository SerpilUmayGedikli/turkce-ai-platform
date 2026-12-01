"""Değerlendirme: bit/bayt, morfem sınırı hizası, token verimliliği ve ünlü uyumu ihlali.

Neden bit/bayt? Farklı tokenizer'lar aynı metni farklı sayıda token'a böler; "token başına
kayıp" karşılaştırılamaz. Bit/bayt (bpb) ise tokenizer'dan bağımsız bir ölçüdür: toplam
negatif log-olabilirliği (bit) metnin bayt sayısına bölünür. Morfoloji tokenizer'ının asıl
kanıtı bu yüzden "aynı metinde bpb" ve "morfem sınırı hizası"dır.

Sınır hizası: sözcüklerdeki morfem sınırlarının (morfoloji.bol ile) kaçı token sınırına denk
geliyor (geri çağırma) ve token sınırlarının kaçı morfem sınırı (kesinlik)?
"""

from __future__ import annotations

import math
import re

import torch
import torch.nn.functional as F

from .model import TurkceLM
from .morfoloji import bol_onbellekli, metin_uyum
from .tokenizer import MorfolojikTokenizer

_SOZCUK = re.compile(r"[^\W\d_]+")


@torch.no_grad()
def bit_basina_bayt(model: TurkceLM, tok: MorfolojikTokenizer, metinler: list[str]) -> float:
    """Kayıp (bit/bayt). Düşük = daha iyi. Metinler, bağlam penceresi kadar parçalara bölünür."""
    cihaz = next(model.parameters()).device
    bos = tok.ozel_id["<|bos|>"]
    baglam = model.a.baglam
    toplam_bit = 0.0
    toplam_bayt = 0
    model.eval()
    for m in metinler:
        ids = [bos] + tok.kodla(m)
        toplam_bayt += len(m.encode("utf-8"))
        for s in range(0, len(ids) - 1, baglam):
            x = ids[s : s + baglam]
            y = ids[s + 1 : s + baglam + 1]
            if len(y) == 0:
                break
            x = x[: len(y)]
            logits, _ = model(torch.tensor([x], device=cihaz), None, None)
            nll = F.cross_entropy(logits[0].float(), torch.tensor(y, device=cihaz), reduction="sum")
            toplam_bit += nll.item() / math.log(2)
    return toplam_bit / max(1, toplam_bayt)


def sinir_hizasi(tok: MorfolojikTokenizer, metinler: list[str]) -> dict:
    """Morfem sınırı geri çağırma/kesinlik ve token verimliliği (yalnız en az 2 morfemli sözcükler)."""
    m_say = t_say = ortak = sozcuk = token = bayt = 0
    for metin in metinler:
        for s in _SOZCUK.findall(metin):
            parcalar = bol_onbellekli(s)
            if len(parcalar) < 2:
                continue
            morfem_sinir = set()
            konum = 0
            for p, _ in parcalar[:-1]:
                konum += len(p.encode("utf-8"))
                morfem_sinir.add(konum)
            tok_bitisler = {b for _, b in tok.sinirlar(s)}
            tok_sinir = {b for b in tok_bitisler if b < len(s.encode("utf-8"))}
            m_say += len(morfem_sinir)
            t_say += len(tok_sinir)
            ortak += len(morfem_sinir & tok_sinir)
            sozcuk += 1
            token += len(tok.kodla(s))
            bayt += len(s.encode("utf-8"))
    return {
        "sozcuk": sozcuk,
        "sinir_geri_cagirma": ortak / m_say if m_say else 0.0,
        "sinir_kesinlik": ortak / t_say if t_say else 0.0,
        "sozcuk_basina_token": token / sozcuk if sozcuk else 0.0,
        "token_basina_bayt": bayt / token if token else 0.0,
    }


def uyum_ihlali(metinler: list[str]) -> dict:
    ihlal = aday = 0
    for m in metinler:
        i, a = metin_uyum(m)
        ihlal += i
        aday += a
    return {"ihlal": ihlal, "ek_adayi_sozcuk": aday, "ihlal_orani": ihlal / aday if aday else 0.0}


def rapor(model: TurkceLM, tok: MorfolojikTokenizer, metinler: list[str]) -> dict:
    return {
        "bit_basina_bayt": bit_basina_bayt(model, tok, metinler),
        **sinir_hizasi(tok, metinler),
        **uyum_ihlali(metinler),
        "parametre": model.parametre_sayisi(),
        "sozluk": tok.boyut,
    }
