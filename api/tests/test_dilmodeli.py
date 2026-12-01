"""Türkçe dil modeli testleri.

Saf Python testleri (filoloji, tokenizer) torch gerektirmez. Model, optimizer ve hizalama
testleri torch varsa çalışır, yoksa atlanır. Hiçbir dış API veya model indirilmez.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from app.dilmodeli.filoloji import buyuk, ek_uygula, kucuk, parcala, sinirlar, son_unlu, uyumlu_mu
from app.dilmodeli.gorev import EGITIM_KOKLERI_GENIS, TEST_KOKLERI_GENIS, gorev_listesi, gorev_olustur, odul
from app.dilmodeli.tokenizer import MorfBPE, on_isleme

DERLEM = """
Kargonuz üç gün içinde teslim edilir. İadelerinizi kutusuna koyup kargo şubesine götürün.
Ödeme ve fatura bilgilerinizi hesabınızdan görebilirsiniz; ısrarcı olmayın.
Müşterilerimizin şikâyetleri, kitaplarımızdan ve evlerimizden uzakta çözülür.
"""


# ---------------------------------------------------------------- filoloji (torch gerekmez)

def test_turkce_buyuk_kucuk_harf():
    assert kucuk("ISPARTA İSTANBUL") == "ısparta istanbul"
    assert buyuk("ısparta istanbul") == "ISPARTA İSTANBUL"
    assert kucuk(buyuk("ığüşöç")) == "ığüşöç"


@pytest.mark.parametrize(
    "govde, kalip, beklenen",
    [
        ("ev", "lAr", "evler"),
        ("göz", "lAr", "gözler"),
        ("at", "lAr", "atlar"),
        ("kitap", "(y)I", "kitabı"),  # sert ünsüz yumuşaması
        ("gül", "(y)I", "gülü"),  # dört yönlü uyum: ü
        ("ok", "(y)I", "oku"),  # yuvarlak arka ünlü: u
        ("çocuk", "(y)I", "çocuğu"),  # k -> ğ
        ("okul", "DA", "okulda"),
        ("kitap", "DA", "kitapta"),  # p sert ünsüz: t
        ("ağaç", "DA", "ağaçta"),
        ("araba", "(n)In", "arabanın"),  # ünlüyle bitince n tamponu
        ("ev", "(n)In", "evin"),
        ("ev", "(I)m", "evim"),  # ünsüzle bitince ı/i tamponu
        ("kapı", "(y)A", "kapıya"),
        ("ev", "DAn", "evden"),
        ("araba", "(s)I", "arabası"),
        ("ev", "(I)mIz", "evimiz"),
        ("kitap", "DIr", "kitaptır"),
    ],
)
def test_ek_uygulama_kurallari(govde, kalip, beklenen):
    assert ek_uygula(govde, kalip) == beklenen


def test_son_unlu_ve_uyum():
    assert son_unlu("kitap") == "a"
    assert son_unlu("bk") is None
    assert uyumlu_mu("okullarda")  # hepsi arka ünlü
    assert uyumlu_mu("evlerimizden")  # hepsi ön ünlü
    assert not uyumlu_mu("kitap")  # i ve a karışık: Arapça kökenli, yüzeyde uyumsuz
    assert not uyumlu_mu("kitapler")  # a ve e karışık
    assert not uyumlu_mu("televizyon")  # ödünç kelime: uyumsuz


def test_parcalama_kayipsiz_ve_beklenen_sinirlar():
    kelimeler = ["evlerimizden", "kitaplarda", "arabanın", "gözlerimiz", "Ankara'dan", "masa", "x", ""]
    for k in kelimeler:
        assert "".join(parcala(k)) == k, k
    assert parcala("evlerimizden") == ("ev", "ler", "imiz", "den")
    assert parcala("kitaplarda") == ("kitap", "lar", "da")
    assert sinirlar("kitaplarda") == [5, 8]


def test_parcalama_bilinen_sinirlamayi_belgeler():
    # Sözlüksüz soyma: "masa" -> "mas + a" gibi yanlış bölünmeler olabilir. Kayıpsız kalması
    # yeterlidir (tokenizer için), dilbilgisel doğruluk garanti edilmez.
    assert "".join(parcala("masa")) == "masa"


# ---------------------------------------------------------------- tokenizer (torch gerekmez)

@pytest.fixture(scope="module")
def morf_tok():
    return MorfBPE(morfolojik=True).egit([DERLEM], hedef_boyut=600)


@pytest.fixture(scope="module")
def duz_tok():
    return MorfBPE(morfolojik=False).egit([DERLEM], hedef_boyut=600)


@pytest.mark.parametrize(
    "metin",
    [
        "Kargonuz 3 gün içinde teslim edilir; iadelerinizi kutuya koyun!",
        "İstanbul’da ısrarcıyız. ığüşöç IĞÜŞÖÇ",
        "satır bir\nsatır iki\tsekme  çift boşluk ",
        "emoji 😀 ve Çince 中文 karışık",
        "",
    ],
)
def test_tokenizer_kayipsiz(morf_tok, duz_tok, metin):
    for t in (morf_tok, duz_tok):
        assert t.coz(t.kodla(metin)) == metin


def test_morfem_sinirlari_asilmaz(morf_tok):
    # Kodlama parça parça yapılır: metnin tokenları parçaların tokenlarının birleşimidir.
    metin = "evlerimizden kitaplarda okuyorduk"
    parcali = []
    for p in on_isleme(metin, morfolojik=True):
        parcali.extend(morf_tok.kodla(p))
    assert parcali == morf_tok.kodla(metin)


def test_ozel_isaretler_cikmaz(morf_tok):
    ozel = morf_tok.ozel["<|eos|>"]
    assert ozel not in morf_tok.kodla("merhaba dünya")
    assert morf_tok.coz([ozel, *morf_tok.kodla("merhaba")]) == "merhaba"


def test_tokenizer_kaydet_yukle(tmp_path: Path, morf_tok):
    yol = tmp_path / "tok.json"
    morf_tok.kaydet(yol)
    yeni = MorfBPE.yukle(yol)
    metin = "Müşterilerimizin şikâyetleri çözülür."
    assert yeni.kodla(metin) == morf_tok.kodla(metin)
    assert yeni.boyut == morf_tok.boyut


def test_tokenizer_deterministik():
    a = MorfBPE().egit([DERLEM], hedef_boyut=400)
    b = MorfBPE().egit([DERLEM], hedef_boyut=400)
    assert a.birlestirmeler == b.birlestirmeler


def test_dogurganlik_olculebilir(morf_tok, duz_tok):
    # Küçük derlemde morfeme kısıtı token sayısını artırabilir; burada yalnızca ölçümün
    # çalıştığını ve sonucun sonlu olduğunu doğrularız (karşılaştırma sonucu rapor edilir).
    for t in (morf_tok, duz_tok):
        d = t.dogurganlik([DERLEM])
        assert math.isfinite(d) and d > 0


def test_hedef_boyut_kontrolu():
    with pytest.raises(ValueError):
        MorfBPE().egit([DERLEM], hedef_boyut=100)


# ---------------------------------------------------------------- görevler ve ödül (torch yok)

def test_gorev_cevabi_kurala_gore():
    g = gorev_olustur("kitap", "belirtme", "(y)I")
    assert g["cevap"] == "kitabı"
    assert "kitap" in g["istem"]


def test_egitim_ve_test_kokleri_ayri():
    assert set(EGITIM_KOKLERI_GENIS).isdisjoint(TEST_KOKLERI_GENIS)
    assert len(gorev_listesi(TEST_KOKLERI_GENIS)) == 8 * len(TEST_KOKLERI_GENIS)


def test_odul_tam_eslesme():
    assert odul("kitabı", "kitabı") == 1.0
    assert odul("  Kitabı.\nsonra konuşur", "kitabı") == 1.0
    assert odul("kitaba", "kitabı") == 0.0
    assert odul("kitabı yanlış", "kitabı") == 0.0


# ---------------------------------------------------------------- torch gerektirenler

torch = pytest.importorskip("torch", reason="torch kurulu değilse model testleri atlanır")


def _kucuk_ayar(sozluk: int = 300):
    from app.dilmodeli.model import Ayarlar

    return Ayarlar(sozluk=sozluk, baglam=64, katman=2, boyut=64, sorgu_basi=4, kv_basi=2)


def test_model_ileri_yonlu_ve_nedensel():
    from app.dilmodeli.model import TurkceDilModeli

    torch.manual_seed(0)
    m = TurkceDilModeli(_kucuk_ayar())
    x = torch.randint(0, 300, (2, 10))
    logit, _ = m(x)
    assert logit.shape == (2, 10, 300)
    x2 = x.clone()
    x2[:, -1] = (x2[:, -1] + 7) % 300  # son tokeni değiştir
    logit2, _ = m(x2)
    # nedensel dikkat: son konum dışındaki tahminler değişmemeli
    assert torch.allclose(logit[:, :-1], logit2[:, :-1], atol=1e-5)


def test_model_kayip_ve_maske():
    from app.dilmodeli.model import TurkceDilModeli

    torch.manual_seed(0)
    m = TurkceDilModeli(_kucuk_ayar())
    x = torch.randint(0, 300, (2, 8))
    y = x.clone()
    y[:, :4] = -100  # istem kısmı kayıp dışı
    _, kayip = m(x, y)
    assert torch.isfinite(kayip)


def test_rope_norm_korur():
    from app.dilmodeli.model import rope_hazirla, rope_uygula

    cos, sin = rope_hazirla(16, 8, 10000.0)
    x = torch.randn(1, 2, 16, 8)
    y = rope_uygula(x, cos, sin)
    assert torch.allclose(x.norm(dim=-1), y.norm(dim=-1), atol=1e-4)


def test_gqa_ve_bag_boyutu_dogrulamasi():
    from app.dilmodeli.model import Ayarlar

    with pytest.raises(ValueError):
        Ayarlar(boyut=64, sorgu_basi=4, kv_basi=3)
    with pytest.raises(ValueError):
        Ayarlar(boyut=60, sorgu_basi=4)


def test_uret_durdurma_ve_uzunluk():
    from app.dilmodeli.model import TurkceDilModeli

    torch.manual_seed(0)
    m = TurkceDilModeli(_kucuk_ayar())
    idx = torch.randint(0, 300, (3, 5))
    cikti = m.uret(idx, en_fazla_yeni=6, sicaklik=0.0, durdur_id=299)
    assert cikti.shape[0] == 3 and 5 <= cikti.shape[1] <= 11


def test_newton_schulz_tekil_degerleri_dengeler():
    from app.dilmodeli.optim import newton_schulz

    torch.manual_seed(0)
    g = torch.randn(32, 16)
    o = newton_schulz(g)
    s = torch.linalg.svdvals(o)
    # Muon'un beşinci dereceden NS katsayılarıyla tekil değerler yaklaşık [0.7, 1.3] aralığına gelir
    assert float(s.min()) > 0.5 and float(s.max()) < 1.5


def test_lr_takvimi():
    from app.dilmodeli.optim import lr_carpani

    assert lr_carpani(0, 100) < lr_carpani(4, 100) <= 1.0
    assert lr_carpani(99, 100) == pytest.approx(0.1, abs=0.02)  # min_oran'a iner
    assert max(lr_carpani(a, 100) for a in range(100)) <= 1.0 + 1e-9


def test_hibrit_optimizer_gomme_adam_ile():
    from app.dilmodeli.model import TurkceDilModeli
    from app.dilmodeli.optim import hibrit_optimizer

    m = TurkceDilModeli(_kucuk_ayar())
    muon, adam = hibrit_optimizer(m)
    muon_parametreleri = [p for g in muon.param_groups for p in g["params"]]
    assert all(p is not m.gomme.weight for p in muon_parametreleri)  # gömme AdamW'de
    assert all(p.ndim == 2 for p in muon_parametreleri)  # Muon yalnızca matrislerde


def test_egitim_kaybi_duser():
    from app.dilmodeli.egitim import egit
    from app.dilmodeli.model import TurkceDilModeli

    tekrar = torch.tensor([5, 6, 7, 8, 9, 10] * 40)
    m = TurkceDilModeli(_kucuk_ayar(sozluk=20))
    gecmis = egit(m, tekrar, adim=60, batch=4, lr_adam=3e-3, log=lambda *_: None)
    assert sum(gecmis[-10:]) / 10 < sum(gecmis[:10]) / 10 - 0.5


def test_model_kayit_yukleme(tmp_path: Path):
    from app.dilmodeli.egitim import kaydet, yukle
    from app.dilmodeli.model import TurkceDilModeli

    torch.manual_seed(1)
    m = TurkceDilModeli(_kucuk_ayar())
    yol = tmp_path / "m.pt"
    kaydet(m, yol)
    y = yukle(yol)
    x = torch.randint(0, 300, (1, 6))
    assert torch.allclose(m(x)[0], y(x)[0])


def test_dpo_tercih_edileni_one_cikarinca_kayip_duser():
    from app.dilmodeli.hizalama import dpo_kaybi

    ref_s, ref_r = torch.tensor([-10.0]), torch.tensor([-10.0])
    iyi = dpo_kaybi(torch.tensor([-8.0]), torch.tensor([-12.0]), ref_s, ref_r)
    kotu = dpo_kaybi(torch.tensor([-12.0]), torch.tensor([-8.0]), ref_s, ref_r)
    assert float(iyi) < math.log(2) < float(kotu)


def test_grpo_avantaji_sifir_ortalama():
    from app.dilmodeli.hizalama import grpo_avantaji

    a = grpo_avantaji(torch.tensor([1.0, 0.0, 0.0, 1.0]))
    assert abs(float(a.mean())) < 1e-6
    assert torch.all(grpo_avantaji(torch.tensor([1.0, 1.0, 1.0])) == 0)


def test_grpo_kirpma_ilkesi():
    from app.dilmodeli.hizalama import grpo_kaybi

    # oran = e^{log 1.5} = 1.5 > 1 + eps (0.2), avantaj > 0: amaç 1.2'de kırpılır
    logp_eski = torch.zeros(1, 1)
    logp_yeni = torch.full((1, 1), math.log(1.5))
    kayip = grpo_kaybi(logp_yeni, logp_eski, logp_yeni, torch.tensor([1.0]),
                       torch.ones(1, 1), eps=0.2, beta=0.0)
    assert float(kayip) == pytest.approx(-1.2, abs=1e-5)


def test_sft_gorevleri_ogrenir():
    """Kısa bir SFT, eğitim köklerindeki ekleri öğrenmeli (genelleme ayrı ölçülür)."""
    from app.dilmodeli.hizalama import dogruluk, sft_egit, sft_ornekleri
    from app.dilmodeli.model import TurkceDilModeli

    derlem = [DERLEM] * 3
    tok = MorfBPE().egit(derlem, hedef_boyut=400)
    from app.dilmodeli.model import Ayarlar

    ayar = Ayarlar(sozluk=tok.boyut, baglam=48, katman=2, boyut=64, sorgu_basi=4, kv_basi=2)
    torch.manual_seed(0)
    m = TurkceDilModeli(ayar)
    egitim = gorev_listesi(("ev", "kitap", "okul", "göz", "çocuk"))
    ornekler = sft_ornekleri(tok, egitim, ayar.baglam)
    gecmis = sft_egit(m, ornekler, tok, adim=500, batch=16, lr=3e-3)
    assert gecmis[-1] < gecmis[0]
    assert dogruluk(m, tok, egitim, en_fazla=8) >= 0.6


def test_grpo_adimi_calisir_ve_sonlu():
    from app.dilmodeli.hizalama import grpo_adimi
    from app.dilmodeli.model import Ayarlar, TurkceDilModeli

    derlem = [DERLEM] * 2
    tok = MorfBPE().egit(derlem, hedef_boyut=350)
    ayar = Ayarlar(sozluk=tok.boyut, baglam=48, katman=1, boyut=32, sorgu_basi=4, kv_basi=2)
    torch.manual_seed(0)
    m = TurkceDilModeli(ayar)
    ref = TurkceDilModeli(ayar)
    ref.load_state_dict(m.state_dict())
    for p in ref.parameters():
        p.requires_grad_(False)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-4)
    ozet = grpo_adimi(m, ref, tok, gorev_listesi(("ev", "okul")), opt, G=4, en_fazla=6)
    if ozet["guncellenen_gorev"]:
        assert math.isfinite(ozet["ortalama_kayip"])
    assert 0.0 <= ozet["ortalama_odul"] <= 1.0
