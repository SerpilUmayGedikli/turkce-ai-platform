"""Türkçe biçimbilim: ünlü uyumu, ünsüz benzeşmesi ve sezgisel ek ayrıştırma.

Bu bir sonlu durum çözümleyicisi (ör. Oflazer 1994) değildir. Amaç üç şeydir:
  1. Ekleri ünlü uyumu ve ünsüz kurallarına göre gerçekleştirmek (ev -> evler, kitap -> kitaplar,
     kitap + ı -> kitabı).
  2. Bir kelimeyi kök + ek dizisine bölmek. Bölme KAYIPSIZDIR: morfemlerin birleşimi kelimenin
     kendisidir. Tokenizer bu özelliğe dayanır.
  3. Uymayan kelimeleri (çoğu yabancı kelime) bozmadan tek parça bırakmak.

Üretimde daha kapsamlı bir çözümleyici gerekirse (ör. zemberek-nlp, Apache-2.0) aynı
`analiz_et` arayüzünün arkasına takılabilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .turkce import INCE_UNLULER, KALIN_UNLULER, SESLILER, kucuk_harf

# Ünsüz benzeşmesi (sert -> yumuşak): kitap + ı -> kitabı. Ters eşleme sözlük biçimini verir.
SERT_UNSUZLER = frozenset("çfhkpsşt")
YUMUSAK_TERS = {"b": "p", "c": "ç", "d": "t", "ğ": "k"}

# Ünlü uyumu tabloları: son gövde ünlüsüne göre ek ünlüsü.
_YUKSEK_UNLU = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}
_DUZ_UNLU = {"a": "a", "ı": "a", "o": "a", "u": "a", "e": "e", "i": "e", "ö": "e", "ü": "e"}

# Ek desenleri (arşifonem gösterimi):
#   A = a/e (düz geniş ünlü, ünlü uyumu)    I = ı/i/u/ü (dar ünlü, ünlü uyumu)
#   D = d/t (ünsüz uyumu: sert ünsüzden sonra t)
#   @x = x tamponu: gövde ünlüyle bitiyorsa eklenir (kapı+y+ı, elma+n+ın)
#   %  = ünlü düşmesi: gövde ünlüyle bitiyorsa baştaki I düşer (oku+yor)
EKLER: tuple[tuple[str, str], ...] = (
    ("COGUL", "lAr"),
    ("IYELIK_1T", "Im"),
    ("IYELIK_2T", "In"),
    ("IYELIK_3T", "@sI"),
    ("IYELIK_1C", "ImIz"),
    ("IYELIK_2C", "InIz"),
    ("IYELIK_3C", "lArI"),
    ("BELIRTME", "@yI"),
    ("YONELME", "@yA"),
    ("BULUNMA", "DA"),
    ("AYRILMA", "DAn"),
    ("TAMLAMA", "@nIn"),
    ("VASITA", "@ylA"),
    ("OLUMSUZLUK", "mA"),
    ("SIMDIKI_ZAMAN", "%Iyor"),
    ("GECMIS_ZAMAN", "DI"),
    ("GELECEK_ZAMAN", "@yAcAk"),
    ("GENIS_ZAMAN_I", "IR"),
    ("GENIS_ZAMAN_A", "AR"),
    ("DOLAYLI_ANLATIM", "mIş"),
    ("SART", "sA"),
    ("MASDAR", "mAk"),
    ("SORU", "mI"),
)

MAKS_EK_UZUNLUGU = 7
MAKS_EK_SAYISI = 4

# Sözlük dışı kelimelerde ayrıştırmayı tercih etmek için küçük çekirdek kök listesi.
# Gerçek kullanımda TDK kök sözlüğü ile değiştirilmelidir (analiz_et(..., sozluk=...)).
VARSAYILAN_KOK_SOZLUGU: frozenset[str] = frozenset(
    {
        "ev", "kitap", "okul", "göz", "el", "su", "gel", "git", "yap", "oku", "yaz",
        "gör", "bil", "al", "ver", "dur", "otur", "konuş", "çalış", "öğren", "gözlük",
        "ağaç", "elma", "kapı", "masa", "araba", "şehir", "dil", "insan", "çocuk",
        "dağ", "oda", "yol", "iş", "kız", "adam", "kadın", "dost", "kent", "sokak",
    }
)


def ek_gerceklestir(desen: str, govde: str) -> str | None:
    """Bir ek deseninin verilen gövdeye bağlandığında aldığı yüzey biçimini döndürür."""
    if not govde:
        return None
    sesli = None
    for ch in reversed(govde):
        if ch in SESLILER:
            sesli = ch
            break
    if sesli is None:
        return None
    unlu_sonu = govde[-1] in SESLILER

    d = desen
    if d.startswith("%"):
        d = d[1:]
        if unlu_sonu and d[:1] == "I":
            d = d[1:]

    cikti: list[str] = []
    i = 0
    while i < len(d):
        ch = d[i]
        if ch == "@":  # tampon ünsüz: yalnızca ünlüyle biten gövdeye
            if unlu_sonu:
                cikti.append(d[i + 1])
            i += 2
            continue
        if ch == "A":
            cikti.append(_DUZ_UNLU[sesli])
        elif ch == "I":
            cikti.append(_YUKSEK_UNLU[sesli])
        elif ch == "D":
            cikti.append("t" if govde[-1] in SERT_UNSUZLER else "d")
        else:
            cikti.append(ch)
        i += 1
    return "".join(cikti)


def _kok_bicimi(govde: str, ekler: tuple[tuple[str, str], ...]) -> str:
    """Yüzey gövdesinden sözlük biçimine: ilk ek ünlüyle başlıyorsa b/c/d/ğ -> p/ç/t/k."""
    if ekler and ekler[0][1][:1] in SESLILER and govde and govde[-1] in YUMUSAK_TERS:
        return govde[:-1] + YUMUSAK_TERS[govde[-1]]
    return govde


@lru_cache(maxsize=200_000)
def _ayrisimlar(kelime: str, derinlik: int) -> tuple[tuple[str, tuple[tuple[str, str], ...]], ...]:
    """(gövde_yüzeyi, ((ek_etiketi, ek_yüzeyi), ...)) adaylarını soldan sağa sıralı döndürür."""
    sonuc: list[tuple[str, tuple[tuple[str, str], ...]]] = [(kelime, ())]
    if derinlik <= 0:
        return tuple(sonuc)

    for etiket, desen in EKLER:
        for k in range(1, min(MAKS_EK_UZUNLUGU, len(kelime) - 2) + 1):
            govde = kelime[:-k]
            ek = kelime[-k:]
            kok_adaylari = [govde]
            # Ünsüz benzeşmesi: kitab+ı'da gövde kitap'tır.
            if ek[:1] in SESLILER and govde[-1] in YUMUSAK_TERS:
                kok_adaylari.append(govde[:-1] + YUMUSAK_TERS[govde[-1]])
            for kok in kok_adaylari:
                if ek_gerceklestir(desen, kok) == ek:
                    for g, ekler in _ayrisimlar(govde, derinlik - 1):
                        sonuc.append((g, ekler + ((etiket, ek),)))
                    break
    return tuple(sonuc)


@dataclass(frozen=True)
class Analiz:
    kelime: str
    kok: str
    morfemler: tuple[str, ...]  # kök + ek yüzey biçimleri; "".join(morfemler) == kelime
    etiketler: tuple[str, ...]  # her ek için ad (COGUL, BULUNMA, ...)
    puan: float

    @property
    def ek_sayisi(self) -> int:
        return len(self.etiketler)


def analiz_et(kelime: str, sozluk: frozenset[str] | None = None) -> Analiz:
    """Kelimeyi kök ve eklerine ayırır. Sayı/noktalama ve bulunamayan biçimler tek parça kalır."""
    k = kucuk_harf(kelime)
    if not k or not k.isalpha():
        return Analiz(kelime, kelime, (kelime,), (), 0.0)

    soz = VARSAYILAN_KOK_SOZLUGU if sozluk is None else sozluk
    en_iyi: tuple[float, str, str, tuple[tuple[str, str], ...]] | None = None
    for govde, ekler in _ayrisimlar(k, MAKS_EK_SAYISI):
        kok_c = _kok_bicimi(govde, ekler)
        # Her ek, ünlü uyumu ve ünsüz kurallarını geçmiş bir kanıttır: ödüllendirilir.
        # Sözlükteki kök en önemlisi (sözlük sorgusu geri çevrilmiş kök ile yapılır);
        # uzunluk yalnızca eşitlik bozar. Tek harflik ek (ör. 'i' in geliyor) çoğu zaman yanlış bölmedir: ceza.
        tek_harf = sum(1 for _, e in ekler if len(e) == 1)
        puan = (4.0 if kok_c in soz else 0.0) + 1.5 * len(ekler) + 0.2 * len(govde) - 2.0 * tek_harf
        if en_iyi is None or puan > en_iyi[0]:
            en_iyi = (puan, govde, kok_c, ekler)

    assert en_iyi is not None
    puan, govde, kok, ekler = en_iyi

    morfemler = (govde,) + tuple(ek for _, ek in ekler)
    etiketler = tuple(etiket for etiket, _ in ekler)
    return Analiz(kelime=k, kok=kok, morfemler=morfemler, etiketler=etiketler, puan=puan)


def unlu_uyumu_var_mi(kelime: str) -> bool:
    """Kelimedeki ünlüler aynı sıradan mı (hepsi kalın ya da hepsi ince)? Yerli kelimelerde beklenir.

    Yabancı kelimelerde (ör. 'saat' yerli değil, 'kitap' yerli) sonuç 'uymuyor' olabilir;
    bu bir ipucudur, kesin karar değildir. Yuvarlaklık uyumu kontrol edilmez.
    """
    k = kucuk_harf(kelime)
    unluler = [c for c in k if c in SESLILER]
    if not unluler:
        return True
    kalin = any(c in KALIN_UNLULER for c in unluler)
    ince = any(c in INCE_UNLULER for c in unluler)
    return not (kalin and ince)


def hece_sayisi(kelime: str) -> int:
    """Türkçede hece sayısı ünlü sayısına eşittir."""
    return sum(1 for c in kucuk_harf(kelime) if c in SESLILER)
