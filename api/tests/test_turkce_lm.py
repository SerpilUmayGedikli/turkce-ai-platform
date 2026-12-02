import sys, os, glob
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import pytest
pytest.importorskip("torch"); pytest.importorskip("tokenizers")
from turkce_lm.morfoloji import tr_kucuk, tr_buyuk, MorfolojikBolucu, SINIR
from turkce_lm.tokenizer import egit


def test_tr_harf():
    assert tr_kucuk("İSTANBUL ISIK") == "istanbul ısık" and tr_buyuk("ışık iş") == "IŞIK İŞ"


def test_bolucu_kayipsiz_ve_uyumlu():
    b = MorfolojikBolucu()
    for m in ["Evlerimizden gelen çocuklar", "İstanbul'da kitaplarımızdaki"]:
        assert b.sil(b.parcala(m)) == m
    assert b.parcala_sozcuk("kitaplarımızdaki")[0].startswith("kitap")


def test_tokenizer_kayipsiz():
    metin = ["Siparişlerinizden kargonuzun iadeler güzel evlerimizden çocuklara"] * 30
    t = egit(metin, vocab_boyutu=400)
    s = "İstanbul'da siparişlerinizden İSTANBUL ışık"
    assert t.coz(t.kodla(s)) == s
