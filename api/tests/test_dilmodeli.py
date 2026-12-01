"""Sıfırdan Türkçe dil modeli testleri. Dış servis ya da indirme gerektirmez.

Torch gerektirenler importorskip ile atlanır; torch kuruluysa hepsi çalışır.
"""

from __future__ import annotations

import math

import pytest

from app.dilmodeli.morfoloji import ek_ayir, harmoni_ihlali, harmoni_uyumlu, tr_lower, tr_upper
from app.dilmodeli.tokenizer import SINIR, MorfemTokenizer

METIN = (
    "Kargo gönderildi. Kargo takip numarası müşteriye gönderilir. "
    "İade için siparişlerinizi kontrol edin. Evlerimizden çıktık, kitaplarımızı okuduk. "
    "Ödeme ve fatura bilgileri hesabınızda görünür. ISPARTA'da kargo yarın teslim edilir."
)


# ------------------------------------------------------------------ morfoloji
def test_turkce_buyuk_kucuk_harf():
    assert tr_lower("ISPARTA İSTANBUL") == "ısparta istanbul"
    assert tr_upper("ışık istanbul") == "IŞIK İSTANBUL"


def test_ek_ayirma_temel_ornekler():
    assert ek_ayir("evler") == ("ev", ["ler"])
    assert ek_ayir("evlerimizden") == ("ev", ["ler", "imiz", "den"])
    assert ek_ayir("kitaplarında") == ("kitap", ["lar", "ın", "da"])
    assert ek_ayir("okuyorum") == ("oku", ["yor", "um"])


def test_ek_ayirma_kisa_kok_ve_tek_harf():
    # Kök en az 2 harf kalmalı; tek harfli ekler yok: "masa" bölünmez.
    assert ek_ayir("masa") == ("masa", [])
    assert ek_ayir("ankara") == ("ankara", [])


def test_harmoni():
    assert harmoni_uyumlu("ev", "ler")
    assert not harmoni_uyumlu("ev", "lar")
    assert harmoni_ihlali("evlar") == 1
    assert harmoni_ihlali("evler") == 0
    assert harmoni_ihlali("kitaplar") == 0


# ------------------------------------------------------------------ tokenizer
@pytest.fixture(scope="module")
def tok() -> MorfemTokenizer:
    return MorfemTokenizer.egit([METIN * 3], hedef_boyut=400)


@pytest.mark.parametrize(
    "metin",
    [
        "İstanbul'da evlerimizden TÜRKİYE iade ettiniz, 250 TL!",
        "Kargo gönderildi.\n  Teşekkürler",
        "ISPARTA ışık Işık",
        "Çok güzel bir gün!!",
        "Emoji testi 🙂 ve Çince 你好 karakterleri",
    ],
)
def test_kayipsiz_geri_donusum(tok, metin):
    assert tok.coz(tok.kodla(metin)) == metin


def test_ek_siniri_birlestirme_yapmaz(tok):
    # Hiçbir token iki morfemi birleştirmez: sınır sembolü yalnızca ayrı token olarak durur.
    for t in tok.tokenler:
        if SINIR in t:
            assert t == SINIR
    dizi = tok._dizi("evlerimizden")
    assert dizi.count(SINIR) == 3  # ev | ler | imiz | den: 4 morfem, 3 sınır


def test_tokenizer_kayit_ve_yukleme(tok, tmp_path):
    yol = tmp_path / "tok.json"
    tok.kaydet(str(yol))
    yeni = MorfemTokenizer.yukle(str(yol))
    assert yeni.kodla(METIN) == tok.kodla(METIN)


def test_kelime_basina_token_makul(tok):
    kelimeler = METIN.split()
    tokenler = tok.kodla(METIN)
    assert len(tokenler) / len(kelimeler) < 6  # karakter düzeyi tokenizer'dan çok daha az


# ------------------------------------------------------------------ model ve optimizer
def test_ayar_dogrulama():
    from app.dilmodeli.model import Ayar

    with pytest.raises(ValueError):
        Ayar(gomme=100, bas=3)
    with pytest.raises(ValueError):
        Ayar(gomme=12, bas=4)  # baş boyutu 3: tek


def test_model_ileri_yon_ve_nedensellik():
    torch = pytest.importorskip("torch")
    from app.dilmodeli.model import Ayar, TurkceDilModeli

    torch.manual_seed(0)
    m = TurkceDilModeli(Ayar(sozluk=50, katman=2, gomme=32, bas=2, baglam=16))
    x = torch.randint(0, 50, (2, 10))
    logit, kayip = m(x, x)
    assert logit.shape == (2, 10, 50)
    assert kayip is not None and math.isfinite(float(kayip.detach()))
    # Nedensellik: gelecekteki bir token değişince önceki konumların çıktısı değişmemeli.
    x2 = x.clone()
    x2[:, -1] = (x2[:, -1] + 1) % 50
    logit2, _ = m(x2)
    assert torch.allclose(logit[:, :-1], logit2[:, :-1], atol=1e-5)


def test_softcap_sinirlar():
    torch = pytest.importorskip("torch")
    from app.dilmodeli.model import Ayar, TurkceDilModeli

    m = TurkceDilModeli(Ayar(sozluk=50, katman=1, gomme=32, bas=2, baglam=8, softcap=15.0))
    logit, _ = m(torch.randint(0, 50, (1, 8)))
    assert float(logit.detach().abs().max()) <= 15.0 + 1e-4


def test_newton_schulz_yaklasik_ortogonal():
    torch = pytest.importorskip("torch")
    from app.dilmodeli.optim import newton_schulz

    torch.manual_seed(0)
    o = newton_schulz(torch.randn(64, 128))
    s = torch.linalg.svdvals(o)
    assert 0.5 < float(s.min()) and float(s.max()) < 1.4  # tekil değerler ~1 civarında


def test_muon_adamw_ayrimi():
    pytest.importorskip("torch")
    from app.dilmodeli.model import Ayar, TurkceDilModeli
    from app.dilmodeli.optim import Muon, optimizer_kur

    m = TurkceDilModeli(Ayar(sozluk=50, katman=2, gomme=32, bas=2, baglam=8))
    adam, muon = optimizer_kur(m)
    assert all(p.ndim == 2 for p in muon.param_groups[0]["params"])
    assert isinstance(muon, Muon)
    adam_idleri = {id(p) for p in adam.param_groups[0]["params"]}
    assert id(m.gomme.weight) in adam_idleri  # gömme AdamW'de


def test_bagli_agirliklar():
    pytest.importorskip("torch")
    from app.dilmodeli.model import Ayar, TurkceDilModeli

    m = TurkceDilModeli(Ayar(sozluk=50, katman=1, gomme=32, bas=2, baglam=8))
    assert m.cikis.weight is m.gomme.weight


# ------------------------------------------------------------------ eğitim ve üretim
def test_ogrenme_carpani_program():
    from app.dilmodeli.egitim import ogrenme_carpani

    assert ogrenme_carpani(0, 1000) < 0.01  # ısınma
    assert ogrenme_carpani(500, 1000) == pytest.approx(1.0)
    assert ogrenme_carpani(1000, 1000) == pytest.approx(0.1)  # taban 0.1, sıfır değil


def test_egitim_kaybi_duser_ve_kayit_yukleme(tmp_path):
    pytest.importorskip("torch")
    import torch

    from app.dilmodeli.egitim import egit, uret, yukle
    from app.dilmodeli.model import Ayar

    veri = tmp_path / "veri"
    veri.mkdir()
    (veri / "a.md").write_text(METIN * 6, encoding="utf-8")
    cikti = tmp_path / "model"
    gecmis = egit(
        [str(veri)], str(cikti), ayar=Ayar(katman=1, gomme=32, bas=2, baglam=16),
        adim=120, parti=8, sozluk=200, tohum=0, log=lambda *_: None,
    )
    assert gecmis["dogrulama_kaybi"][-1] < gecmis["dogrulama_kaybi"][0]

    model, tok = yukle(str(cikti))
    x = torch.tensor([tok.kodla("Kargo gönderildi")[:16]])  # bağlam 16
    a, _ = model(x)
    b, _ = model(x)
    assert torch.allclose(a, b)  # değerlendirme modu deterministik
    metin = uret(model, tok, "Kargo", en_fazla=10, tohum=1)
    assert isinstance(metin, str) and metin.startswith("Kargo")


def test_morfoloji_skoru_olcumu():
    from app.dilmodeli.degerlendir import morfoloji_skoru

    assert morfoloji_skoru("evler kitaplar")["uyumsuz_oran"] == 0.0
    assert morfoloji_skoru("evlar")["uyumsuz_oran"] == 1.0
