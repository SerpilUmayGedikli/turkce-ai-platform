"""Komut satırı. Tümü yerel ve ücretsiz çalışır.

    python -m app.turkce_lm tokenizer --veri data/belgeler --cikti runs/tok --boyut 4000
    python -m app.turkce_lm egit     --veri data/belgeler --tokenizer runs/tok --cikti runs/m1 --adim 2000
    python -m app.turkce_lm sft      --model runs/m1 --veri sft.jsonl --cikti runs/m1-sft --adim 500
    python -m app.turkce_lm grpo     --model runs/m1-sft --istemler istemler.txt --cikti runs/m1-grpo
    python -m app.turkce_lm uret     --model runs/m1-sft --istem "Kargom ne zaman gelir?"
    python -m app.turkce_lm olc      --model runs/m1 --veri data/belgeler

Not: Bu komutların hepsi CPU'da çalışır; büyük bir veri için --cihaz cuda (varsa) kullanın.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch

from . import degerlendirme, egitim, pekistirme, uretim, veri
from .model import Ayarlar, TurkceLM
from .tokenizer import MorfolojikTokenizer


def _tokenizer(args):
    metinler = veri.dosyalari_oku([Path(p) for p in args.veri])
    if not metinler:
        raise SystemExit("Veri bulunamadı (.txt/.md).")
    temiz, ist = veri.hazirla(metinler, kalite_esigi=not args.kalite_kapali)
    print(f"Veri: {ist}")
    tok = MorfolojikTokenizer.egit(temiz, boyut=args.boyut, morfolojik=not args.duz)
    tok.kaydet(args.cikti)
    print(f"Tokenizer kaydedildi: {args.cikti}  (sözlük={tok.boyut}, birleştirme={len(tok.merges)})")


def _egit(args):
    tok = MorfolojikTokenizer.yukle(args.tokenizer)
    metinler, _ = veri.hazirla(veri.dosyalari_oku([Path(p) for p in args.veri]))
    a = Ayarlar(sozluk=tok.boyut, baglam=args.baglam, derinlik=args.derinlik, boyut=args.boyut,
                bas=args.bas, anahtar_bas=args.anahtar_bas)
    model = TurkceLM(a)
    print(egitim.parametre_ozeti(model))
    ayar = egitim.EgitimAyari(adim=args.adim, batch=args.batch, baglam=args.baglam, cihaz=args.cihaz)
    egitim.egit_on_egitim(model, tok, metinler, ayar)
    egitim.kaydet(model, tok, args.cikti, ayar)
    print(f"Model kaydedildi: {args.cikti}")


def _sft(args):
    model, tok = egitim.yukle(args.model)
    ornekler = veri.sft_orneklerini_oku(args.veri)
    ayar = egitim.EgitimAyari(adim=args.adim, batch=args.batch, baglam=model.a.baglam,
                              muon_lr=args.muon_lr, cihaz=args.cihaz)
    egitim.egit_sft(model, tok, ornekler, ayar)
    egitim.kaydet(model, tok, args.cikti, ayar)
    print(f"SFT modeli kaydedildi: {args.cikti}")


def _grpo(args):
    model, tok = egitim.yukle(args.model)
    istemler = [s.strip() for s in Path(args.istemler).read_text(encoding="utf-8").splitlines() if s.strip()]
    ayar = pekistirme.GrpoAyari(grup=args.grup, adim=args.adim, lr=args.lr)
    pekistirme.egit_grpo(model, tok, istemler, ayar)
    egitim.kaydet(model, tok, args.cikti)
    (Path(args.cikti) / "grpo.json").write_text(json.dumps(ayar.to_dict(), indent=2), encoding="utf-8")
    print(f"GRPO modeli kaydedildi: {args.cikti}")


def _uret(args):
    model, tok = egitim.yukle(args.model)
    torch.manual_seed(args.tohum)
    cikti = uretim.uret(model, tok, args.istem, maks=args.maks, sicaklik=args.sicaklik,
                        top_p=args.top_p, uyum_cezasi=args.uyum_cezasi)
    print(cikti)


def _olc(args):
    model, tok = egitim.yukle(args.model)
    metinler = veri.dosyalari_oku([Path(p) for p in args.veri])
    print(json.dumps(degerlendirme.rapor(model, tok, metinler), ensure_ascii=False, indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(prog="turkce_lm", description="Türkçe morfoloji-duyarlı dil modeli")
    alt = p.add_subparsers(dest="komut", required=True)

    t = alt.add_parser("tokenizer", help="morfolojik BPE tokenizer eğit")
    t.add_argument("--veri", nargs="+", required=True)
    t.add_argument("--cikti", required=True)
    t.add_argument("--boyut", type=int, default=4000)
    t.add_argument("--duz", action="store_true", help="morfoloji kapalı (karşılaştırma için düz BPE)")
    t.add_argument("--kalite-kapali", action="store_true")
    t.set_defaults(f=_tokenizer)

    e = alt.add_parser("egit", help="ön eğitim (sonraki token)")
    e.add_argument("--veri", nargs="+", required=True)
    e.add_argument("--tokenizer", required=True)
    e.add_argument("--cikti", required=True)
    e.add_argument("--adim", type=int, default=2000)
    e.add_argument("--batch", type=int, default=16)
    e.add_argument("--baglam", type=int, default=256)
    e.add_argument("--derinlik", type=int, default=6)
    e.add_argument("--boyut", type=int, default=256)
    e.add_argument("--bas", type=int, default=8)
    e.add_argument("--anahtar-bas", type=int, default=4)
    e.add_argument("--cihaz", default="auto")
    e.set_defaults(f=_egit)

    s = alt.add_parser("sft", help="gözetimli ince ayar (JSONL: soru/cevap)")
    s.add_argument("--model", required=True)
    s.add_argument("--veri", required=True)
    s.add_argument("--cikti", required=True)
    s.add_argument("--adim", type=int, default=500)
    s.add_argument("--batch", type=int, default=8)
    s.add_argument("--muon-lr", type=float, default=0.005)
    s.add_argument("--cihaz", default="auto")
    s.set_defaults(f=_sft)

    g = alt.add_parser("grpo", help="pekiştirmeli öğrenme (GRPO, morfoloji ödülü)")
    g.add_argument("--model", required=True)
    g.add_argument("--istemler", required=True, help="her satırda bir istem")
    g.add_argument("--cikti", required=True)
    g.add_argument("--adim", type=int, default=50)
    g.add_argument("--grup", type=int, default=4)
    g.add_argument("--lr", type=float, default=1e-5)
    g.set_defaults(f=_grpo)

    u = alt.add_parser("uret", help="yanıt üret")
    u.add_argument("--model", required=True)
    u.add_argument("--istem", required=True)
    u.add_argument("--maks", type=int, default=128)
    u.add_argument("--sicaklik", type=float, default=0.8)
    u.add_argument("--top-p", type=float, default=0.9)
    u.add_argument("--uyum-cezasi", type=float, default=1.0)
    u.add_argument("--tohum", type=int, default=0)
    u.set_defaults(f=_uret)

    o = alt.add_parser("olc", help="bit/bayt, morfem sınırı hizası, uyum ihlali")
    o.add_argument("--model", required=True)
    o.add_argument("--veri", nargs="+", required=True)
    o.set_defaults(f=_olc)

    args = p.parse_args(argv)
    random.seed(0)
    args.f(args)


if __name__ == "__main__":
    main()
