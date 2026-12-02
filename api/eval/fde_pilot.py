"""Pilot kayıtlarından bir sonraki doğrulama setine.

  cd api && python -m eval.fde_pilot ozet                       # pilot göstergeleri
  cd api && python -m eval.fde_pilot adaylar                    # etiketlenecek sorular -> CSV
  (İK/BT CSV'de "altin" ve "beklenen" sütunlarını doldurur; cevabı belgelerde olmayanlar için "altin" boş,
   "etiket" = kapsam_disi; yetki sorusu için "etiket" = yetki ve "gizli" doldurulur)
  cd api && python -m eval.fde_degerlendir --pilot eval/sonuclar/pilot_adaylar.csv

CSV sütunları: soru, rol, sayi, neden, guven, gelen, aciklama | altin, beklenen, gizli, etiket
Dikey çizginin solu kayıttan gelir, sağı insan tarafından doldurulur. Etiketi boş satırlar sete girmez.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from app.fde import pilot

ADAY_DOSYASI = Path(__file__).parent / "sonuclar" / "pilot_adaylar.csv"
KAYIT_SUTUNLARI = ["soru", "rol", "sayi", "neden", "guven", "gelen", "aciklama"]
ETIKET_SUTUNLARI = ["altin", "beklenen", "gizli", "etiket"]
ETIKETLER = {"dogrudan", "cekim", "esanlam", "surum", "yetkili", "yetki", "kapsam_disi"}


def adaylari_yaz(hedef: Path = ADAY_DOSYASI) -> int:
    adaylar = pilot.adaylar()
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with hedef.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=KAYIT_SUTUNLARI + ETIKET_SUTUNLARI)
        yazici.writeheader()
        for a in adaylar:
            yazici.writerow({k: a.get(k, "") for k in KAYIT_SUTUNLARI} | dict.fromkeys(ETIKET_SUTUNLARI, ""))
    return len(adaylar)


def etiketli_set(yol: Path) -> list[dict]:
    """Doldurulmuş aday CSV'sini değerlendirme sorusu biçimine çevirir (fde_sorular._s ile aynı alanlar)."""
    sorular = []
    with Path(yol).open(encoding="utf-8") as f:
        for i, satir in enumerate(csv.DictReader(f), 2):
            etiket = (satir.get("etiket") or "").strip()
            if not etiket:
                continue
            if etiket not in ETIKETLER:
                raise ValueError(f"{yol}:{i}: bilinmeyen etiket '{etiket}' (geçerli: {sorted(ETIKETLER)})")
            altin = [a.strip() for a in (satir.get("altin") or "").split(";") if a.strip()] or None
            if altin and not (satir.get("beklenen") or "").strip():
                raise ValueError(f"{yol}:{i}: 'altin' dolu ama 'beklenen' boş")
            sorular.append({"soru": satir["soru"], "rol": satir.get("rol") or "calisan", "altin": altin,
                            "etiket": etiket, "beklenen": (satir.get("beklenen") or "").strip(),
                            "gizli": (satir.get("gizli") or "").strip()})
    return sorular


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=["ozet", "adaylar"])
    ap.add_argument("--cikti", type=Path, default=ADAY_DOSYASI)
    args = ap.parse_args()
    if args.komut == "ozet":
        print(json.dumps(pilot.ozet(), ensure_ascii=False, indent=2))
    else:
        n = adaylari_yaz(args.cikti)
        print(f"{n} aday soru -> {args.cikti} (altin / beklenen / etiket sütunlarını doldurun)")


if __name__ == "__main__":
    main()
