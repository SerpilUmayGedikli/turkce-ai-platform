"""Pilot kaydı: her cevap ve her kullanıcı oyu, sonraki doğrulama setinin hammaddesi.

Değerlendirme setleri aynı kişi tarafından yazıldı; gerçek çalışan soruları daha dağınık olur. Pilotun
asıl çıktısı bu yüzden bir veri setidir:

  /sor          -> her cevap bir kayıt numarasıyla kayda düşer (maskeli soru, rol, karar, güven, kaynaklar)
  /geri-bildirim-> kullanıcı 👍 / 👎 verir (isteğe bağlı açıklama da maskelenir)
  eval/fde_pilot.py adaylar -> cevaplanamayan, olumsuz oy alan ve "kontrol gerekli" sorular bir CSV'ye
                               dökülür; İK/BT doğru bölümü ve beklenen bilgiyi doldurur; dolu satırlar
                               bir sonraki doğrulama seti olur (python -m eval.fde_degerlendir --pilot ...).

KVKK: soru ve açıklama kayda MASKELİ yazılır; gerçek değerler hiçbir yerde saklanmaz. Kayıt dosyaları
`FDE_KAYIT_DIZINI` (varsayılan api/data/fde_kayit/, .gitignore'da) altında günlük JSONL'dir.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..kvkk import Maskeleyici
from .asistan import Cevap


def kayit_dizini() -> Path:
    return Path(os.getenv("FDE_KAYIT_DIZINI") or Path(__file__).resolve().parents[2] / "data" / "fde_kayit")


def _yaz(tur: str, veri: dict[str, Any]) -> None:
    simdi = datetime.now(timezone.utc)
    dizin = kayit_dizini()
    dizin.mkdir(parents=True, exist_ok=True)
    with (dizin / f"{simdi:%Y-%m-%d}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"tur": tur, "zaman": simdi.isoformat(timespec="seconds"), **veri},
                           ensure_ascii=False) + "\n")


def cevap_kaydet(c: Cevap) -> str:
    kayit_no = uuid.uuid4().hex[:12]
    _yaz("cevap", {
        "kayit_no": kayit_no, "soru": c.soru_maskeli, "rol": c.rol, "cevaplandi": c.cevaplandi,
        "guven": c.guven, "kontrol_gerekli": c.kontrol_gerekli, "saglayici": c.saglayici,
        "kaynaklar": [k["kimlik"] for k in c.kaynaklar if k["atif"]],
        "ilk_aday": c.iz[0]["kimlik"] if c.iz else None, "sure_ms": c.sure_ms.get("toplam"),
    })
    return kayit_no


def oy_kaydet(kayit_no: str, oy: str, aciklama: str = "") -> bool:
    """oy: iyi | kotu. Kayıt numarası bilinmiyorsa False."""
    if oy not in ("iyi", "kotu"):
        raise ValueError("oy 'iyi' ya da 'kotu' olmalı")
    if kayit_no not in {k["kayit_no"] for k in kayitlar("cevap")}:
        return False
    _yaz("oy", {"kayit_no": kayit_no, "oy": oy, "aciklama": Maskeleyici().maskele(aciklama)[:500]})
    return True


def kayitlar(tur: str | None = None) -> list[dict[str, Any]]:
    dizin = kayit_dizini()
    if not dizin.exists():
        return []
    satirlar = [json.loads(s) for yol in sorted(dizin.glob("*.jsonl"))
                for s in yol.read_text(encoding="utf-8").splitlines() if s.strip()]
    return [s for s in satirlar if tur is None or s["tur"] == tur]


def ozet() -> dict[str, Any]:
    cevaplar, oylar = kayitlar("cevap"), kayitlar("oy")
    son_oy = {o["kayit_no"]: o["oy"] for o in oylar}  # aynı kayda birden çok oy: sonuncusu geçerli
    n = len(cevaplar) or 1
    cevaplanan = [c for c in cevaplar if c["cevaplandi"]]
    return {
        "soru": len(cevaplar),
        "cevaplanan_oran": round(len(cevaplanan) / n, 3),
        "kontrol_gerekli_oran": round(sum(c["kontrol_gerekli"] for c in cevaplar) / n, 3),
        "oy": len(son_oy),
        "olumsuz_oy_oran": round(sum(v == "kotu" for v in son_oy.values()) / (len(son_oy) or 1), 3),
        "rol": {r: sum(c["rol"] == r for c in cevaplar) for r in sorted({c["rol"] for c in cevaplar})},
    }


def adaylar() -> list[dict[str, Any]]:
    """Etiketlenmeye aday sorular: cevaplanamayan, olumsuz oy alan ya da 'kontrol gerekli' işaretli.
    Aynı soru (rol dahil) bir kez listelenir; en sık sorulan önce."""
    oy = {o["kayit_no"]: o for o in kayitlar("oy")}
    gruplar: dict[tuple[str, str], dict[str, Any]] = {}
    for c in kayitlar("cevap"):
        nedenler = ([] if c["cevaplandi"] else ["cevaplanamadi"]) + \
                   (["kontrol_gerekli"] if c["kontrol_gerekli"] else []) + \
                   (["olumsuz_oy"] if oy.get(c["kayit_no"], {}).get("oy") == "kotu" else [])
        if not nedenler:
            continue
        g = gruplar.setdefault((c["soru"], c["rol"]), {
            "soru": c["soru"], "rol": c["rol"], "sayi": 0, "neden": set(), "guven": c["guven"],
            "gelen": (c["kaynaklar"] or [c["ilk_aday"]])[0], "aciklama": "",
        })
        g["sayi"] += 1
        g["neden"] |= set(nedenler)
        g["aciklama"] = oy.get(c["kayit_no"], {}).get("aciklama") or g["aciklama"]
    return sorted(({**g, "neden": ",".join(sorted(g["neden"]))} for g in gruplar.values()),
                  key=lambda g: -g["sayi"])
