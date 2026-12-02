"""Komut satırından soru sor.

  cd api && python -m app.fde "Kullanmadığım izinleri seneye aktarabilir miyim?"
  cd api && python -m app.fde --rol yonetim "Depo personelinin ücret bandı nedir?"
  cd api && python -m app.fde --saglayici ollama "VPN'i nereden kurarım?"
"""

from __future__ import annotations

import argparse

from . import saglayici
from .asistan import _VARSAYILAN, varsayilan
from .katalog import ROLLER


def main() -> None:
    ap = argparse.ArgumentParser(description="Pusula Lojistik bilgi asistanı")
    ap.add_argument("soru", nargs="+")
    ap.add_argument("--rol", default="calisan", choices=list(ROLLER))
    ap.add_argument("--saglayici", help="cevrimdisi | openai | anthropic | ollama | gateway (varsayılan: .env)")
    args = ap.parse_args()

    model = saglayici.sec(args.saglayici) if args.saglayici else _VARSAYILAN
    c = varsayilan().sor(" ".join(args.soru), args.rol, saglayici=model)
    print(f"\n{c.cevap}\n")
    for k in c.kaynaklar:
        if k["atif"]:
            print(f"  [{k['no']}] {k['belge']} › {k['bolum']}  ({k['dosya']}, sürüm {k['surum']}, sahibi {k['sahip']})")
    for u in c.uyarilar:
        print(f"  ! {u}")
    print(f"\n  rol={c.rol}  güven={c.guven}  sağlayıcı={c.saglayici}  süre={c.sure_ms['toplam']} ms")


if __name__ == "__main__":
    main()
