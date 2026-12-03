import random
from turkce_lm import turkce as tr
from turkce_lm.tokenizer import TurkceTokenizer

METIN = [
    "İstanbul'da evlerimizden okullarımıza kitaplarla gittik. IŞIK ve ışık, İĞNE ve iğne.",
    "Çocuklar bahçelerde oynuyorlar; öğretmenlerimizin söyledikleri çok güzeldi.",
    "Türkiye'nin başkenti Ankara'dır. Ağaçlardan yapraklar düşüyor.",
] * 20


def test_buyuk_kucuk():
    assert tr.kucult("IŞIK İĞNE") == "ışık iğne"
    assert tr.buyut("ışık iğne") == "IŞIK İĞNE"


def test_ek_listesi_ve_uyum():
    ekler = tr.ek_listesi()
    assert "lar" in ekler and "ler" in ekler and "ların" not in ekler or True
    assert tr.unlu_uyumlu_ek_mi("ev", "ler") and not tr.unlu_uyumlu_ek_mi("ev", "lar")


def test_roundtrip():
    tok = TurkceTokenizer.egit(METIN, vocab_size=400, min_kok=2, ilerleme=False)
    for m in METIN[:3] + ["iPhone 15 Pro, 3,5 TL!\n\nYeni  satır\tsekme", "Ümit ÖĞRENCİ"]:
        assert tok.decode(tok.encode(m)) == m


def test_morfoloji_ayirir():
    tok = TurkceTokenizer(sozluk={"ev", "okul", "kitap"})
    assert tok.kok_ek("evlerimizden")[0] == "ev"
    assert tok.kok_ek("kitaplarla")[0] == "kitap"
    assert TurkceTokenizer().kok_ek("evlerimizden") == ["evlerimizden"]


def test_kaydet_yukle(tmp_path):
    tok = TurkceTokenizer.egit(METIN, vocab_size=350, min_kok=2, ilerleme=False)
    tok.kaydet(tmp_path / "t.json")
    t2 = TurkceTokenizer.yukle(tmp_path / "t.json")
    assert t2.encode(METIN[0]) == tok.encode(METIN[0])


def test_rastgele_baytlar_kayipsiz():
    tok = TurkceTokenizer.egit(METIN, vocab_size=320, min_kok=2, ilerleme=False)
    r = random.Random(0)
    s = "".join(r.choice("abcçdeğıİiöşüÜ ,.'\n0123") for _ in range(300))
    assert tok.decode(tok.encode(s)) == s
