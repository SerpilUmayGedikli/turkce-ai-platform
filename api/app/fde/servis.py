"""Pusula Lojistik bilgi asistanı: HTTP servisi.

Çalıştır:  cd api && uvicorn app.fde.servis:app --port 8200
Docker  :  docker compose up -d --build fde      -> http://localhost:8200/docs

Rol neden istek gövdesinde değil de başlıkta? Gerçek kurulumda kullanıcı kimliğini servis değil,
önündeki SSO vekil sunucusu (ör. oauth2-proxy + Entra ID grupları) doğrular ve rolü bir başlığa
yazar; servis yalnızca o başlığa güvenir. Bu demoda başlığı istemci gönderir: kimlik doğrulaması
YOKTUR, servis şirket ağı dışına bu hâliyle açılmamalıdır (bkz. fde-vakasi/03-canliya-gecis.md).
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import pilot
from .asistan import sozluk, varsayilan
from .katalog import ROLLER, katalog, yukle

logging.basicConfig(level=logging.INFO, format="%(message)s")

app = FastAPI(
    title="Pusula Lojistik Bilgi Asistanı",
    description="İK, BT ve operasyon belgelerinden kaynaklı cevap veren kurumsal RAG servisi (FDE vakası)",
    version="1.0.0",
)


class SoruIstegi(BaseModel):
    soru: str = Field(..., min_length=2, max_length=1000, examples=["Yarım gün izin kullanabiliyor muyuz?"])


def _rol(x_rol: str | None) -> str:
    rol = (x_rol or "calisan").lower()
    if rol not in ROLLER:
        raise HTTPException(status_code=403, detail=f"Tanımsız rol. Geçerli roller: {', '.join(ROLLER)}")
    return rol


class OyIstegi(BaseModel):
    kayit_no: str = Field(..., min_length=6, max_length=32)
    oy: Literal["iyi", "kotu"]
    aciklama: str = Field("", max_length=500)


@app.post("/sor")
def sor(istek: SoruIstegi, x_rol: str | None = Header(None, description="SSO vekilinin yazdığı rol")) -> dict[str, Any]:
    cevap = varsayilan().sor(istek.soru, _rol(x_rol))
    return {**sozluk(cevap), "kayit_no": pilot.cevap_kaydet(cevap)}


@app.post("/geri-bildirim")
def geri_bildirim(istek: OyIstegi) -> dict[str, str]:
    """Kullanıcının bir cevaba 👍 (iyi) / 👎 (kotu) oyu. Açıklama maskelenerek kaydedilir."""
    if not pilot.oy_kaydet(istek.kayit_no, istek.oy, istek.aciklama):
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    return {"durum": "kaydedildi"}


@app.get("/pilot-ozet")
def pilot_ozet(x_rol: str | None = Header(None)) -> dict[str, Any]:
    """Pilot göstergeleri (soru sayısı, cevaplanma, olumsuz oy oranı). Yalnızca yönetim."""
    if _rol(x_rol) != "yonetim":
        raise HTTPException(status_code=403, detail="Pilot özeti yalnızca yönetim rolüne açık")
    return pilot.ozet()


@app.get("/belgeler")
def belgeler(x_rol: str | None = Header(None)) -> list[dict[str, Any]]:
    """Rolün görebildiği, yürürlükteki belgeler (kaynak listesi)."""
    rol = _rol(x_rol)
    return [{k: b[k] for k in ("dosya", "baslik", "surum", "sahip")}
            for b in katalog().values() if b["durum"] == "yururlukte" and b["erisim"] in ROLLER[rol]]


@app.get("/alim-raporu")
def alim_raporu(x_rol: str | None = Header(None)) -> dict[str, Any]:
    """Dizine ne girdi, ne girmedi (arşiv, katalog dışı, eksik dosya). Yalnızca yönetim: kısıtlı
    belgelerin adları da listede ve bir belgenin varlığı da bilgidir."""
    if _rol(x_rol) != "yonetim":
        raise HTTPException(status_code=403, detail="Alım raporu yalnızca yönetim rolüne açık")
    return yukle()[1].ozet()


@app.get("/saglik")
def saglik() -> dict[str, Any]:
    asistan = varsayilan()
    return {"durum": "ok", "parca": len(asistan.parcalar), "embedding": asistan.gomucu is not None}
