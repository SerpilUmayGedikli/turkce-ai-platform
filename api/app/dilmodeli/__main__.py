"""Komut satırı: python -m app.dilmodeli {egit,uret,istatistik} ..."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .egit import EgitAyar, egit, yukle, gecmisi_yaz
from .morfoloji import kok_ayir, ses_uyumu_orani
from .tokenizer import MorfemBPE
from .uret import uret
from .veri import metin_dosyalari


def _egit_komutu(a: argparse.Namespace) -> None:
    ayar = EgitAyar(adim=a.adim, batch=a.batch, sozluk_boyutu=a.sozluk, seed=a.tohum, cihaz=a.cihaz)
    sonuc = egit(a.veri, a.model, ayar, cikti=Path(a.cikti) / "model.pt")
    gecmisi_yaz(sonuc.gecmis, Path(a.cikti) / "gecmis.json")
    n = sonuc.model.parametre_sayisi()
    print(f"parametre: {n:,}  sözlük: {sonuc.tok.boyut}  kayıt: {Path(a.cikti) / 'model.pt'}")
    print(f"Chinchilla hedefi (~20 token/parametre): ~{20 * n:,} token. Eğitim verisi bu orana göre ölçeklenmeli.")
    for k in sonuc.gecmis[-3:]:
        print(json.dumps(k, ensure_ascii=False))


def _uret_komutu(a: argparse.Namespace) -> None:
    sonuc = yukle(a.model)
    print(uret(sonuc, a.istem, azami_yeni=a.uzunluk, sicaklik=a.sicaklik, top_k=a.top_k, top_p=a.top_p, tohum=a.tohum))


def _istatistik_komutu(a: argparse.Namespace) -> None:
    metinler = metin_dosyalari(a.veri)
    tok = MorfemBPE().egit(metinler, boyut=a.sozluk)
    tum = " ".join(metinler)
    print(f"sözlük: {tok.boyut}  sözcük başına token: {tok.kelime_basina_token(tum):.3f}")
    print(f"ünlü uyumu ihlal oranı (kaynak metin): {ses_uyumu_orani(tum):.3f}")
    ornek = a.ornek or "evlerimizden kitaplarımızda gelmiş arabayla"
    for kelime in ornek.split():
        print(kelime, kok_ayir(kelime.lower()))


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.dilmodeli")
    alt = p.add_subparsers(dest="komut", required=True)

    e = alt.add_parser("egit", help="Yerel metinlerle model eğit")
    e.add_argument("--veri", nargs="+", required=True, help="metin dosyaları veya klasörler")
    e.add_argument("--model", default="kucuk", choices=["mini", "kucuk", "orta"])
    e.add_argument("--cikti", default="out/dilmodeli")
    e.add_argument("--adim", type=int, default=500)
    e.add_argument("--batch", type=int, default=8)
    e.add_argument("--sozluk", type=int, default=2000)
    e.add_argument("--tohum", type=int, default=0)
    e.add_argument("--cihaz", default="cpu")
    e.set_defaults(fn=_egit_komutu)

    u = alt.add_parser("uret", help="Eğitilmiş modelden metin üret")
    u.add_argument("--model", required=True)
    u.add_argument("--istem", default="Merhaba")
    u.add_argument("--uzunluk", type=int, default=120)
    u.add_argument("--sicaklik", type=float, default=0.8)
    u.add_argument("--top-k", type=int, default=40)
    u.add_argument("--top-p", type=float, default=0.95)
    u.add_argument("--tohum", type=int, default=0)
    u.set_defaults(fn=_uret_komutu)

    s = alt.add_parser("istatistik", help="Tokenizer verimliliği ve morfoloji örneği")
    s.add_argument("--veri", nargs="+", required=True)
    s.add_argument("--sozluk", type=int, default=2000)
    s.add_argument("--ornek", default="")
    s.set_defaults(fn=_istatistik_komutu)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
