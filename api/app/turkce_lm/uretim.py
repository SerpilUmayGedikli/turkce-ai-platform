"""Üretim (çıkarım): örnekleme, tekrar cezası ve Türkçe ünlü uyumu kısıtı.

Yöntemler:
  - Sıcaklık + top-p (nucleus) örnekleme: olasılık kuyruğundaki saçma tokenları eler.
  - Tekrar cezası: son tokenlerin logitlerini düşürür (döngüsel metni azaltır).
  - Ünlü uyumu kısıtı (kural tabanlı, "constrained decoding" ailesinden): kökten sonra gelen ek
    tokeni, kökün son ünlüsünün ön/arka ve yuvarlak sınıfına uymuyorsa logitini düşürür.
    Örnek: "ev" + "lar" yerine "ev" + "ler" üretilmesi teşvik edilir. Bu bir ipucudur, zorunlu
    bir kural değildir; cezası ayarlanabilir (uyum_cezasi=0 kapatır).
  - KV-önbelleği: her adımda tüm bağlamı yeniden hesaplamak yerine yalnız yeni token işlenir.
"""

from __future__ import annotations

import re

import torch

from .model import TurkceLM
from .morfoloji import beklenen_unlu, ek_unlu_sinifi, ek_yuzey_kumesi
from .tokenizer import MorfolojikTokenizer

_SON_KELIMELER = re.compile(r"[^\W\d_]+$")


def sohbet_istemi(tok: MorfolojikTokenizer, soru: str) -> list[int]:
    return [tok.ozel_id["<|bos|>"], tok.ozel_id["<|kullanici|>"]] + tok.kodla(soru) + [
        tok.ozel_id["<|asistan|>"]
    ]


def uyum_tokenleri(tok: MorfolojikTokenizer) -> tuple[dict[int, str], dict[int, str]]:
    """Ek yüzeyi olan tokenler ve ünlüleri: {id: ünlü} ayrı A ve I sınıfları için."""
    kume = ek_yuzey_kumesi()
    sinif_a: dict[int, str] = {}
    sinif_i: dict[int, str] = {}
    for tid in range(tok.temel_boyut):
        metin = tok.coz([tid])
        if metin not in kume:
            continue
        sinif = ek_unlu_sinifi(metin)
        unlu = next((c for c in metin if c in "aeıiuüö"), None)
        if sinif == "A" and unlu:
            sinif_a[tid] = unlu
        elif sinif == "I" and unlu:
            sinif_i[tid] = unlu
    return sinif_a, sinif_i


def _kelime_sonu(tok: MorfolojikTokenizer, uretilen: list[int]) -> str:
    """Üretilenlerin son kısmındaki, henüz boşlukla bitmemiş (yani o anki) sözcük."""
    son = tok.coz(uretilen[-12:])
    m = _SON_KELIMELER.search(son)
    return m.group(0) if m else ""


@torch.no_grad()
def ornekle(model: TurkceLM, tok: MorfolojikTokenizer, istem_ids: list[int], maks: int = 128,
            sicaklik: float = 0.8, top_p: float = 0.9, tekrar_cezasi: float = 1.1,
            uyum_cezasi: float = 1.0, uyum=None, durdur_id: int | None = None) -> list[int]:
    """Verilen istemden devam eder; durdur_id (varsayılan <|son|>) üretilince durur."""
    cihaz = next(model.parameters()).device
    durdur_id = tok.ozel_id["<|son|>"] if durdur_id is None else durdur_id
    if uyum is None and uyum_cezasi > 0:
        uyum = uyum_tokenleri(tok)
    baglam = model.a.baglam
    girdi = list(istem_ids)[-(baglam - 1) :]     # bağlamdaki (önbelleğe alınmış) tokenler
    uretilen: list[int] = []

    def on_doldur(dizi: list[int]):
        t = torch.tensor([dizi], dtype=torch.long, device=cihaz)
        logits, onb = model(t, None, None)
        return logits[:, -1], onb

    son_logit, onb = on_doldur(girdi)
    onbellek_uzunlugu = len(girdi)
    for _ in range(maks):
        logit = son_logit[0].float()
        # 1) tekrar cezası (son 64 token)
        if tekrar_cezasi != 1.0 and uretilen:
            son = torch.tensor(sorted(set(uretilen[-64:])), device=cihaz)
            secili = logit[son]
            logit[son] = torch.where(secili > 0, secili / tekrar_cezasi, secili * tekrar_cezasi)
        # 2) ünlü uyumu kısıtı: yalnız sözcük ortasındayken (kökte en az 2 harf)
        if uyum is not None and uyum_cezasi > 0:
            kelime = _kelime_sonu(tok, uretilen)
            if len(kelime) >= 2:
                sinif_a, sinif_i = uyum
                for sinif, tablo in (("A", sinif_a), ("I", sinif_i)):
                    beklenen = beklenen_unlu(kelime, sinif)
                    if beklenen is None or not tablo:
                        continue
                    yanlis = [tid for tid, unlu in tablo.items() if unlu != beklenen]
                    if yanlis:
                        logit[torch.tensor(yanlis, device=cihaz)] -= uyum_cezasi
        # 3) sıcaklık ve top-p ile seçim
        if sicaklik <= 0:
            secim = int(torch.argmax(logit).item())
        else:
            olasilik = torch.softmax(logit / sicaklik, dim=-1)
            if top_p < 1.0:
                sirali, indis = torch.sort(olasilik, descending=True)
                kumulatif = torch.cumsum(sirali, dim=-1)
                sirali = sirali.masked_fill(kumulatif - sirali > top_p, 0.0)
                sirali = sirali / sirali.sum()
                secim = int(indis[torch.multinomial(sirali, 1)].item())
            else:
                secim = int(torch.multinomial(olasilik, 1).item())
        uretilen.append(secim)
        if secim == durdur_id:
            break
        # 4) önbellek: yeni token sığmıyorsa bağlamın son yarısını yeniden doldur
        if onbellek_uzunlugu + 1 > baglam:
            tum = (girdi + uretilen)[-(baglam // 2) :]
            son_logit, onb = on_doldur(tum)
            onbellek_uzunlugu = len(tum)
            continue
        logits, onb = model(torch.tensor([[secim]], dtype=torch.long, device=cihaz), None, onb)
        son_logit = logits[:, -1]
        onbellek_uzunlugu += 1
    return uretilen


def uret(model: TurkceLM, tok: MorfolojikTokenizer, soru: str, **kw) -> str:
    """Bir soruya Türkçe yanıt üretir ve metin olarak döndürür (özel tokenlar atılır)."""
    ids = ornekle(model, tok, sohbet_istemi(tok, soru), **kw)
    return tok.coz(ids)
