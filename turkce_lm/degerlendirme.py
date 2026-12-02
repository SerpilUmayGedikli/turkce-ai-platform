"""Türkçeye özgü değerlendirme: (1) tokenizer verimi/morfolojik hizalama, (2) ünlü uyumu ve ek-sırası
minimal çiftleri (LM'nin doğru biçime daha yüksek olasılık vermesi), (3) doğrulama ppl'i."""
from __future__ import annotations
import itertools, math, torch
from .morfoloji import MorfolojikBolucu, SINIR, tr_kucuk


def tokenizer_olc(tk, metinler, altin_sinirlar: dict[str, tuple[str, ...]] | None = None):
    """token/sözcük (fertility), karakter/token ve (varsa) altın morfem sınırlarının token sınırıyla çakışma oranı."""
    nt = ns = nk = 0
    for m in metinler:
        nt += len(tk.kodla(m)); ns += len(m.split()); nk += len(m)
    sonuc = {"token_per_sozcuk": nt / max(ns, 1), "karakter_per_token": nk / max(nt, 1)}
    if altin_sinirlar:
        ok = top = 0
        for s, parca in altin_sinirlar.items():
            tokenler = [tk.tok.decode([i]) for i in tk.kodla(s)]
            sinir_tok, p = set(), 0
            for t in tokenler:
                p += len(t); sinir_tok.add(p)
            p = 0
            for x in parca[:-1]:
                p += len(x); top += 1; ok += p in sinir_tok
        sonuc["morfem_siniri_hizalama"] = ok / max(top, 1)
    return sonuc


# --- Ünlü uyumu minimal çiftleri: (gövde, ön/arka) x ek. Doğru biçim yanlışından olası olmalı.
_ARKA = ["kitap", "araba", "okul", "balık", "yol", "kuş", "sokak", "dağ", "kapı", "ağaç"]
_ON = ["ev", "göz", "kedi", "gül", "şehir", "deniz", "köy", "gün", "üzüm", "ölçü"]


def uyum_ciftleri():
    c = []
    for g in _ARKA:
        c += [(f"{g}lar", f"{g}ler"), (f"{g}da", f"{g}de")]
    for g in _ON:
        c += [(f"{g}ler", f"{g}lar"), (f"{g}de", f"{g}da")]
    # ünlü-4'lü (-ın/-in/-un/-ün genitif) ve iyelik: doğru, yanlış
    c += [("kitabın", "kitabin"), ("evin", "evın"), ("okulun", "okulın"), ("gülün", "gülun"),
          ("gözlerim", "gözlarım"), ("kuşlarımız", "kuşlerimiz")]
    return c


@torch.no_grad()
def _logp(model, tk, metin, aygit):
    ids = torch.tensor([tk.kodla(metin, bos=True)], device=aygit)
    mantik, _ = model(ids[:, :-1])
    lp = torch.log_softmax(mantik.float(), -1).gather(-1, ids[:, 1:, None]).squeeze(-1)
    return lp.sum().item()


def uyum_testi(model, tk, aygit="cpu", sablon="Bu {} güzel."):
    """Doğruluk: doğru ünlü uyumlu biçim, yanlışına göre daha yüksek log-olasılıkta mı?"""
    model.eval(); dogru = 0; cift = uyum_ciftleri()
    for d, y in cift:
        dogru += _logp(model, tk, sablon.format(d), aygit) > _logp(model, tk, sablon.format(y), aygit)
    return dogru / len(cift)   # rastgele = 0.5
