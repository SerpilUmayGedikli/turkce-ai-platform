"""Veri hazırlama: temizleme, Türkçe kalite filtresi, MinHash ile yakın-kopya ayıklama.

Yöntemler (web ölçekli veri hazırlama çalışmalarından, ör. FineWeb ve Dolma, uyarlanmıştır):
  1. Unicode NFC normalizasyonu ve denetim karakterlerinin temizliği.
  2. Türkçe kalite sinyalleri: Türkçe harf oranı, durak kelime oranı, satır ve n-gram tekrarı.
     Türkçe olmayan (ya da bozuk, tekrarlı) sayfalar elenir.
  3. MinHash + LSH ile yakın-kopya ayıklama: karakter 5-gram kümeleri üzerinde imza, bant
     eşleşmesiyle aday bulma. Eğitim verisinde tekrar, modelin ezberlemesini ve değerlendirme
     sızıntısını artırır.

Her eşik bir varsayımdır; ayarlanabilir ve gerekçesi yanındadır.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from .morfoloji import kucuk

# Türkçeye özgü harfler; bir metinde Türkçe harf oranı, Türkçe olup olmadığının kabaca ölçüsüdür.
_TR_HARF = set("abcçdefgğhıijklmnoöprsştuüvyzâîû")
_DURAK = frozenset("""
ve bir bu da de ile için ama ya ki mi mı mu mü o şu ne çok daha gibi kadar sonra hem en
olarak olan olup oldu değil var yok ben sen biz siz onlar bunu şunu bana sana ona
""".split())
_HARF = re.compile(r"[^\W\d_]")
_KELIME = re.compile(r"[^\W\d_]+")
_DENETIM = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​‌‍﻿]")
_BOSLUK = re.compile(r"[ \t ]+")


def temizle(metin: str) -> str:
    """Unicode normalizasyonu, denetim karakterlerini at, aşırı boşlukları sadeleştir."""
    metin = unicodedata.normalize("NFC", metin)
    metin = _DENETIM.sub("", metin)
    metin = _BOSLUK.sub(" ", metin)
    metin = re.sub(r"\n{3,}", "\n\n", metin)
    return metin.strip()


@dataclass
class KaliteRaporu:
    harf: int = 0
    turkce_harf: int = 0
    kelime: int = 0
    durak: int = 0
    satir: int = 0
    benzersiz_satir: int = 0
    en_sik_bigram_orani: float = 0.0
    gecti: bool = False
    neden: list[str] = field(default_factory=list)


def kalite(metin: str, min_turkce_harf: float = 0.97, min_durak: float = 0.02,
           max_tekrar_satir: float = 0.3, max_bigram: float = 0.2, min_kelime: int = 30) -> KaliteRaporu:
    """Türkçe kalite sinyallerini ölçer ve eşiklere göre karar verir."""
    r = KaliteRaporu()
    kucuk_metin = kucuk(metin)
    harfler = _HARF.findall(kucuk_metin)
    r.harf = len(harfler)
    r.turkce_harf = sum(1 for h in harfler if h in _TR_HARF)
    kelimeler = _KELIME.findall(kucuk_metin)
    r.kelime = len(kelimeler)
    r.durak = sum(1 for k in kelimeler if k in _DURAK)
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    r.satir = len(satirlar)
    r.benzersiz_satir = len(set(satirlar))
    bigramlar = list(zip(kelimeler, kelimeler[1:]))
    if bigramlar:
        sayim: dict = {}
        for b in bigramlar:
            sayim[b] = sayim.get(b, 0) + 1
        r.en_sik_bigram_orani = max(sayim.values()) / len(bigramlar)

    if r.kelime < min_kelime:
        r.neden.append("kısa")
    if r.harf and r.turkce_harf / r.harf < min_turkce_harf:
        r.neden.append("türkçe_harf_az")
    if r.kelime and r.durak / r.kelime < min_durak:
        r.neden.append("durak_kelime_az")
    if r.satir and 1 - r.benzersiz_satir / r.satir > max_tekrar_satir:
        r.neden.append("satır_tekrarı")
    if r.en_sik_bigram_orani > max_bigram:
        r.neden.append("bigram_tekrarı")
    r.gecti = not r.neden
    return r


# ----------------------------------------------------------------- MinHash / LSH
_ASAL = 2_147_483_647  # Mersenne asalı
_BANT, _SATIR = 16, 4  # 16 bant x 4 satır = 64 karma; eşik ≈ 0.5 Jaccard


def _parmaklar(n: int, tohum: int = 1234) -> list[tuple[int, int]]:
    rng = random.Random(tohum)
    return [(rng.randrange(1, _ASAL), rng.randrange(0, _ASAL)) for _ in range(n)]


_PARMAK = _parmaklar(_BANT * _SATIR)


def _gomlekler(metin: str, n: int = 5) -> set[int]:
    temiz = " ".join(kucuk(metin).split())
    if len(temiz) < n:
        return {zlib.crc32(temiz.encode("utf-8"))}
    return {zlib.crc32(temiz[i : i + n].encode("utf-8")) for i in range(len(temiz) - n + 1)}


def minhash_imza(metin: str) -> list[int]:
    gomlekler = _gomlekler(metin)
    return [min(((a * h + b) % _ASAL) for h in gomlekler) if gomlekler else 0 for a, b in _PARMAK]


def yakin_kopyalari_ayikla(metinler: list[str], esik: float = 0.5) -> list[int]:
    """Yakın-kopya olmayan belge indekslerini döndürür (ilk görülen tutulur).

    Adaylar LSH bantlarıyla bulunur; sonra gerçek Jaccard tahmini (imza eşleşme oranı) ölçülür.
    """
    imzalar = [minhash_imza(m) for m in metinler]
    bant_tablo: list[dict] = [dict() for _ in range(_BANT)]
    tutulan: list[int] = []
    for i, imza in enumerate(imzalar):
        kopya = False
        adaylar: set[int] = set()
        for b in range(_BANT):
            anahtar = tuple(imza[b * _SATIR : (b + 1) * _SATIR])
            adaylar.update(bant_tablo[b].get(anahtar, ()))
        for j in adaylar:
            oran = sum(x == y for x, y in zip(imza, imzalar[j])) / len(imza)
            if oran >= esik:
                kopya = True
                break
        if not kopya:
            tutulan.append(i)
        for b in range(_BANT):
            anahtar = tuple(imza[b * _SATIR : (b + 1) * _SATIR])
            bant_tablo[b].setdefault(anahtar, []).append(i)
    return tutulan


# ----------------------------------------------------------------- toplu hazırlık
def hazirla(metinler: list[str], kalite_esigi: bool = True, kopya_ayikla: bool = True) -> tuple[list[str], dict]:
    """Temizle -> kalite filtresi -> yakın-kopya ayıklama. (temiz_metinler, istatistik) döndürür."""
    istatistik = {"girdi": len(metinler), "kalite_elenen": 0, "kopya_elenen": 0}
    temiz = []
    for m in metinler:
        m = temizle(m)
        if not m:
            istatistik["kalite_elenen"] += 1
            continue
        if kalite_esigi and not kalite(m).gecti:
            istatistik["kalite_elenen"] += 1
            continue
        temiz.append(m)
    if kopya_ayikla and temiz:
        tutulan = yakin_kopyalari_ayikla(temiz)
        istatistik["kopya_elenen"] = len(temiz) - len(tutulan)
        temiz = [temiz[i] for i in tutulan]
    istatistik["cikti"] = len(temiz)
    return temiz, istatistik


def dosyalari_oku(yollar: list[str | Path]) -> list[str]:
    """.txt ve .md dosyalarını belge (bir dosya = bir belge) olarak okur."""
    metinler = []
    for y in yollar:
        y = Path(y)
        if y.is_dir():
            metinler += dosyalari_oku(sorted(p for p in y.rglob("*") if p.suffix in (".txt", ".md")))
        elif y.suffix in (".txt", ".md"):
            metinler.append(y.read_text(encoding="utf-8"))
    return metinler


def sft_orneklerini_oku(yol: str | Path) -> list[dict]:
    """JSONL: her satır {"soru": "...", "cevap": "..."} (isteğe bağlı "dusunce": "...")."""
    ornekler = []
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if satir:
            ornek = json.loads(satir)
            if "soru" in ornek and "cevap" in ornek:
                ornekler.append(ornek)
    return ornekler
