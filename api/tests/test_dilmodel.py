"""Türkçe dil modeli: biçimbilim, tokenizer, model, optimizer, GRPO ve üretim testleri."""

import pytest

torch = pytest.importorskip("torch")

from app.dilmodel.morfoloji import analiz_et, ek_gerceklestir, hece_sayisi, unlu_uyumu_var_mi  # noqa: E402
from app.dilmodel.turkce import buyuk_harf, buyuk_ilk, dil_puani, kucuk_harf  # noqa: E402
from app.dilmodel.tokenizer import egit as tokenizer_egit  # noqa: E402
from app.dilmodel.model import Yapilandirma, DilModeli, model_olustur  # noqa: E402
from app.dilmodel.optimizasyon import newton_schulz, ogrenme_orani, BirlesikOptimizer  # noqa: E402
from app.dilmodel.egitim import chinchilla_butcesi, pretrain, EgitimAyari, sohbet_ornegi, sft_egit  # noqa: E402
from app.dilmodel.uretim import uret  # noqa: E402
from app.dilmodel.pekistirme import turkce_odul, grup_avantaji, grpo_kaybi, grpo_adimi  # noqa: E402

KORPUS = [
    "Ev ve kitap okula gidiyorum. İstanbul'da yaşıyorum, kitapları seviyorum.",
    "Türkçe sondan eklemeli bir dildir; ekler ünlü uyumuna uyar.",
    "Öğrenciler kütüphanede kitaplarını okuyorlar ve notlarını yazıyorlar.",
    "Bilgisayarlarımızdan dosyaları çıkardık, sonra TBMM raporunu okuduk.",
] * 20


# --- Türkçe harf kuralları ----------------------------------------------------------------------

def test_buyuk_kucuk_harf_turkce_kurali():
    assert kucuk_harf("I") == "ı"
    assert kucuk_harf("İSTANBUL") == "istanbul"
    assert buyuk_harf("ılık") == "ILIK"
    assert buyuk_harf("istanbul") == "İSTANBUL"
    assert buyuk_ilk("istanbul") == "İstanbul"


def test_dil_puani_turkce_ve_ingilizce_ayirir():
    assert dil_puani("Ben bugün okula gidiyorum ve kitap okuyorum") == 1.0
    assert dil_puani("the cat is on the mat and it is fine") == 0.0
    assert dil_puani("12345") == 0.0


# --- Ünlü uyumu ve ek gerçekleştirme ------------------------------------------------------------

@pytest.mark.parametrize(
    "desen, govde, beklenen",
    [
        ("lAr", "ev", "ler"),
        ("lAr", "okul", "lar"),
        ("DA", "kitap", "ta"),   # sert ünsüz -> t
        ("DA", "ev", "de"),      # ünlü/yumuşak -> d
        ("@yI", "kapı", "yı"),   # ünlüyle biten gövdeye y tamponu
        ("@yI", "ev", "i"),
        ("%Iyor", "oku", "yor"),  # ünlü düşmesi
        ("%Iyor", "gel", "iyor"),
        ("mIş", "gel", "miş"),
        ("@nIn", "elma", "nın"),  # ünlüyle biten gövdeye n tamponu
    ],
)
def test_ek_gerceklestirme(desen, govde, beklenen):
    assert ek_gerceklestir(desen, govde) == beklenen


# --- Ayrıştırma: kayıpsızlık ve doğruluk --------------------------------------------------------

@pytest.mark.parametrize(
    "kelime, morfemler, kok",
    [
        ("evlerinden", ("ev", "ler", "in", "den"), "ev"),
        ("kitaplarda", ("kitap", "lar", "da"), "kitap"),
        ("kitabın", ("kitab", "ın"), "kitap"),        # ünsüz benzeşmesi, sözlük biçimi kitap
        ("okuyor", ("oku", "yor"), "oku"),
        ("gidiyor", ("gid", "iyor"), "git"),
        ("gözlüklerimizden", ("gözlük", "ler", "imiz", "den"), "gözlük"),
        ("masaya", ("masa", "ya"), "masa"),
    ],
)
def test_analiz_dogru_bolunur(kelime, morfemler, kok):
    a = analiz_et(kelime)
    assert a.morfemler == morfemler
    assert a.kok == kok


@pytest.mark.parametrize("kelime", ["evlerinden", "gidiyorlar", "TBMM", "kapıyı", "bilgisayar", "12"])
def test_analiz_kayipsiz(kelime):
    # Morfemler yan yana yazıldığında kelime (küçük harfli) aynen geri gelmeli.
    a = analiz_et(kelime)
    assert "".join(a.morfemler) == kucuk_harf(kelime)


def test_unlu_uyumu_ve_hece():
    assert unlu_uyumu_var_mi("masa")
    assert unlu_uyumu_var_mi("evler")
    assert not unlu_uyumu_var_mi("evlar")      # ince ev + kalın ek: uyumsuz
    assert hece_sayisi("kitaplarda") == 4


# --- Tokenizer ----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def tok():
    return tokenizer_egit(KORPUS, sozluk_boyutu=600)


@pytest.mark.parametrize(
    "metin",
    [
        "Ev ve kitap okula gidiyorum.",
        "İstanbul'da yaşıyorum, TBMM raporu.",
        "Öğrenciler kütüphanede kitaplarını okuyorlar.",
    ],
)
def test_tokenizer_geri_donusum(tok, metin):
    assert tok.coz(tok.kodla(metin)) == metin


def test_tokenizer_morfem_sinirini_korur(tok):
    # Önünde boşluk olan kelime "▁" ile başlar; morfemler ayrı ön-belirteçler olarak kalır.
    assert tok.metni_hazirla(" evlerinden").split() == ["▁ev", "ler", "in", "den"]
    assert tok.metni_hazirla("evlerinden").split() == ["ev", "ler", "in", "den"]


# --- Model --------------------------------------------------------------------------------------

def test_model_ileri_gecis_ve_nedensellik():
    torch.manual_seed(0)
    cfg = Yapilandirma(sozluk_boyutu=50, d_model=32, katman_sayisi=2, bas_sayisi=4, kv_bas_sayisi=2, baglam=16)
    m = DilModeli(cfg).eval()
    x = torch.randint(0, 50, (1, 10))
    logits, _ = m(x)
    assert logits.shape == (1, 10, 50)
    # Nedensellik: gelecekteki bir token değişince önceki konumların çıktısı değişmemeli.
    x2 = x.clone()
    x2[0, 7] = (x2[0, 7] + 1) % 50
    logits2, _ = m(x2)
    assert torch.allclose(logits[0, :7], logits2[0, :7], atol=1e-5)


def test_yapilandirma_dogrulama():
    with pytest.raises(ValueError):
        Yapilandirma(sozluk_boyutu=10, d_model=30, bas_sayisi=4)


def test_chinchilla_butcesi():
    b = chinchilla_butcesi(1_000_000)
    assert b["token"] == 20_000_000
    assert b["flop"] == pytest.approx(6 * 1_000_000 * 20_000_000)


def test_newton_schulz_yaklasik_ortogonal():
    torch.manual_seed(0)
    g = torch.randn(16, 32)
    x = newton_schulz(g, adim=5)
    tekil = torch.linalg.svdvals(x)
    assert tekil.min() > 0.5 and tekil.max() < 1.6


def test_ogrenme_orani_isinma_ve_dusus():
    assert ogrenme_orani(0, 100) < ogrenme_orani(4, 100)
    assert ogrenme_orani(99, 100) == pytest.approx(0.1, abs=0.02)


def test_on_egitim_kaybi_duser(tok):
    torch.manual_seed(0)
    m = model_olustur("test", tok.boyut)
    veri = torch.tensor(tok.kodla(" ".join(KORPUS)), dtype=torch.long)
    kayiplar = pretrain(m, veri, EgitimAyari(adim=40, toplu=4, cihaz="cpu", log_aralik=0))
    assert all(map(lambda v: v == v, kayiplar))  # NaN yok
    assert sum(kayiplar[-5:]) / 5 < sum(kayiplar[:5]) / 5


def test_sohbet_ornegi_etiketleri_yalnizca_asistani_ogrenir(tok):
    dizi, etiket = sohbet_ornegi(tok, "Kitap nedir?", "Kitap yazılı eserdir.", "Kitap bilgi taşır.")
    assert len(dizi) == len(etiket)
    asistan_basi = dizi.index(tok.kimlik("<asistan>"))
    assert all(e == -100 for e in etiket[: asistan_basi + 1])
    assert all(e != -100 for e in etiket[asistan_basi + 1 :])


def test_sft_calisir(tok):
    torch.manual_seed(0)
    m = model_olustur("test", tok.boyut)
    ornek = sohbet_ornegi(tok, "Ev nedir?", "Ev bir yerdir.", "Ev, insanların yaşadığı yerdir.")
    kayiplar = sft_egit(m, [ornek], epoch=2, lr=1e-3, cihaz="cpu", gunluk=lambda *_: None)
    assert len(kayiplar) == 2 and all(v == v for v in kayiplar)


# --- Üretim -------------------------------------------------------------------------------------

def test_acgozlu_uretim_deterministik_ve_eos_durur(tok):
    torch.manual_seed(0)
    m = model_olustur("test", tok.boyut).eval()
    istem = tok.kodla("Ev ")
    eos = tok.kimlik("<eos>")
    a = uret(m, istem, max_yeni=8, sicaklik=0, eos_id=eos)
    b = uret(m, istem, max_yeni=8, sicaklik=0, eos_id=eos)
    assert a == b
    assert len(a) <= 8
    if eos in a:
        assert a[-1] == eos


def test_top_p_kuyrugu_kesilir():
    torch.manual_seed(0)
    cfg = Yapilandirma(sozluk_boyutu=20, d_model=32, katman_sayisi=1, bas_sayisi=4, kv_bas_sayisi=4, baglam=16)
    m = DilModeli(cfg)
    yeni = uret(m, [1, 2, 3], max_yeni=5, sicaklik=1.0, top_p=0.5)
    assert len(yeni) == 5 and all(0 <= t < 20 for t in yeni)


# --- Ödül ve GRPO -------------------------------------------------------------------------------

def test_turkce_odul_bicim_ve_dil():
    iyi = "<düşünce>Kitap okumak bilgi verir.</düşünce><cevap>Kitap okumak iyidir.</cevap>"
    kotu = "the answer is yes and it is fine"
    assert turkce_odul(iyi) == pytest.approx(1.0)
    assert turkce_odul(kotu) == pytest.approx(0.0)
    assert 0.0 <= turkce_odul(iyi, dogruluk_fn=lambda _: 0.5) <= 1.0


def test_grup_avantaji_ortalamasi_sifir():
    odul = torch.tensor([[1.0, 0.0, 0.5, 0.5], [1.0, 1.0, 1.0, 1.0]])
    a = grup_avantaji(odul)
    assert torch.allclose(a[0].mean(), torch.tensor(0.0), atol=1e-5)
    assert torch.allclose(a[1], torch.zeros(4), atol=1e-3)  # ödüller eşitse avantaj 0


def test_grpo_kaybi_sonlu_ve_maskeli():
    lp = torch.randn(2, 5)
    maske = torch.zeros(2, 5)
    maske[:, 2:] = 1.0
    kayip, ist = grpo_kaybi(lp, lp.detach(), lp.detach(), torch.tensor([1.0, -1.0]), maske)
    assert torch.isfinite(kayip)
    assert ist["kl"] == pytest.approx(0.0, abs=1e-5)


def test_grpo_adimi_calisir(tok):
    torch.manual_seed(0)
    m = model_olustur("test", tok.boyut)
    ref = model_olustur("test", tok.boyut)
    ref.load_state_dict(m.state_dict())
    opt = BirlesikOptimizer(m, lr_muon=0.01, lr_adam=1e-3)
    istemler = [tok.kodla("Ev nedir? "), tok.kodla("Kitap nedir? ")]
    ist = grpo_adimi(
        m, ref, _SarmalayiciOpt(opt), istemler, tok.coz,
        grup=2, max_yeni=6, eos_id=tok.kimlik("<eos>"), pad_id=tok.kimlik("<pad>"),
    )
    assert "kayip" in ist and torch.isfinite(torch.tensor(ist["kayip"]))


class _SarmalayiciOpt:
    """grpo_adimi `zero_grad` ve `step` bekler; BirlesikOptimizer'ı bu arayüze uyarlar."""

    def __init__(self, birlesik):
        self._b = birlesik

    def zero_grad(self, set_to_none=True):
        self._b.zero_grad()

    def step(self):
        self._b.step()


def test_model_olustur_bilinmeyen_boyut():
    with pytest.raises(ValueError):
        model_olustur("yok", 100)
