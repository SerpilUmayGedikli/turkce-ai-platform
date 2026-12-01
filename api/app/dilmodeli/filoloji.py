"""Türkçenin filolojik kuralları: harf dönüşümü, ünlü uyumu, ek seçimi, morfem parçalama.

Bu modül model eğitmeden çalışır (sadece saf Python). Üç amacı var:

1. Model çıktısını ölçmek: bir kelimenin ünlü uyumuna uyup uymadığını, bir ekin doğru
   biçimini (ler/lar, da/de/ta/te, ı/i/u/ü...) bilmek.
2. Tokenizer'a morfem sınırı vermek: kelimeyi kök + ek parçalarına ayırmak.
3. Veri üretmek ve ödül hesaplamak: "kitap + (y)I -> kitabı" gibi doğrulanabilir
   görevler için tek doğru cevabı üretmek (GRPO ödülü burada kullanılır).

Ek kalıpları arşifonem notasyonuyla yazılır (Türkçe dilbilgisi kitaplarında olduğu gibi):

    A  : a/e          (ünlü uyumu: son ünlü kalın ise a, ince ise e)
    I  : ı/i/u/ü      (dört yönlü uyum: ünlü kalınlığı + düzlük)
    D  : d/t          (ünsüz uyumu: gövde sert ünsüzle bitiyorsa t, değilse d)
    (y), (n), (s)     : tampon ünsüz, yalnızca gövde ünlüyle bitiyorsa eklenir
    (I)               : tampon ünlü, yalnızca gövde ünsüzle bitiyorsa eklenir

Örnek: ev + lAr = evler, kitap + (y)I = kitabı (sert ünsüz yumuşaması), ev + (I)m = evim.

Sınırlar (bilerek açık bırakıldı):
- Ünlü düşmesi (burun -> burnu, alın -> alnı) yok.
- Sert ünsüz yumuşaması için istisna listesi küçük (saat -> saati gibi).
- Ödünç kelimelerde uyum bozuk çıkar; `uyumlu_mu` bunu doğru olarak işaretler (ödünç kelime
  uyumsuzdur), ama model bunu öğrenmek zorunda değildir.
- Morfem parçalama sözlüksüzdür: "masa" gibi kelimeleri "mas + a" diye bölebilir. Tokenizer
  için bu bir sorun değildir (parçalar kayıpsız birleşir), ama dilbilgisel analiz değildir.
"""

from __future__ import annotations

import re
from functools import lru_cache

UNLULER = "aeıioöuü"
ARKA_UNLULER = frozenset("aıou")
YUVARLAK_UNLULER = frozenset("oöuü")
SERT_UNSUZLER = frozenset("fstkçşhp")
YUMUSAYAN_UNSUZLER = {"p": "b", "ç": "c", "t": "d", "k": "ğ"}
# Sert ünsüz yumuşamaz: son ünsüzü sert olsa da ünsüz yumuşamayan kelimeler (kısa ya da ödünç)
YUMUSAMAYANLAR = frozenset({"saat", "hat", "fakat", "ret", "rapor", "set"})
TURKCE_HARF = "a-zA-ZçğıöşüÇĞİÖŞÜâîû"

# Harf dönüşümü

def kucuk(metin: str) -> str:
    """Türkçe küçük harf: I -> ı, İ -> i. Python'un varsayılanı 'I'yi 'i' yapar (yanlış)."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def buyuk(metin: str) -> str:
    """Türkçe büyük harf: i -> İ, ı -> I."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


# Ünlü uyumu

def son_unlu(govde: str) -> str | None:
    for harf in reversed(govde):
        if harf in UNLULER:
            return harf
    return None


def unlu_sayisi(kelime: str) -> int:
    return sum(1 for h in kelime if h in UNLULER)


def uyumlu_mu(kelime: str) -> bool:
    """Kelimedeki ünlüler aynı kalınlıkta mı (2'li, kalın/ince uyumu).

    Düzlük uyumu (ı/i/u/ü) burada kontrol edilmez; yalnızca kalınlık. Ödünç kelimeler
    (televizyon, otomobil) genelde False döner ve bu doğrudur.
    """
    kelime = kucuk(kelime)
    unluler = [h for h in kelime if h in UNLULER]
    if len(unluler) <= 1:
        return True
    arka = {h in ARKA_UNLULER for h in unluler}
    return len(arka) == 1


def _tampon_ekle(govde: str, tampon: str) -> str:
    """(y), (n), (s): gövde ünlüyle bitiyorsa. (I): gövde ünsüzle bitiyorsa."""
    son = govde[-1] if govde else ""
    if tampon == "I":
        if son and son not in UNLULER:
            return govde + _dort_yonlu(son_unlu(govde) or "e")
        return govde
    if son in UNLULER:
        return govde + tampon
    return govde


def _dort_yonlu(son_unlu_harfi: str) -> str:
    """Dört yönlü uyum: kalınlık + düzlük. ı/i/u/ü."""
    arka = son_unlu_harfi in ARKA_UNLULER
    yuvarlak = son_unlu_harfi in YUVARLAK_UNLULER
    if arka:
        return "u" if yuvarlak else "ı"
    return "ü" if yuvarlak else "i"


_KALIP_RE = re.compile(r"^\(([a-zıöüçğşI])\)")


def ek_uygula(govde: str, kalip: str) -> str:
    """Gövdeye ek kalıbını uygular ve tam kelimeyi döndürür.

    >>> ek_uygula("ev", "lAr"), ek_uygula("kitap", "(y)I"), ek_uygula("okul", "DA")
    ('evler', 'kitabı', 'okulda')
    """
    m = _KALIP_RE.match(kalip)
    if m:
        tampon = m.group(1)
        kalip = kalip[m.end():]
        govde_t = _tampon_ekle(govde, tampon)
        tampon_eklendi = govde_t != govde
        govde = govde_t
    else:
        tampon_eklendi = False

    # Sert ünsüz yumuşaması: ünlüyle başlayan ek gelirse ve gövde çok heceliyse (kitap -> kitabı).
    # Tampon eklendiyse (gövde ünlüyle bitiyor) yumuşama olmaz.
    unlu_ekle = bool(kalip) and (kalip[0] in "AI" or kalip[0] in UNLULER)
    if not tampon_eklendi and unlu_ekle:
        son = govde[-1:]
        if son in YUMUSAYAN_UNSUZLER and unlu_sayisi(govde) >= 2 and govde not in YUMUSAMAYANLAR:
            govde = govde[:-1] + YUMUSAYAN_UNSUZLER[son]

    v = son_unlu(govde) or "e"
    son_harf = govde[-1:]
    cikti = []
    for ch in kalip:
        if ch == "A":
            cikti.append("a" if v in ARKA_UNLULER else "e")
        elif ch == "I":
            cikti.append(_dort_yonlu(v))
        elif ch == "D":
            cikti.append("t" if son_harf in SERT_UNSUZLER else "d")
        else:
            cikti.append(ch)
    return govde + "".join(cikti)


# Morfem parçalama: sondan ek soyma

# Sıra önemli: uzun kalıplar önce denenir.
EKLER = (
    "(I)mIz", "(I)nIz", "lAr", "DIr", "(s)I", "(y)lA", "(I)m", "(I)n", "(y)A", "(y)I",
    "(n)In", "DAn", "DA", "(y)ken",
)


@lru_cache(maxsize=100_000)
def parcala(kelime: str, en_fazla: int = 4) -> tuple[str, ...]:
    """Kelimeyi morfem parçalarına böler. Birleşimi her zaman kelimenin kendisidir (kayıpsız).

    Algoritma: sondan, en uzun ek adayından başlayarak soyar (kısa ek "a" yerine "da" bulunsun
    diye). Bir ek, gövdeye ek kalıbı uygulandığında kelimenin kendisi çıkıyorsa kabul edilir.
    Gövde en az 2 harf ve bir ünlü içermelidir.
    """
    kalan = kelime
    kalan_k = kucuk(kelime)
    ekler: list[str] = []
    for _ in range(en_fazla):
        bulundu = False
        for k in range(min(5, len(kalan_k) - 2), 0, -1):  # en uzun ek önce
            govde_k = kalan_k[:-k]
            if unlu_sayisi(govde_k) == 0:
                continue
            if any(ek_uygula(govde_k, kalip) == kalan_k for kalip in EKLER):
                ekler.append(kalan[-k:])
                kalan, kalan_k = kalan[:-k], kalan_k[:-k]
                bulundu = True
                break
        if not bulundu:
            break
    return tuple([kalan] + list(reversed(ekler)))


def sinirlar(kelime: str) -> list[int]:
    """Morfem sınırlarının karakter konumları (ilk parça başlangıcı hariç)."""
    konum, sonuc = 0, []
    for parca in parcala(kelime)[:-1]:
        konum += len(parca)
        sonuc.append(konum)
    return sonuc


def kelimeleri_ayir(metin: str) -> list[str]:
    """Türkçe harf dizilerini çıkarır (rakam ve noktalama hariç)."""
    return re.findall(f"[{TURKCE_HARF}]+", metin)
