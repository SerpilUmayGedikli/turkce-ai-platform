"""Türkçe biçimbilim: ünlü uyumu, ünsüz benzeşmesi, ünsüz yumuşaması ve ek ayrıştırma.

Neden bu modül? Türkçe sondan eklemeli bir dildir: "evlerimizden" = ev + ler + imiz + den.
Her ek, kendinden önceki sözcüğün SON ünlüsüne göre biçim değiştirir (ünlü uyumu):
    ev+ler, kitap+lar, ev+de, kitap+ta, göz+ler, okul+lar, kapı+lar.
Bu kurallar modele iki iş görür:

  1. Tokenizasyon: sözcüğü morfemlerine bölüp BPE birleştirmelerini morfem sınırında
     durdurmak (bkz. tokenizer.py). Böylece bir token sık sık tam bir ek ya da kök olur.
  2. Ölçüm ve pekiştirme: bir metindeki "uyum ihlali" (ör. "evlar", "kitaplerde") sayılır;
     bu sayı hem değerlendirmede hem GRPO ödülünde kullanılır.

Sınırlar (dürüst olmak gerekirse): kural tabanlı, sözlüksüz bir yaklaşımdır. Tüm ekler ve
ses olayları kapsanmaz; yabancı kökler ("televizyon", "saat") ve bazı fiil zamanları
yanlış çözümlenebilir. Çıktı altın standart değil, makul ölçüde doğru bir ipucudur.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

# ----------------------------------------------------------------- harfler ve sınıflar
UNLULER = "aeıioöuü"
ARKA_UNLULER = "aıou"          # kalın (arka) ünlüler
YUVARLAK_UNLULER = "oöuü"      # dudak yuvarlak ünlüler
SERT_UNSUZLER = "çfhkpsşt"     # bu ünsüzlerle biten kökte d/t eki "t" alır (ünsüz benzeşmesi)
YUMUSAYAN = {"b": "p", "c": "ç", "d": "t", "ğ": "k"}  # ünsüz yumuşaması: kitab -> kitap

# Sözlük destekli ayrıştırma için yaygın kökler (isim ve fiil). Tam bir sözlük değildir:
# amaç, ayrıştırıcının "masa" gibi bir sözcüğü "mas + a" diye bölmesini engellemek ve
# "okuyor"u "ok + uyor" yerine "oku + yor" bulmaktır.
KOK_SOZLUGU = frozenset("""
ev göz kitap okul kapı araba masa şehir kent iş güneş yol su ağaç el ad söz dil kız erkek
çocuk kadın adam gün yıl saat zaman para fiyat ürün hizmet müşteri sipariş kargo iade garanti
ödeme fatura hesap üyelik kampanya puan belge bilgi kullanıcı sistem program bilgisayar yazılım
veri model metin cümle kelime anlam sorun çözüm proje rapor toplantı öğrenci öğretmen hasta doktor
hastane üniversite ülke deniz dağ nehir orman kuş kedi köpek at inek balık elma ekmek süt peynir
çay kahve yemek oda bina pencere sokak cadde köy kasaba insan aile anne baba kardeş arkadaş
sevgi mutluluk hayat umut korku sabır akıl kalp beyin baş ayak kol yüz saç diş kulak burun
mas ağaç dost hafta ay sabah akşam gece yaz kış bahar sınav ders konu soru cevap fikir düşünce
gel git yap et bak gör al ver oku yaz bil söyle dinle konuş düşün anla öğren öğret çalış bekle
başla bitir kaldır koy tut bırak aç kapa sev iste yürü koş uç otur kalk uyu ye iç gül ağla
kullan çalıştır getir götür aranmak bulun seç değiştir kontrol incele hazırla gönder oluştur
sil kaydet yükle indir güncelle çevir anlat sor cevapla ödemek satın onayla
aynı ayrı başka yeni eski büyük küçük güzel iyi kötü doğru yanlış tek çift önemli gerekli mümkün
kendi hep ilk son orta uzun kısa sıcak soğuk hızlı yavaş ucuz pahalı temiz kirli açık kapalı
sonra önce sonrası şimdi burada orada nasıl neden
""".split())
_SESLI_KELIME = re.compile(r"^[a-zçğıöşü]+$")


def kucuk(metin: str) -> str:
    """Türkçe kurallı küçük harf. Her karakter tek karaktere eşlenir: uzunluk korunur.

    (tr_lower'dan farkı: çıktı uzunluğu her zaman girdiyle aynıdır. Morfem sınırlarının karakter
    konumları bu uzunluğa dayanır.)
    """
    out = []
    for ch in metin:
        if ch == "I":
            out.append("ı")
        elif ch == "İ":
            out.append("i")
        else:
            low = ch.lower()
            out.append(low if len(low) == 1 else ch)
    return "".join(out)


# ----------------------------------------------------------------- ek şablonları
@dataclass(frozen=True)
class Ek:
    """Bir ek şablonu.

    ogeler: (tür, değer) çiftleri:
      "harf"   sabit harf(ler)                      ("harf", "lar")
      "A"      a/e: ön/arka ünlü uyumu              "lAr" -> lar / ler
      "I"      ı/i/u/ü: ön/arka + yuvarlak uyumu    "Im"  -> ım/im/um/üm
      "D"      d/t: ünsüz benzeşmesi                "DA"  -> da/de/ta/te
      "tampon" değer yalnız ÜNLÜYLE biten kökten sonra gelir (y, n, s tamponu)
      "dusen"  I ünlüsü ÜNLÜYLE biten kökte düşer  ("oku" + "r", "gel" + "ir")
    etiket: morfem sınıfı (ÇOK, HAL, İYE, ZAM, ...)
    """

    ad: str
    ogeler: tuple
    etiket: str


def _ogeler(desen: str) -> tuple:
    """'lAr', 'y?A', 'I?m' gibi kısa bir desenden öge listesi üretir.

    Büyük harf = arketip (A, I, D). 'x?' = ünlüden sonra gelen tampon (x ∈ y,n,s).
    'I?' = ünlüden sonra düşen I. Diğer küçük harfler sabittir.
    """
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(desen):
        c = desen[i]
        isaret = i + 1 < len(desen) and desen[i + 1] == "?"
        if isaret and c in "yns":
            out.append(("tampon", c))
            i += 2
            continue
        if isaret and c == "I":
            out.append(("dusen", "I"))
            i += 2
            continue
        if c in "AID":
            out.append((c, c))
        elif c.islower():
            out.append(("harf", c))
        else:
            raise ValueError(f"Desen hatası: {desen!r} ({c!r})")
        i += 1
    return tuple(out)


# Ek envanteri. Sıra önemlidir: eşitlikte önce listelenen kazanır. Yaklaşık ve kısmi bir
# liste: Türkçenin tüm eklerini değil, sık ve ayırt edici olanları içerir.
_EK_DESENLERI = [
    # isim çekimi
    ("Cokluk", "lAr", "ÇOK"),
    ("Yonelme", "y?A", "HAL"),
    ("Belirtme", "y?I", "HAL"),
    ("Bulunma", "DA", "HAL"),
    ("Ayrilma", "DAn", "HAL"),
    ("Tamlayan", "n?In", "HAL"),
    ("Vasita", "y?lA", "HAL"),
    ("Iyelik1T", "I?m", "İYE"),
    ("Iyelik2T", "I?n", "İYE"),
    ("Iyelik3T", "s?I", "İYE"),
    ("Iyelik1C", "I?mIz", "İYE"),
    ("Iyelik2C", "I?nIz", "İYE"),
    # türetme
    ("Yapim_li", "lI", "TÜR"),
    ("Yapim_lik", "lIk", "TÜR"),
    ("Yapim_siz", "sIz", "TÜR"),
    # fiil çekimi (yaklaşık)
    ("Olumsuz", "mA", "OLU"),
    ("Gecmis", "DI", "ZAM"),
    ("Simdiki", "I?yor", "ZAM"),
    ("Gelecek", "AcAk", "ZAM"),
    ("Genis", "I?r", "ZAM"),
    ("Duyulan", "mIş", "KİP"),
    ("Mastar", "mAk", "FİİL"),
    ("Kisi1C", "I?z", "KİŞİ"),
]

EKLER: tuple[Ek, ...] = tuple(Ek(ad, _ogeler(d), e) for ad, d, e in _EK_DESENLERI)


# ----------------------------------------------------------------- yüzey biçimi üretimi
def _son_unlu(kok: str) -> str | None:
    for ch in reversed(kok):
        if ch in UNLULER:
            return ch
    return None


def _a_harfi(son: str) -> str:
    return "a" if son in ARKA_UNLULER else "e"


def _i_harfi(son: str) -> str:
    arka, yuvarlak = son in ARKA_UNLULER, son in YUVARLAK_UNLULER
    if arka:
        return "u" if yuvarlak else "ı"
    return "ü" if yuvarlak else "i"


def yuzey(kok: str, ek: Ek) -> str | None:
    """Kökün sonuna eklenecek ekin yüzey biçimini (ünlü uyumuyla) döndürür.

    Kökte ünlü yoksa None: ünlü uyumu bu durumda tanımsızdır.
    """
    son = _son_unlu(kok)
    if son is None:
        return None
    unlu_ile_biter = kok[-1] in UNLULER
    parcalar: list[str] = []
    for tur, deger in ek.ogeler:
        if tur == "harf":
            parcalar.append(deger)
        elif tur == "A":
            parcalar.append(_a_harfi(son))
        elif tur == "I":
            parcalar.append(_i_harfi(son))
        elif tur == "D":
            parcalar.append("t" if kok[-1] in SERT_UNSUZLER else "d")
        elif tur == "tampon" and unlu_ile_biter:
            parcalar.append(deger)
        elif tur == "dusen" and not unlu_ile_biter:
            parcalar.append(_i_harfi(son))
    return "".join(parcalar)


def _iskelet(ek: Ek) -> re.Pattern:
    """Ekin ünlü/ünsüz değişkenlerini kapsayan, tam eşleşen düzenli ifade."""
    parca = []
    for tur, deger in ek.ogeler:
        if tur == "harf":
            parca.append(re.escape(deger))
        elif tur == "A":
            parca.append("[ae]")
        elif tur == "I":
            parca.append("[ıiuü]")
        elif tur == "D":
            parca.append("[dt]")
        elif tur == "tampon":
            parca.append(f"{re.escape(deger)}?")
        elif tur == "dusen":
            parca.append("[ıiuü]?")
    return re.compile("".join(parca) + r"\Z")


_ISKELETLER = [(ek, _iskelet(ek)) for ek in EKLER]


def _unsuz_geri_al(kok: str, ek: Ek) -> str:
    """Ünlüyle başlayan ek geldiyse, yumuşamış son ünsüzü asıl haline döndürür: kitab -> kitap."""
    if kok and kok[-1] in YUMUSAYAN and ek.ogeler and ek.ogeler[0][0] in ("A", "I", "dusen"):
        return kok[:-1] + YUMUSAYAN[kok[-1]]
    return kok


# ----------------------------------------------------------------- ayrıştırma
def _adaylar(gecerli: str):
    """Sondan ek adayları: (kök, ek, tam_eşleşme_mi, iskelet_uyuyor_mu). Kısa→uzun değil, uzun→kısa
    sırayla taranır (en uzun ek önce). Yalnızca kökte ünlü olan adaylar dikkate alınır."""
    for k in range(2, len(gecerli)):
        kok, ek_metni = gecerli[:k], gecerli[k:]
        if _son_unlu(kok) is None:
            continue
        iskelet_uyan = [ek for ek, desen in _ISKELETLER if desen.match(ek_metni)]
        if not iskelet_uyan:
            continue
        tam = [ek for ek in iskelet_uyan if yuzey(kok, ek) == ek_metni]
        yield kok, ek_metni, (tam[0] if tam else None), bool(iskelet_uyan)


def _en_iyi_aday(gecerli: str, uyum_modu: bool):
    """Adaylar arasından seçim. Öncelik: (1) sözlük kökü + tam eşleşme, (2) tam eşleşme,
    (3) [yalnız uyum_modu] sözlük kökü + yalnız iskelet eşleşmesi (ihlal kanıtı)."""
    adaylar = list(_adaylar(gecerli))
    for kok, ek_metni, ek, _ in adaylar:
        if ek is not None and kok in KOK_SOZLUGU:
            return kok, ek_metni, ek, False
    for kok, ek_metni, ek, _ in adaylar:
        if ek is not None:
            return kok, ek_metni, ek, False
    if uyum_modu:
        for kok, ek_metni, ek, iskelet in adaylar:
            if iskelet and kok in KOK_SOZLUGU:
                return kok, ek_metni, None, True
    return None


def bol(sozcuk: str) -> list[tuple[str, str]]:
    """Sözcüğü [(parça, etiket), ...] listesine böler; ilk parça KÖK'tür.

    Sondan ek soyma: her adımda en iyi adayı seçer (sözlük kökü > en uzun tam eşleşme),
    kök sözlükteyse durur, en fazla 4 ek soyar. Parçaların toplamı sözcüğe eşittir (kayıpsız).
    """
    kelime = kucuk(sozcuk)
    if not _SESLI_KELIME.match(kelime):
        return [(sozcuk, "KÖK")]
    ekler: list[tuple[str, str]] = []
    gecerli = kelime
    for _ in range(4):
        if gecerli in KOK_SOZLUGU:
            break
        secim = _en_iyi_aday(gecerli, uyum_modu=False)
        if secim is None:
            break
        kok, ek_metni, ek, _ = secim
        ekler.insert(0, (ek_metni, ek.etiket))
        gecerli = _unsuz_geri_al(kok, ek)
    # Orijinal harf büyüklüğünü korumak için kesim uzunluklarıyla dilimle (uzunluk aynı).
    parcalar: list[tuple[str, str]] = []
    konum = len(gecerli)
    parcalar.append((sozcuk[:konum], "KÖK"))
    for ek_metni, etiket in ekler:
        parcalar.append((sozcuk[konum : konum + len(ek_metni)], etiket))
        konum += len(ek_metni)
    return parcalar


@lru_cache(maxsize=200_000)
def bol_onbellekli(sozcuk: str) -> tuple[tuple[str, str], ...]:
    return tuple(bol(sozcuk))


def morfem_sinirlari(sozcuk: str) -> set[int]:
    """Sözcük içinde morfem sınırlarının karakter konumları (0 ve sözcük sonu hariç)."""
    sinirlar, konum = set(), 0
    for parca, _ in bol_onbellekli(sozcuk)[:-1]:
        konum += len(parca)
        sinirlar.add(konum)
    return sinirlar


# ----------------------------------------------------------------- uyum ihlali
def sozcuk_uyum(sozcuk: str) -> tuple[int, int]:
    """(ihlal, ek_adayı) döndürür.

    Sözcüğü sondan, bol() ile aynı seçimle soyar. Bir adım:
      - tam eşleşen (ünlüleri uyumlu) ek seçilirse temiz kabul edilir;
      - sözlük kökü üstünde yalnız ünsüz iskeleti uyan ek varsa ihlal sayılır
        ("evlar": ev + lar; "kitaplerde": kitap + ler + de) ve soyulup devam edilir.
    ek_adayı: en az bir ek adayı bulunduysa 1, yoksa 0.
    """
    kelime = kucuk(sozcuk)
    if not _SESLI_KELIME.match(kelime):
        return 0, 0
    ihlal = aday = 0
    gecerli = kelime
    for _ in range(4):
        if gecerli in KOK_SOZLUGU:
            break
        secim = _en_iyi_aday(gecerli, uyum_modu=True)
        if secim is None:
            break
        kok, ek_metni, ek, ihlal_mi = secim
        aday += 1
        if ihlal_mi:
            ihlal += 1
            gecerli = kok
        else:
            gecerli = _unsuz_geri_al(kok, ek)
    return ihlal, aday


def metin_uyum(metin: str) -> tuple[int, int]:
    """(toplam ihlal, ek_adayı olan toplam sözcük) — ödül ve ölçüm için."""
    ihlal = aday = 0
    for s in re.findall(r"[^\W\d_]+", metin):
        if len(s) < 4:
            continue
        i, a = sozcuk_uyum(s)
        ihlal += i
        aday += a
    return ihlal, aday


def uyum_odulu(metin: str) -> float:
    """[0, 1] ödülü: 1 = ek adayı sözcüklerde ünlü uyumu hatası yok. GRPO'da ödül olarak kullanılır."""
    ihlal, aday = metin_uyum(metin)
    if aday == 0:
        return 1.0
    return max(0.0, 1.0 - ihlal / aday)


# ----------------------------------------------------------------- üretim kısıtı yardımcıları
def ek_unlu_sinifi(ek_metni: str) -> str | None:
    """Ek metninin ilk ünlüsünün sınıfı: 'A' (a/e), 'I' (ı/i/u/ü) veya None."""
    for ch in ek_metni:
        if ch in "ae":
            return "A"
        if ch in "ıiuü":
            return "I"
    return None


def beklenen_unlu(kok: str, sinif: str) -> str | None:
    """Verilen kökte, ekin sınıfına göre uyum gereği hangi ünlünün gelmesi gerektiği."""
    son = _son_unlu(kok)
    if son is None:
        return None
    return _a_harfi(son) if sinif == "A" else _i_harfi(son)


@lru_cache(maxsize=1)
def ek_yuzey_kumesi() -> frozenset[str]:
    """Tüm eklerin tüm harmonik varyantlarının yüzey kümesi (ör. lar, ler, ın, ü, da, te, ...).

    Üretimde bir token bu kümedeyse "ek adayı" sayılır ve ünlü uyumuna göre cezalandırılabilir.
    """
    kume: set[str] = set()
    for ek in EKLER:
        for a in "ae":
            for i in "ıiuü":
                for d in "dt":
                    yap = []
                    for tur, deger in ek.ogeler:
                        if tur == "harf":
                            yap.append(deger)
                        elif tur == "A":
                            yap.append(a)
                        elif tur == "I" or tur == "dusen":
                            yap.append(i)
                        elif tur == "D":
                            yap.append(d)
                        elif tur == "tampon":
                            yap.append(deger)
                    kume.add("".join(yap))
    return frozenset(s for s in kume if s and s.isalpha())
