"""Ön-eğitim döngüsü. Tarif (docs/ARASTIRMA.md'de kaynaklarıyla):
AdamW(b1=0.9, b2=0.95, wd=0.1, eps=1e-8), clip=1.0, WSD (warmup-stable-decay) zamanlayıcı,
bf16/fp16 karışık duyarlık, ~0.25-0.5M token/adım küresel batch (küçük modelde), ctx 1024.
Ücretsiz Colab/Kaggle oturumları kesildiğinden: süre sınırı + otomatik kontrol noktası + devam."""
from __future__ import annotations
import math, os, time, json, argparse
import torch
from .model import TurkceLM, yapilandirma_al, Yapilandirma
from .veri import IkiliVeri
from .tokenizer import TurkceTokenizer

# Ölçeğe göre tepe öğrenme hızı (GPT-3 tablosu + nanoGPT/SmolLM pratiği): küçük model büyük LR kaldırır.
LR_TABLOSU = {"tiny": 1e-3, "kucuk": 6e-4, "orta": 3e-4}


def wsd_lr(adim, toplam, tepe, isinma=200, bozunma_orani=0.1, min_oran=0.0):
    """Warmup-Stable-Decay (SmolLM3/MiniCPM): düz plato, son %10'da doğrusal sönüm."""
    if adim < isinma:
        return tepe * (adim + 1) / isinma
    bas = int(toplam * (1 - bozunma_orani))
    if adim < bas:
        return tepe
    t = (adim - bas) / max(toplam - bas, 1)
    return tepe * (1 - t * (1 - min_oran))


def optimizer_kur(model, lr, wd=0.1, aygit="cpu"):
    # ağırlık sönümü yalnız >=2 boyutlu (matris) parametrelere; norm/bias/gömme hariç
    sonumlu = [p for n, p in model.named_parameters() if p.dim() >= 2 and "gomme" not in n and "cikis" not in n]
    sonumsuz = [p for n, p in model.named_parameters() if not (p.dim() >= 2 and "gomme" not in n and "cikis" not in n)]
    kw = dict(fused=True) if aygit.startswith("cuda") else {}
    return torch.optim.AdamW([{"params": sonumlu, "weight_decay": wd}, {"params": sonumsuz, "weight_decay": 0.0}],
                             lr=lr, betas=(0.9, 0.95), eps=1e-8, **kw)


@torch.no_grad()
def dogrula(model, veri, parti, n=20):
    model.eval(); k = 0.0
    for _ in range(n):
        x, y = veri.parti(parti)
        k += model(x, y)[1].item()
    model.train()
    return k / n


def egit(a):
    aygit = "cuda" if torch.cuda.is_available() else "cpu"
    tk = TurkceTokenizer.yukle(a.tokenizer)
    os.makedirs(a.cikti, exist_ok=True)
    yol = os.path.join(a.cikti, "son.pt")
    if os.path.exists(yol):
        ck = torch.load(yol, map_location="cpu"); cfg = Yapilandirma(**ck["cfg"])
    else:
        ck, cfg = None, yapilandirma_al(a.boyut, tk.vocab_boyutu); cfg.ctx = a.ctx or cfg.ctx
    model = TurkceLM(cfg).to(aygit)
    if ck: model.load_state_dict(ck["model"])
    lr = a.lr or LR_TABLOSU[a.boyut]
    opt = optimizer_kur(model, lr, aygit=aygit)
    adim0 = 0
    if ck: opt.load_state_dict(ck["opt"]); adim0 = ck["adim"]
    bf16 = aygit == "cuda" and torch.cuda.is_bf16_supported()
    tip = torch.bfloat16 if bf16 else torch.float16
    olcek = torch.amp.GradScaler(enabled=(aygit == "cuda" and not bf16))
    if a.derle and aygit == "cuda":
        model = torch.compile(model)
    egit_v = IkiliVeri(os.path.join(a.veri, "egitim.bin"), cfg.ctx, aygit)
    dyol = os.path.join(a.veri, "dogrulama.bin")
    if os.path.getsize(dyol) < 2 * (cfg.ctx + 2):  # çok küçük derlemde doğrulama kümesi yoksa eğitimden (yalnız duman testi)
        print("UYARI: doğrulama kümesi boş/küçük; eğitim verisi kullanılıyor (ppl anlamsız)")
        dyol = os.path.join(a.veri, "egitim.bin")
    dog_v = IkiliVeri(dyol, cfg.ctx, aygit)
    tok_adim = a.parti * a.birikim * cfg.ctx
    print(f"param={TurkceLM(cfg).parametre_sayisi()/1e6:.1f}M  lr={lr}  token/adım={tok_adim}  aygıt={aygit} {tip}")
    t0 = time.time(); model.train()
    for adim in range(adim0, a.adim):
        for g in opt.param_groups: g["lr"] = wsd_lr(adim, a.adim, lr, a.isinma)
        for _ in range(a.birikim):
            x, y = egit_v.parti(a.parti)
            with torch.autocast(aygit, dtype=tip, enabled=aygit == "cuda"):
                _, kayip = model(x, y)
            olcek.scale(kayip / a.birikim).backward()
        olcek.unscale_(opt)
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        olcek.step(opt); olcek.update(); opt.zero_grad(set_to_none=True)
        if adim % a.gunluk == 0:
            print(f"adım {adim} kayıp {kayip.item():.4f} gn {gn:.2f} lr {opt.param_groups[0]['lr']:.2e} "
                  f"{(time.time()-t0):.0f}s", flush=True)
        sure_doldu = a.sure_dk and (time.time() - t0) > a.sure_dk * 60
        if (adim + 1) % a.kaydet == 0 or adim + 1 == a.adim or sure_doldu:
            if adim % a.dogrula == 0 or adim + 1 == a.adim or sure_doldu:
                v = dogrula(model, dog_v, a.parti)
                print(f"  doğrulama kaybı {v:.4f} (ppl {math.exp(v):.1f})", flush=True)
            ham = model._orig_mod if hasattr(model, "_orig_mod") else model
            torch.save({"model": ham.state_dict(), "opt": opt.state_dict(), "adim": adim + 1,
                        "cfg": cfg.__dict__}, yol + ".tmp"); os.replace(yol + ".tmp", yol)
        if sure_doldu:
            print("Süre doldu; kontrol noktası yazıldı. Aynı komutla devam edin."); return


def ana(argv=None):
    p = argparse.ArgumentParser("Türkçe LM ön-eğitimi")
    p.add_argument("--veri", required=True); p.add_argument("--tokenizer", required=True)
    p.add_argument("--cikti", default="cikti/lm"); p.add_argument("--boyut", default="kucuk", choices=["tiny", "kucuk", "orta"])
    p.add_argument("--ctx", type=int, default=0); p.add_argument("--adim", type=int, default=20000)
    p.add_argument("--parti", type=int, default=16); p.add_argument("--birikim", type=int, default=16)
    p.add_argument("--lr", type=float, default=0); p.add_argument("--isinma", type=int, default=200)
    p.add_argument("--gunluk", type=int, default=20); p.add_argument("--kaydet", type=int, default=500)
    p.add_argument("--dogrula", type=int, default=500); p.add_argument("--sure-dk", dest="sure_dk", type=float, default=0)
    p.add_argument("--derle", action="store_true")
    egit(p.parse_args(argv))


if __name__ == "__main__":
    ana()
