"""Gözetimli ince ayar (SFT): yalnız asistan yanıtı üzerinde kayıp. Veri: JSONL, her satır
{"mesajlar":[{"rol":"kullanici","icerik":"..."},{"rol":"asistan","icerik":"..."}]}.
Ücretsiz Türkçe talimat verisi önerileri: HF'de Türkçe Alpaca/Dolly çevirileri, Open-Orca çevirileri
(lisansları doğrulayın). Tavsiye: LR = ön-eğitim tepesinin ~1/10'u, 2-3 epoch, etkin batch ~64."""
from __future__ import annotations
import json, os, random, argparse, torch
from .model import TurkceLM, Yapilandirma
from .tokenizer import TurkceTokenizer
from .egitim import optimizer_kur, wsd_lr


def yukle_ornekler(yol, tk, ctx):
    out = []
    for s in open(yol, encoding="utf8"):
        ids, mask = tk.sohbet_kodla(json.loads(s)["mesajlar"], asistan_basla=False)
        if len(ids) <= ctx and sum(mask):
            out.append((ids, mask))
    return out


def ana(argv=None):
    p = argparse.ArgumentParser("SFT")
    p.add_argument("--model", required=True); p.add_argument("--tokenizer", required=True)
    p.add_argument("--veri", required=True); p.add_argument("--cikti", default="cikti/sft")
    p.add_argument("--epoch", type=int, default=3); p.add_argument("--parti", type=int, default=8)
    p.add_argument("--birikim", type=int, default=8); p.add_argument("--lr", type=float, default=6e-5)
    a = p.parse_args(argv)
    aygit = "cuda" if torch.cuda.is_available() else "cpu"
    ck = torch.load(os.path.join(a.model, "son.pt"), map_location="cpu")
    cfg = Yapilandirma(**ck["cfg"]); m = TurkceLM(cfg); m.load_state_dict(ck["model"]); m.to(aygit).train()
    tk = TurkceTokenizer.yukle(a.tokenizer)
    ornek = yukle_ornekler(a.veri, tk, cfg.ctx)
    toplam = a.epoch * (len(ornek) // (a.parti * a.birikim) or 1)
    opt = optimizer_kur(m, a.lr, aygit=aygit); adim = 0
    for ep in range(a.epoch):
        random.shuffle(ornek)
        for i in range(0, len(ornek) - a.parti * a.birikim + 1, a.parti * a.birikim):
            for g in opt.param_groups: g["lr"] = wsd_lr(adim, toplam, a.lr, isinma=max(toplam // 20, 1), bozunma_orani=0.5)
            for j in range(a.birikim):
                grup = ornek[i + j * a.parti: i + (j + 1) * a.parti]
                L = max(len(x[0]) for x in grup)
                ids = torch.tensor([x[0] + [tk.pad_id] * (L - len(x[0])) for x in grup], device=aygit)
                ms = torch.tensor([x[1] + [0] * (L - len(x[1])) for x in grup], device=aygit)
                _, kayip = m(ids[:, :-1], ids[:, 1:], ms[:, 1:])
                (kayip / a.birikim).backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); opt.zero_grad(); adim += 1
            print(f"ep {ep} adım {adim}/{toplam} kayıp {kayip.item():.4f}", flush=True)
    os.makedirs(a.cikti, exist_ok=True)
    torch.save({"model": m.state_dict(), "adim": adim, "cfg": cfg.__dict__}, os.path.join(a.cikti, "son.pt"))


if __name__ == "__main__":
    ana()
