"""Müşteri belgelerini okur: dört biçim, bir katalog, iki kural (sürüm ve yetki).

Gerçek bir müşteride belgeler tek biçimde gelmez. Pusula Lojistik dışa aktarımında:
  .md   : wiki sayfaları ("## Başlık" bölümleri)                -> mevcut app.rag.parcala
  .txt  : eski Word belgelerinden kopyalanmış düz metin            -> boş satırla ayrılmış paragraflar;
          ilk satırı kısa ve noktasız olan paragrafın ilk satırı başlıktır
  .html : bilgi bankası sayfaları (menü, betik, alt bilgi gürültüsüyle) -> <h2> bölümleri, tablo satırları
  .csv  : destek sistemi SSS dışa aktarımı                           -> her satır bir parça (soru = başlık)

İki kural, dizine almadan ÖNCE uygulanır (aramadan sonra değil):
  sürüm : katalogda "arsiv" olan ya da katalogda hiç olmayan dosyalar dizine girmez. Eski izin
          politikası ve onaysız toplantı notu, güncel kurala aykırı cevap üretmesin.
  yetki : her parça belgesinin erişim düzeyini taşır; her rol yalnızca görebildiği parçalarla
          kurulmuş bir dizinde arama yapar. Kısıtlı metin modele hiç gitmez.

"naif" mod bu iki kuralı kapatır (klasördeki her dosya, herkese açık): değerlendirmede iki kuralın
ne kazandırdığını göstermek için var, üretimde kullanılmaz.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from ..rag.belgeler import Parca, parcala

MUSTERI_KLASORU = Path(__file__).resolve().parents[2] / "data" / "fde" / "pusula"
DESTEKLENEN = (".md", ".txt", ".html", ".csv")

# rol -> görebildiği erişim düzeyleri
ROLLER: dict[str, frozenset[str]] = {
    "calisan": frozenset({"herkes"}),
    "ik": frozenset({"herkes", "ik"}),
    "yonetim": frozenset({"herkes", "ik", "yonetim"}),
}
UZUN_PARCA = 160  # kelime; daha uzun bölümler cümle sınırından bölünür


@dataclass(frozen=True)
class KParca(Parca):
    """Kurumsal parça: arama motorunun Parca'sı + kaynak bilgisi."""

    kaynak: str = ""            # müşteri klasöründeki dosya yolu
    surum: str = ""
    durum: str = "yururlukte"   # yururlukte | arsiv | katalog_disi
    erisim: str = "herkes"
    sahip: str = ""


# ---------------------------------------------------------------- biçim okuyucuları
def _txt_bolumler(icerik: str) -> list[tuple[str, str]]:
    bolumler = []
    for i, paragraf in enumerate(re.split(r"\n\s*\n", icerik.strip()), 1):
        satirlar = [s.strip() for s in paragraf.splitlines() if s.strip()]
        if not satirlar:
            continue
        if len(satirlar) > 1 and len(satirlar[0]) < 60 and not satirlar[0].endswith("."):
            bolumler.append((satirlar[0], " ".join(satirlar[1:])))
        else:
            bolumler.append((f"Paragraf {i}", " ".join(satirlar)))
    return bolumler


class _HtmlOkuyucu(HTMLParser):
    """<h1> belge adı, <h2> bölüm; p/li/td metni bölüme eklenir. script/style/nav/footer atlanır."""

    ATLA = {"script", "style", "nav", "footer", "head"}

    def __init__(self) -> None:
        super().__init__()
        self.baslik, self.bolumler = "", []
        self._etiket, self._atla, self._satir = None, 0, []

    def handle_starttag(self, tag, attrs):
        if tag in self.ATLA:
            self._atla += 1
        elif tag in ("h1", "h2"):
            self._etiket = tag
            if tag == "h2":
                self.bolumler.append(["", []])
        elif tag == "tr":
            self._satir = []

    def handle_endtag(self, tag):
        if tag in self.ATLA:
            self._atla -= 1
        elif tag in ("h1", "h2"):
            self._etiket = None
        elif tag == "tr" and self.bolumler and self._satir:
            # Tablo satırı tek cümle olur: "İstanbul, Ankara, İzmir: 3.500 TL"
            self.bolumler[-1][1].append(": ".join(self._satir) + ".")

    def handle_data(self, data):
        metin = " ".join(data.split())
        if self._atla or not metin:
            return
        if self._etiket == "h1":
            self.baslik += metin
        elif self._etiket == "h2":
            self.bolumler[-1][0] += metin
        elif self.lasttag in ("td", "th"):
            self._satir.append(metin)
        elif self.bolumler:  # ilk <h2>'den önceki metin (breadcrumb, "son düzenleyen") alınmaz
            self.bolumler[-1][1].append(metin)


def _html_bolumler(icerik: str) -> list[tuple[str, str]]:
    okuyucu = _HtmlOkuyucu()
    okuyucu.feed(icerik)
    return [(b, " ".join(m)) for b, m in okuyucu.bolumler if b and m]


def _csv_bolumler(icerik: str) -> list[tuple[str, str, str]]:
    satirlar = csv.DictReader(io.StringIO(icerik))
    # Kimlik = kayıt numarası (soru metni düzeltilse de kimlik ve değerlendirme seti bozulmaz),
    # başlık = soru (aramada eşleşsin), metin = cevap
    return [(r["id"], r["soru"].strip(), r["cevap"].strip()) for r in satirlar if r.get("cevap")]


def _bol(metin: str, sinir: int = UZUN_PARCA) -> list[str]:
    """Uzun metni cümle sınırından, yaklaşık `sinir` kelimelik parçalara böler."""
    if len(metin.split()) <= sinir:
        return [metin]
    parcalar, simdiki = [], []
    for cumle in re.split(r"(?<=[.!?])\s+", metin):
        if simdiki and len(" ".join(simdiki + [cumle]).split()) > sinir:
            parcalar.append(" ".join(simdiki))
            simdiki = []
        simdiki.append(cumle)
    return parcalar + [" ".join(simdiki)] if simdiki else parcalar


def bolumler(yol: Path) -> list[tuple[str, str, str]]:
    """(anahtar, başlık, metin) üçlüleri. Anahtar parça kimliğine girer; çoğu biçimde başlıkla aynıdır."""
    icerik = yol.read_text(encoding="utf-8")
    if yol.suffix == ".csv":
        return _csv_bolumler(icerik)
    if yol.suffix == ".md":
        ciftler = [(p.baslik, p.metin) for p in parcala(yol.stem, icerik)]
    elif yol.suffix == ".txt":
        ciftler = _txt_bolumler(icerik)
    elif yol.suffix == ".html":
        ciftler = _html_bolumler(icerik)
    else:
        raise ValueError(f"Desteklenmeyen biçim: {yol.suffix}")
    return [(b, b, m) for b, m in ciftler]


# ---------------------------------------------------------------- katalog ve dizin
@dataclass
class AlimRaporu:
    """Dizine ne girdi, ne girmedi, neden. Müşteriye ilk hafta gösterilen tablo budur."""

    alinan: list[str] = field(default_factory=list)
    arsiv: list[str] = field(default_factory=list)
    katalog_disi: list[str] = field(default_factory=list)
    eksik: list[str] = field(default_factory=list)  # katalogda var, klasörde yok
    parca_sayisi: int = 0

    def ozet(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


def katalog(klasor: Path = MUSTERI_KLASORU) -> dict[str, dict]:
    veri = json.loads((klasor / "katalog.json").read_text(encoding="utf-8"))
    return {b["dosya"]: b for b in veri["belgeler"]}


def yukle(klasor: Path = MUSTERI_KLASORU, mod: str = "kurumsal") -> tuple[list[KParca], AlimRaporu]:
    """Tüm parçaları erişim bilgisiyle döner. mod: kurumsal | naif"""
    if mod not in ("kurumsal", "naif"):
        raise ValueError(f"Bilinmeyen mod: {mod}")
    kat, rapor, parcalar = katalog(klasor), AlimRaporu(), []
    dosyalar = sorted(p for p in klasor.rglob("*") if p.suffix in DESTEKLENEN)
    rapor.eksik = sorted(set(kat) - {d.relative_to(klasor).as_posix() for d in dosyalar})

    for yol in dosyalar:
        goreli = yol.relative_to(klasor).as_posix()
        bilgi = kat.get(goreli)
        if bilgi is None:
            rapor.katalog_disi.append(goreli)
            if mod == "kurumsal":
                continue
            bilgi = {"baslik": yol.stem, "durum": "katalog_disi", "erisim": "herkes"}
        elif bilgi["durum"] == "arsiv":
            rapor.arsiv.append(goreli)
            if mod == "kurumsal":
                continue
        rapor.alinan.append(goreli)
        kok = goreli.rsplit(".", 1)[0]
        for anahtar, baslik, metin in bolumler(yol):
            parcalar_ = _bol(metin)
            for i, parca_metin in enumerate(parcalar_, 1):
                ek = f" ({i})" if len(parcalar_) > 1 else ""
                parcalar.append(KParca(
                    kimlik=f"{kok}::{anahtar}{ek}", belge=bilgi["baslik"], baslik=baslik + ek,
                    metin=parca_metin, kaynak=goreli, surum=bilgi.get("surum", ""),
                    durum=bilgi["durum"], sahip=bilgi.get("sahip", ""),
                    erisim="herkes" if mod == "naif" else bilgi["erisim"],
                ))
    rapor.parca_sayisi = len(parcalar)
    return parcalar, rapor


def gorunur(parcalar: list[KParca], rol: str) -> list[KParca]:
    if rol not in ROLLER:
        raise ValueError(f"Bilinmeyen rol: {rol}. Geçerli roller: {', '.join(ROLLER)}")
    return [p for p in parcalar if p.erisim in ROLLER[rol]]
