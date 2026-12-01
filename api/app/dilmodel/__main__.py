"""Komut satırı: python -m app.dilmodel <komut>

  analiz KELIME                     Biçimbilim: kök, ekler, ünlü uyumu
  butce PARAMETRE [--gflops N]      Chinchilla token bütçesi ve CPU'da tahmini süre
  egit --veri a.txt [b.txt ...] --cikti DIZIN [--boyut mini] [--sozluk 8000] [--adim 500]
  uret --model DIZIN --istem METIN [--uzunluk 80] [--sicaklik 0.8]
"""

from __future__ import annotations

import argparse
import sys

from .morfoloji import analiz_et, hece_sayisi, unlu_uyumu_var_mi


def _analiz(a: argparse.Namespace) -> int:
    for kelime in a.kelimeler:
        s = analiz_et(kelime)
        print(f"{kelime}: kök={s.kok} morfemler={'+'.join(s.morfemler)} "
              f"etiketler={','.join(s.etiketler) or '-'} hece={hece_sayisi(kelime)} "
              f"ünlü_uyumu={'evet' if unlu_uyumu_var_mi(kelime) else 'hayır'}")
    return 0


def _butce(a: argparse.Namespace) -> int:
    from .egitim import chinchilla_butcesi

    b = chinchilla_butcesi(a.parametre)
    saat = b["flop"] / (a.gflops * 1e9) / 3600
    print(f"parametre: {a.parametre:,}")
    print(f"Chinchilla token bütçesi (20 x N): {b['token']:,.0f}")
    print(f"Eğitim FLOP (6 x N x D): {b['flop']:.3e}")
    print(f"{a.gflops:.0f} GFLOP/s varsayımıyla süre: {saat:,.1f} saat ({saat / 24:,.1f} gün)")
    return 0


def _egit(a: argparse.Namespace) -> int:
    import torch

    from .egitim import EgitimAyari, kaydet, pretrain
    from .model import model_olustur
    from .tokenizer import egit as tokenizer_egit
    from .veri import metinleri_oku

    metinler = list(metinleri_oku(a.veri))
    if not metinler:
        print("Veriden hiç kullanılabilir satır çıkmadı (en az 4 kelime, Türkçe ağırlıklı).", file=sys.stderr)
        return 1
    tok = tokenizer_egit(metinler, sozluk_boyutu=a.sozluk)
    veri = []
    for m in metinler:
        veri.extend(tok.kodla(m))
        veri.append(tok.kimlik("<eos>"))
    ids = torch.tensor(veri, dtype=torch.long)
    model = model_olustur(a.boyut, tok.boyut)
    print(f"satır={len(metinler)} token={ids.numel()} parametre={model.parametre_sayisi():,}")
    if ids.numel() <= model.cfg.baglam + 1:
        print("Veri bağlam uzunluğundan kısa; daha fazla veri ekleyin.", file=sys.stderr)
        return 1
    ayar = EgitimAyari(adim=a.adim, toplu=a.toplu, cihaz=a.cihaz)
    pretrain(model, ids, ayar)
    kaydet(model, tok, a.cikti)
    print(f"kaydedildi: {a.cikti}")
    return 0


def _uret(a: argparse.Namespace) -> int:
    from .egitim import yukle
    from .uretim import uret

    model, tok = yukle(a.model, a.cihaz)
    istem = tok.kodla(a.istem)
    yeni = uret(model, istem, max_yeni=a.uzunluk, sicaklik=a.sicaklik,
                eos_id=tok.kimlik("<eos>"))
    print(tok.coz(yeni))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.dilmodel", description="Türkçe dil modeli araçları")
    alt = p.add_subparsers(dest="komut", required=True)

    a = alt.add_parser("analiz", help="Kelime biçimbilimi")
    a.add_argument("kelimeler", nargs="+")
    a.set_defaults(f=_analiz)

    b = alt.add_parser("butce", help="Chinchilla bütçesi")
    b.add_argument("parametre", type=int)
    b.add_argument("--gflops", type=float, default=100.0)
    b.set_defaults(f=_butce)

    e = alt.add_parser("egit", help="Tokenizer + ön eğitim")
    e.add_argument("--veri", nargs="+", required=True)
    e.add_argument("--cikti", required=True)
    e.add_argument("--boyut", default="mini")
    e.add_argument("--sozluk", type=int, default=8000)
    e.add_argument("--adim", type=int, default=500)
    e.add_argument("--toplu", type=int, default=8)
    e.add_argument("--cihaz", default=None)
    e.set_defaults(f=_egit)

    u = alt.add_parser("uret", help="Eğitilmiş modelden üret")
    u.add_argument("--model", required=True)
    u.add_argument("--istem", required=True)
    u.add_argument("--uzunluk", type=int, default=80)
    u.add_argument("--sicaklik", type=float, default=0.8)
    u.add_argument("--cihaz", default=None)
    u.set_defaults(f=_uret)

    a = p.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    raise SystemExit(main())
