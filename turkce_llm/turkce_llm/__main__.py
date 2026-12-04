"""python -m turkce_llm <komut>
  tokenizer  --kaynak wiki --sozluk 32000 --cikti runs/tok [--morfolojisiz]
  veri       --kaynak wiki fineweb2 --tok runs/tok --cikti runs/veri
  egit       --boyut kucuk --veri runs/veri --cikti runs/kucuk [--cizelge wsd]
  sft        --ck runs/kucuk/son.pt --tok runs/tok --jsonl sohbet.jsonl --cikti runs/kucuk/sft.pt
  uret       --ck runs/kucuk/son.pt --tok runs/tok --istem "Türkiye'nin başkenti"
  degerlendir --ck runs/kucuk/son.pt --tok runs/tok --veri runs/veri
"""
import argparse
import torch

from .yapilandirma import EgitimCfg, ModelCfg, MODELLER, ONERI
from .tokenizer import TurkceTokenizer


def _model(ck, cihaz):
    from .model import TurkceLM
    d = torch.load(ck, map_location=cihaz)
    m = TurkceLM(ModelCfg(**d["cfg"])).to(cihaz); m.load_state_dict(d["model"]); return m.eval()


def main():
    p = argparse.ArgumentParser(prog="turkce_llm"); s = p.add_subparsers(dest="k", required=True)
    t = s.add_parser("tokenizer"); t.add_argument("--kaynak", default="wiki"); t.add_argument("--sozluk", type=int, default=32000)
    t.add_argument("--belge", type=int, default=200000); t.add_argument("--cikti", required=True); t.add_argument("--morfolojisiz", action="store_true")
    v = s.add_parser("veri"); v.add_argument("--kaynak", nargs="+", default=["wiki"]); v.add_argument("--tok", required=True)
    v.add_argument("--cikti", required=True); v.add_argument("--belge", type=int, default=None)
    e = s.add_parser("egit"); e.add_argument("--boyut", default="mini", choices=MODELLER); e.add_argument("--veri", required=True)
    e.add_argument("--cikti", required=True); e.add_argument("--tok", required=True); e.add_argument("--adim", type=int, default=20000)
    e.add_argument("--cizelge", default="cosine", choices=["cosine", "wsd"])
    f = s.add_parser("sft"); f.add_argument("--ck", required=True); f.add_argument("--tok", required=True)
    f.add_argument("--jsonl", required=True); f.add_argument("--cikti", required=True)
    u = s.add_parser("uret"); u.add_argument("--ck", required=True); u.add_argument("--tok", required=True); u.add_argument("--istem", required=True)
    d = s.add_parser("degerlendir"); d.add_argument("--ck", required=True); d.add_argument("--tok", required=True); d.add_argument("--veri")
    a = p.parse_args(); cihaz = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if a.k == "tokenizer":
        from .veri import metin_akisi, kalite_ok
        belgeler = [m for m in metin_akisi(a.kaynak, a.belge) if kalite_ok(m)]
        tk = TurkceTokenizer.egit(belgeler, a.sozluk, not a.morfolojisiz, yol=a.cikti)
        print(tk.verimlilik(belgeler[:2000]))
    elif a.k == "veri":
        from .veri import hazirla
        print(hazirla(a.kaynak, TurkceTokenizer.yukle(a.tok), a.cikti, a.belge))
    elif a.k == "egit":
        from .egitim import egit
        tk = TurkceTokenizer.yukle(a.tok)
        mc = ModelCfg(sozluk=tk.sozluk_boyu, **MODELLER[a.boyut])
        ec = EgitimCfg(toplam_adim=a.adim, cizelge=a.cizelge, seq=min(1024, mc.maks_uzunluk), **ONERI[a.boyut])
        egit(mc, ec, a.veri, a.cikti)
    elif a.k == "sft":
        from .lora import sft
        sft(_model(a.ck, cihaz), TurkceTokenizer.yukle(a.tok), a.jsonl, a.cikti)
    elif a.k == "uret":
        tk = TurkceTokenizer.yukle(a.tok); m = _model(a.ck, cihaz)
        x = torch.tensor([tk.kodla(a.istem, bos=True)], device=cihaz)
        print(tk.coz(m.uret(x, eos_id=tk.eos_id)[0].tolist()))
    elif a.k == "degerlendir":
        from .degerlendir import unlu_uyumu_testi, perplexity
        from .veri import BinVeri
        tk = TurkceTokenizer.yukle(a.tok); m = _model(a.ck, cihaz)
        print("ünlü uyumu:", unlu_uyumu_testi(m, tk))
        if a.veri:
            print("ppl:", perplexity(m, BinVeri(a.veri + "/val.bin", min(1024, m.c.maks_uzunluk)), cihaz))


if __name__ == "__main__":
    main()
