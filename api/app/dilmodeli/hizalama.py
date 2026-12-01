"""Son eğitim (post-training): SFT, DPO ve GRPO kayıpları.

SFT  : yalnızca yanıt tokenlerinde çapraz entropi (istem konumları -100 ile maskelenir).
DPO  : Rafailov ve ark. (2023). Tercih çiftleri (seçilen, reddedilen) için
       L = -log sigmoid(beta * [(log pi_s - log ref_s) - (log pi_r - log ref_r)]),  beta = 0.1.
GRPO : DeepSeekMath (Shao ve ark., 2024), arXiv:2402.03300.
       Her istem için G yanıt üretilir; avantaj grup içinde normalize edilir:
           A_i = (r_i - ortalama(r)) / std(r)
       Amaç, kırpılmış oran (PPO tarzı) ve KL cezasıyla birlikte:
           oran = pi / pi_eski,   kırpma: [1 - eps, 1 + eps],  eps = 0.2
           KL tahmincisi (k3): exp(ref - pi) - (ref - pi) - 1,  beta_KL = 0.04 (TRL varsayılanı;
           DeepSeekMath makalesindeki değer bu arama sonuçlarında doğrulanamadı).
       Kayıp token düzeyinde ortalanır (DAPO'daki uygulamaya benzer; dizi uzunluğu
       önyargısını azaltır). Ödül, gorev.odul ile doğrulanabilir.
"""

from __future__ import annotations

import torch
import torch.nn.functional as F

from .gorev import odul
from .model import TurkceDilModeli
from .tokenizer import MorfBPE

KIRPMA_EPS = 0.2
KL_BETA = 0.04
DPO_BETA = 0.1


def dizi_log_olasiligi(model: TurkceDilModeli, idx: torch.Tensor, yanit_maske: torch.Tensor) -> torch.Tensor:
    """Her örnek için yanıt tokenlerinin log olasılık toplamı.

    idx: (B, T). yanit_maske: (B, T), 1 = yanıt tokeni (hedef konumu). Dönüş: (B,)
    Kaydırma: token t, t-1 konumundan tahmin edilir; maske de bu şekilde kaydırılır.
    """
    logit, _ = model(idx)
    logp = F.log_softmax(logit[:, :-1].float(), dim=-1)
    hedef = idx[:, 1:]
    secilen = logp.gather(-1, hedef.unsqueeze(-1)).squeeze(-1)
    maske = yanit_maske[:, 1:].float()
    return (secilen * maske).sum(-1)


def token_log_olasiligi(model: TurkceDilModeli, idx: torch.Tensor) -> torch.Tensor:
    """(B, T-1) token düzeyinde log olasılık (GRPO oranları için)."""
    logit, _ = model(idx)
    logp = F.log_softmax(logit[:, :-1].float(), dim=-1)
    return logp.gather(-1, idx[:, 1:].unsqueeze(-1)).squeeze(-1)


def sft_kaybi(model: TurkceDilModeli, idx: torch.Tensor, hedef: torch.Tensor) -> torch.Tensor:
    """hedef: idx ile aynı şekil; istem konumlarında -100."""
    _, kayip = model(idx[:, :-1], hedef[:, 1:])
    return kayip


def dpo_kaybi(
    pi_secilen: torch.Tensor, pi_reddedilen: torch.Tensor,
    ref_secilen: torch.Tensor, ref_reddedilen: torch.Tensor,
    beta: float = DPO_BETA,
) -> torch.Tensor:
    marj = (pi_secilen - ref_secilen) - (pi_reddedilen - ref_reddedilen)
    return -F.logsigmoid(beta * marj).mean()


def grpo_avantaji(oduller: torch.Tensor, eps: float = 1e-4) -> torch.Tensor:
    """Bir grubun ödüllerinden grup içi normalize avantaj. Tüm ödüller aynıysa sıfır."""
    if oduller.numel() < 2:
        return torch.zeros_like(oduller)
    return (oduller - oduller.mean()) / (oduller.std() + eps)


def grpo_kaybi(
    logp_yeni: torch.Tensor,  # (G, T-1)
    logp_eski: torch.Tensor,  # (G, T-1), gradyansız
    logp_ref: torch.Tensor,  # (G, T-1), gradyansız
    avantaj: torch.Tensor,  # (G,)
    maske: torch.Tensor,  # (G, T-1), 1 = yanıt tokeni
    eps: float = KIRPMA_EPS,
    beta: float = KL_BETA,
) -> torch.Tensor:
    oran = torch.exp(logp_yeni - logp_eski)
    a = avantaj.unsqueeze(-1)
    yuzey = torch.min(oran * a, oran.clamp(1 - eps, 1 + eps) * a)
    fark = logp_ref - logp_yeni
    kl = torch.exp(fark) - fark - 1.0  # k3 tahmincisi, her zaman >= 0
    hedef = yuzey - beta * kl
    return -(hedef * maske).sum() / maske.sum().clamp(min=1.0)


@torch.no_grad()
def grup_uret(model: TurkceDilModeli, tok: MorfBPE, istem: str, G: int, en_fazla: int,
              sicaklik: float = 1.0) -> tuple[torch.Tensor, torch.Tensor, list[str]]:
    """İstemden G yanıt üretir. Dönüş: (idx (G,T), yanit_maske (G,T), yanıt metinleri)."""
    eos = tok.ozel["<|eos|>"]
    istem_ids = tok.kodla(istem)
    base = torch.tensor([istem_ids] * G, dtype=torch.long)
    cikti = model.uret(base, en_fazla_yeni=en_fazla, sicaklik=sicaklik, top_p=1.0, durdur_id=eos)
    uzun = cikti.shape[1]
    maske = torch.zeros_like(cikti)
    metinler = []
    for g in range(G):
        satir = cikti[g].tolist()[len(istem_ids):]
        if eos in satir:
            son = len(istem_ids) + satir.index(eos) + 1  # eos dahil
        else:
            son = uzun
        maske[g, len(istem_ids):son] = 1
        metinler.append(tok.coz(satir))
    return cikti, maske, metinler


def grpo_adimi(
    model: TurkceDilModeli, referans: TurkceDilModeli, tok: MorfBPE,
    gorevler: list[dict], optimizer: torch.optim.Optimizer,
    G: int = 8, en_fazla: int = 12, kirpma: float = 1.0,
) -> dict:
    """Her görev için G yanıt üretir, ödüllendirir ve bir gradyan adımı atar.

    Tek bir güncelleme yapıldığı için oran = 1 olur; kırpma çoklu-epoch (mu > 1) kullanımında
    anlam kazanır. Bu fonksiyon yine de aynı kaybı kullanır ki genişletmek kolay olsun.
    """
    model.train()
    kayiplar, oduller_hepsi = [], []
    for gorev in gorevler:
        idx, maske, metinler = grup_uret(model, tok, gorev["istem"], G, en_fazla)
        r = torch.tensor([odul(m, gorev["cevap"]) for m in metinler])
        oduller_hepsi.append(float(r.mean()))
        avantaj = grpo_avantaji(r)
        if float((avantaj.abs() > 0).sum()) == 0:
            continue  # grup içinde fark yok: öğrenecek bir şey yok
        m_kaydir = maske[:, 1:]
        with torch.no_grad():
            eski = token_log_olasiligi(model, idx)
            ref = token_log_olasiligi(referans, idx)
        yeni = token_log_olasiligi(model, idx)
        kayip = grpo_kaybi(yeni, eski, ref, avantaj, m_kaydir)
        optimizer.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), kirpma)
        optimizer.step()
        kayiplar.append(float(kayip))
    return {
        "ortalama_odul": sum(oduller_hepsi) / max(len(oduller_hepsi), 1),
        "guncellenen_gorev": len(kayiplar),
        "ortalama_kayip": sum(kayiplar) / max(len(kayiplar), 1),
    }


def sft_ornekleri(tok: MorfBPE, gorevler: list[dict], baglam: int) -> list[tuple[list[int], list[int]]]:
    """(ids, hedef) çiftleri. hedef: istem konumlarında -100, yanıt + <|eos|> konumlarında token."""
    eos = tok.ozel["<|eos|>"]
    ornekler = []
    for g in gorevler:
        istem = tok.kodla(g["istem"])
        cevap = tok.kodla(" " + g["cevap"]) + [eos]
        ids = (istem + cevap)[: baglam + 1]
        hedef = ([-100] * len(istem) + cevap)[: baglam + 1]
        ornekler.append((ids, hedef))
    return ornekler


def sft_egit(model: TurkceDilModeli, ornekler: list[tuple[list[int], list[int]]], tok: MorfBPE,
             adim: int = 300, batch: int = 16, lr: float = 3e-3, tohum: int = 0) -> list[float]:
    """Yanıt tokenlerinde SFT. Kısa dizileri <|pad|> ile doldurur (hedefi -100)."""
    import random

    rng = random.Random(tohum)
    torch.manual_seed(tohum)
    pad = tok.ozel["<|pad|>"]
    opt = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95), weight_decay=0.0)
    gecmis: list[float] = []
    model.train()
    for _ in range(adim):
        secim = [rng.choice(ornekler) for _ in range(batch)]
        uzun = max(len(i) for i, _ in secim)
        idx = torch.tensor([i + [pad] * (uzun - len(i)) for i, _ in secim], dtype=torch.long)
        hed = torch.tensor([h + [-100] * (uzun - len(h)) for _, h in secim], dtype=torch.long)
        kayip = sft_kaybi(model, idx, hed)
        opt.zero_grad(set_to_none=True)
        kayip.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        gecmis.append(float(kayip.detach()))
    return gecmis


@torch.no_grad()
def dogruluk(model: TurkceDilModeli, tok: MorfBPE, gorevler: list[dict], en_fazla: int = 12) -> float:
    """Açgözlü (sıcaklık 0) üretimle doğru biçim oranı. Model değerlendirme modunda çalışır."""
    model.eval()
    dogru = 0
    for g in gorevler:
        _, _, metinler = grup_uret(model, tok, g["istem"], 1, en_fazla, sicaklik=0.0)
        dogru += odul(metinler[0], g["cevap"])
    model.train()
    return dogru / max(len(gorevler), 1)
