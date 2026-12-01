"""Doğrulanabilir Türkçe görevler: kök + ek -> tek doğru yüzey biçimi.

GRPO gibi pekiştirmeli öğrenme için ödül, modelin cevabını bir kurala göre kontrol edebilmelidir
(RLVR: doğrulanabilir ödüller). Burada ödül bir sözlüğe değil, `filoloji.ek_uygula` kuralına
dayanır: "kitap + belirtme (y)I" tek bir doğru cevap üretir ("kitabı"). Bu sayede ödül
tamamen yereldir, ücretsizdir ve insan etiketi gerektirmez.
"""

from __future__ import annotations

from .filoloji import ek_uygula

# (ad, ek kalıbı). Kalıplar filoloji.py'deki arşifonem notasyonunu kullanır.
EK_GOREVLERI = (
    ("çoğul", "lAr"),
    ("belirtme", "(y)I"),
    ("yönelme", "(y)A"),
    ("bulunma", "DA"),
    ("ayrılma", "DAn"),
    ("tamlayan", "(n)In"),
    ("iyelik 1. tekil", "(I)m"),
    ("iyelik 3. tekil", "(s)I"),
)

ORNEK_KOKLER = (
    "ev", "kitap", "göz", "okul", "gül", "ağaç", "çocuk", "kapı", "araba", "masa",
    "deniz", "şehir", "öğrenci", "kalem", "yol", "su", "tren", "dil", "sokak", "kent",
)


# Daha geniş kök listesi (ezber değil, genelleme ölçümü için). Kelimeler yaygın Türkçe sözcüklerdir;
# ünlü uyumu ve sert ünsüz yumuşaması (kitap/kitabı, ağaç/ağacı) gibi kuralları kapsar.
GENIS_KOKLER = ORNEK_KOKLER + (
    "dağ", "yıl", "gün", "el", "kız", "oğlan", "kuş", "balık", "ırmak", "bahçe",
    "kitapçı", "mektup", "defter", "çanta", "yemek", "çorba", "elma", "ekmek", "süt", "sınıf",
    "köy", "kır", "bulut", "yağmur", "rüzgar", "güneş", "ay", "yüz", "saç", "dal",
    "kapak", "pencere", "duvar", "oda", "koltuk", "masa", "kenar", "rakip", "dağıtım", "sürücü",
    "işçi", "doktor", "hemşire", "pilot", "bilgisayar", "telefon", "internet", "program", "resim", "şarkı",
)
TEST_KOKLERI_GENIS = GENIS_KOKLER[-12:]
EGITIM_KOKLERI_GENIS = tuple(k for k in GENIS_KOKLER if k not in TEST_KOKLERI_GENIS)

# Eğitim ve test kökleri AYRI. Test kökleri hiçbir eğitim aşamasında görülmez; ölçüm yalnızca
# modelin ekleri genelleyip genelleyemediğini gösterir (ezberi değil).
EGITIM_KOKLERI = ORNEK_KOKLER[:14]
TEST_KOKLERI = ORNEK_KOKLER[14:]


def gorev_olustur(kok: str, ad: str, kalip: str) -> dict:
    beklenen = ek_uygula(kok, kalip)
    return {
        "istem": f"Kök: {kok}\nEk: {ad}\nBiçim:",
        "cevap": beklenen,
        "kok": kok,
        "ek": ad,
    }


def gorev_listesi(kokler: tuple[str, ...] = ORNEK_KOKLER) -> list[dict]:
    return [gorev_olustur(k, ad, kalip) for k in kokler for ad, kalip in EK_GOREVLERI]


def odul(uretilen: str, beklenen: str) -> float:
    """1.0: ilk satır beklenen biçimle aynıysa. Aksi halde 0.0.

    Yalnızca tam eşleşme ödüllendirilir: kısmi ödül, modelin kısa ve yanlış ekler üretmesini
    teşvik edebilir. İlk satır alınır, çünkü model yeni satırdan sonra konuşmaya devam edebilir.
    """
    ilk = uretilen.strip().split("\n", 1)[0].strip().rstrip(".").lower()
    return 1.0 if ilk == beklenen.lower() else 0.0
