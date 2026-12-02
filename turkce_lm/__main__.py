"""python -m turkce_lm {tokenizer|veri|egit|sft|sohbet|olc}"""
import sys

def main():
    if len(sys.argv) < 2:
        print(__doc__); return
    k, rest = sys.argv[1], sys.argv[2:]
    if k == "egit":
        from .egitim import ana; ana(rest)
    elif k == "sft":
        from .sft import ana; ana(rest)
    elif k == "tokenizer":
        import argparse, glob
        from .tokenizer import egit
        p = argparse.ArgumentParser(); p.add_argument("--metin", nargs="+", required=True)
        p.add_argument("--vocab", type=int, default=32000); p.add_argument("--cikti", default="cikti/tokenizer")
        p.add_argument("--morfolojik", type=int, default=1); a = p.parse_args(rest)
        satirlar = [b for y in a.metin for f in glob.glob(y) for b in open(f, encoding="utf8").read().split("\n") if b.strip()]
        t = egit(satirlar, a.vocab, bool(a.morfolojik), a.cikti); print("sözcük hazinesi:", t.vocab_boyutu)
    elif k == "veri":
        import argparse, glob
        from .tokenizer import TurkceTokenizer
        from . import veri
        p = argparse.ArgumentParser(); p.add_argument("--tokenizer", required=True); p.add_argument("--cikti", default="cikti/veri")
        p.add_argument("--hf", help="örn. HuggingFaceFW/fineweb-2:tur_Latn"); p.add_argument("--metin", nargs="*")
        p.add_argument("--azami-token", type=int, default=None); a = p.parse_args(rest)
        tk = TurkceTokenizer.yukle(a.tokenizer)
        if a.hf:
            ad, _, ad2 = a.hf.partition(":"); akis = veri.hf_akis(ad, ad2 or None)
        else:
            akis = veri.yerel_akis([f for y in a.metin for f in glob.glob(y)])
        print(veri.hazirla(akis, tk, a.cikti, a.azami_token))
    elif k == "sohbet":
        import argparse, os, torch
        from .model import TurkceLM, Yapilandirma
        from .tokenizer import TurkceTokenizer
        p = argparse.ArgumentParser(); p.add_argument("--model", required=True); p.add_argument("--tokenizer", required=True)
        p.add_argument("--istem", default="Türkiye'nin başkenti"); p.add_argument("--azami", type=int, default=100)
        p.add_argument("--sohbet", action="store_true"); a = p.parse_args(rest)
        ck = torch.load(os.path.join(a.model, "son.pt"), map_location="cpu"); m = TurkceLM(Yapilandirma(**ck["cfg"]))
        m.load_state_dict(ck["model"]); tk = TurkceTokenizer.yukle(a.tokenizer)
        if a.sohbet:
            ids, _ = tk.sohbet_kodla([{"rol": "kullanici", "icerik": a.istem}])
        else:
            ids = tk.kodla(a.istem, bos=True)
        out = m.uret(torch.tensor([ids]), a.azami, dur_id=tk.son_id if a.sohbet else None)
        print(tk.coz(out[0, len(ids):].tolist() if a.sohbet else out[0].tolist()))
    else:
        print(__doc__)

main()
