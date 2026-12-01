"""Pekiştirmeli öğrenme: GRPO (Group Relative Policy Optimization), doğrulanabilir ödülle.

GRPO (DeepSeekMath, 2024; sonra DeepSeek-R1 ve diğer açık modellerde yaygınlaştı):
  - Her istem için G yanıt örneklenir. Ayrı bir "değer (critic) modeli" YOKTUR; avantaj, grup
    içindeki ödüllerin ortalama ve standart sapmasından hesaplanır:  A_i = (r_i - ort) / sd.
  - Politika kaybı, PPO gibi kırpılmış oran (clip) kullanır; ayrıca referans modele KL cezası
    (k3 tahmincisi) ile politikanın çok uzaklaşması engellenir.

Burada ödül "doğrulanabilir" bir kuraldır: yanıtın ünlü uyumu hatasız mı, yeterince uzun mu.
Bu, Türkçe dilbilgisi için dış bir hakem ya da ücretli API gerektirmeden çalışır.
Ödül fonksiyonu dışarıdan verilebilir; kendi ödülünüzü (ör. özet doğruluğu) bu parametreyle eklersiniz.
"""

from __future__ import annotations

import copy
import re
from dataclasses import asdict, dataclass

import torch
import torch.nn.functional as F

from .model import TurkceLM
from .morfoloji import uyum_odulu
from .tokenizer import MorfolojikTokenizer
from .uretim import ornekle, sohbet_istemi, uyum_tokenleri


@dataclass
class GrpoAyari:
    grup: int = 4            # istem başına örnek sayısı (G)
    maks: int = 64           # yanıt başına en fazla token
    sicaklik: float = 1.0
    eps: float = 0.2         # kırpma aralığı
    beta: float = 0.04       # referans KL ağırlığı
    lr: float = 1e-5
    adim: int = 50
    tohum: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def varsayilan_odul(istem: str, cevap: str) -> float:
    """0..1: %70 ünlü uyumu (morfoloji), %30 yeterli uzunluk (en az 8 sözcük)."""
    sozcuk = len(re.findall(r"[^\W\d_]+", cevap))
    uzunluk = min(1.0, sozcuk / 8)
    return 0.7 * uyum_odulu(cevap) + 0.3 * uzunluk


def _logp(model: TurkceLM, diziler: list[list[int]], istem_uzunluklari: list[int], dolgu: int):
    """Her yanıt tokeni için log P(token | önceki). Dönüş: (logp [B, L-1], maske [B, L-1])."""
    L = max(len(d) for d in diziler)
    x = torch.full((len(diziler), L), dolgu, dtype=torch.long, device=next(model.parameters()).device)
    for r, d in enumerate(diziler):
        x[r, : len(d)] = torch.tensor(d, dtype=torch.long)
    logits, _ = model(x[:, :-1], None, None)
    logp = F.log_softmax(logits.float(), dim=-1)
    hedef = x[:, 1:]
    secilen = logp.gather(-1, hedef.unsqueeze(-1)).squeeze(-1)
    maske = torch.zeros_like(secilen)
    for r, (d, p) in enumerate(zip(diziler, istem_uzunluklari)):
        # hedef konumu t, token t+1'dir: yanıt tokenleri p..len(d)-1
        maske[r, max(0, p - 1) : len(d) - 1] = 1.0
    return secilen, maske


def grpo_adimi(politika: TurkceLM, referans: TurkceLM, tok: MorfolojikTokenizer, istemler: list[str],
               optimizer: torch.optim.Optimizer, ayar: GrpoAyari, odul=varsayilan_odul,
               uyum=None) -> dict:
    """Bir GRPO güncellemesi. Döndürür: ortalama ödül, kayıp, yanıt uzunluğu."""
    cihaz = next(politika.parameters()).device
    dolgu = tok.ozel_id["<|son|>"]
    uyum = uyum if uyum is not None else uyum_tokenleri(tok)

    diziler, pl, avantajlar, oduller = [], [], [], []
    politika.eval()
    for istem in istemler:
        istem_ids = sohbet_istemi(tok, istem)
        grup = []
        for _ in range(ayar.grup):
            cikti = ornekle(politika, tok, istem_ids, maks=ayar.maks, sicaklik=ayar.sicaklik,
                            uyum=uyum)
            r = odul(istem, tok.coz(cikti))
            grup.append((istem_ids + cikti, len(istem_ids), r))
        ortalama = sum(g[2] for g in grup) / len(grup)
        sapma = (sum((g[2] - ortalama) ** 2 for g in grup) / len(grup)) ** 0.5
        for dizi, p, r in grup:
            diziler.append(dizi)
            pl.append(p)
            avantajlar.append((r - ortalama) / (sapma + 1e-4))
            oduller.append(r)

    # Politika ve referans logitleri; referans sabit (gradyan yok)
    politika.train()
    logp_pol, maske = _logp(politika, diziler, pl, dolgu)
    with torch.no_grad():
        logp_ref, _ = _logp(referans, diziler, pl, dolgu)
    # Tek güncelleme adımında eski politika = şu anki politika: oran = 1 (kırpma yine de tanımlı)
    logp_eski = logp_pol.detach()
    oran = torch.exp(logp_pol - logp_eski)
    A = torch.tensor(avantajlar, dtype=torch.float32, device=cihaz)[:, None]
    surrogate = torch.min(oran * A, torch.clamp(oran, 1 - ayar.eps, 1 + ayar.eps) * A)
    fark = logp_ref - logp_pol
    kl = torch.exp(fark) - fark - 1.0          # k3 tahmincisi
    kayip = -((surrogate - ayar.beta * kl) * maske).sum() / maske.sum().clamp(min=1.0)

    optimizer.zero_grad(set_to_none=True)
    kayip.backward()
    torch.nn.utils.clip_grad_norm_(politika.parameters(), 1.0)
    optimizer.step()
    politika.eval()
    return {
        "ortalama_odul": sum(oduller) / len(oduller),
        "kayip": float(kayip.item()),
        "kl": float((kl * maske).sum().item() / max(1.0, maske.sum().item())),
    }


def egit_grpo(politika: TurkceLM, tok: MorfolojikTokenizer, istemler: list[str], ayar: GrpoAyari,
              odul=varsayilan_odul, log=print) -> list[dict]:
    referans = copy.deepcopy(politika).eval()
    for p in referans.parameters():
        p.requires_grad_(False)
    optimizer = torch.optim.AdamW(politika.parameters(), lr=ayar.lr, betas=(0.9, 0.95))
    torch.manual_seed(ayar.tohum)
    uyum = uyum_tokenleri(tok)
    gecmis = []
    for adim in range(ayar.adim):
        istem_grubu = [istemler[(adim * 2 + k) % len(istemler)] for k in range(2)]
        s = grpo_adimi(politika, referans, tok, istem_grubu, optimizer, ayar, odul, uyum)
        s["adim"] = adim
        gecmis.append(s)
        if adim % 5 == 0 or adim == ayar.adim - 1:
            log(f"grpo adım {adim:3d}  ödül {s['ortalama_odul']:.3f}  kayıp {s['kayip']:.4f}  kl {s['kl']:.4f}")
    politika.eval()
    return gecmis
