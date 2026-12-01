"""Komut satırı: python -m app.dilmodeli {egit,uret,degerlendir} ...

Örnek (api/ klasöründen):
  python -m app.dilmodeli egit data/belgeler --cikti out/tr_lm
  python -m app.dilmodeli uret --model out/tr_lm --istem "Kargo" --en-fazla 60
  python -m app.dilmodeli degerlendir --model out/tr_lm data/belgeler
"""

from __future__ import annotations

import argparse
import json
import sys

from .degerlendir import tum_olcumler
from .egitim import egit, metinleri_oku, uret, yukle
from .model import Ayar


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="app.dilmodeli", description="Sıfırdan Türkçe dil modeli")
    alt = p.add_subparsers(dest="komut", required=True)

    e = alt.add_parser("egit", help="Tokenizer ve modeli eğit")
    e.add_argument("veri", nargs="+", help="metin dosyası ya da klasörü (.txt/.md)")
    e.add_argument("--cikti", required=True)
    e.add_argument("--adim", type=int, default=1500)
    e.add_argument("--parti", type=int, default=16)
    e.add_argument("--sozluk", type=int, default=1000)
    e.add_argument("--katman", type=int, default=4)
    e.add_argument("--gomme", type=int, default=128)
    e.add_argument("--bas", type=int, default=4)
    e.add_argument("--baglam", type=int, default=128)
    e.add_argument("--tohum", type=int, default=0)

    u = alt.add_parser("uret", help="Metin üret")
    u.add_argument("--model", required=True)
    u.add_argument("--istem", default="")
    u.add_argument("--en-fazla", type=int, default=80)
    u.add_argument("--sicaklik", type=float, default=0.8)
    u.add_argument("--top-k", type=int, default=40)

    d = alt.add_parser("degerlendir", help="Ölçümleri çalıştır")
    d.add_argument("veri", nargs="+")
    d.add_argument("--model", required=True)
    d.add_argument("--istem", default="Kargo")

    a = p.parse_args(argv)
    if a.komut == "egit":
        ayar = Ayar(katman=a.katman, gomme=a.gomme, bas=a.bas, baglam=a.baglam)
        gecmis = egit(a.veri, a.cikti, ayar=ayar, adim=a.adim, parti=a.parti, sozluk=a.sozluk, tohum=a.tohum)
        print(json.dumps({"son_dogrulama_kaybi": gecmis["dogrulama_kaybi"][-1]}, ensure_ascii=False))
    elif a.komut == "uret":
        model, tok = yukle(a.model)
        print(uret(model, tok, a.istem, a.en_fazla, a.sicaklik, a.top_k))
    elif a.komut == "degerlendir":
        model, tok = yukle(a.model)
        metinler = metinleri_oku(a.veri)
        uretilen = uret(model, tok, a.istem, en_fazla=200)
        print(json.dumps(tum_olcumler(model, tok, metinler, uretilen), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
