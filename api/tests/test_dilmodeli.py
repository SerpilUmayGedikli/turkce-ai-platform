"""Türkçe morfoloji-farkında dil modeli: morfoloji, tokenizer, model, optimizer ve eğitim testleri.

Testler CPU'da birkaç saniye sürer (mini yapılandırma, küçük korpus).
"""

from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from app.dilmodeli.egit import EgitAyar, egit, yukle  # noqa: E402
from app.dilmodeli.model import DilModeli, KVOnbellek, ModelAyar, ONCEDEN_AYARLAR  # noqa: E402
from app.dilmodeli.morfoloji import gerceklestir, kok_ayir, ses_uyumu_orani  # noqa: E402
from app.dilmodeli.optim import lr_carpani, newton_schulz  # noqa: E402
from app.dilmodeli.tokenizer import MorfemBPE, ISARETCI, on_isleme, turkce_normalize  # noqa: E402
from app.dilmodeli.uret import uret  # noqa: E402

KORPUS = [
    "Kargo ücreti ödeme sayfasında gösterilir. Siparişlerimizi kargo ile teslim ederiz.",
    "Müşterilerimizin evlerinde ve kitaplarımızda bilgi vardır. Kullanıcılar sorularını yazar.",
    "Türkçe sondan eklemeli bir dildir. Eklerin sırası ve ünlü uyumu anlamı belirler.",
    "İade işlemi için faturanızı saklayın. Garanti süresi içinde teknik servise başvurun.",
] * 6


@pytest.fixture(scope="module")
def tok() -> MorfemBPE:
    return MorfemBPE().egit(KORPUS, boyut=400)


# ---- morfoloji -----------------------------------------------------------------

def test_gerceklestir_unlu_uyumu_ve_unsuz_benzesmesi():
    assert gerceklestir("lAr", "ev") == "ler"          # incelik uyumu
    assert gerceklestir("lAr", "kitap") == "lar"        # kalınlık uyumu
    assert gerceklestir("DA", "kitap") == "ta"          # sert ünsüzden sonra t
    assert gerceklestir("DA", "ev") == "de"             # sert değilse d
    assert gerceklestir("{I}m", "ev") == "im"           # ünsüzle biten köke ünlü eklenir
    assert gerceklestir("{I}m", "araba") == "m"         # ünlüyle biten köke eklenmez
    assert gerceklestir("[y]A", "araba") == "ya"        # ünlüyle biten köke yardımcı ünsüz
    assert gerceklestir("{I}yor", "gel") == "iyor"
    assert gerceklestir("{I}yor", "oku") == "yor"


def test_kok_ayir_cok_eklı_sozcuk():
    kok, eklar = kok_ayir("evlerimizden")
    assert kok == "ev"
    assert [e[0] for e in eklar] == ["COGUL", "IYELIK_1COK", "AYRILMA"]
    assert kok + "".join(y for _, y in eklar) == "evlerimizden"  # parçalar ham sözcüğü verir
    kok, _ = kok_ayir("kitaplarımızda")
    assert kok == "kitap"


def test_kok_ayir_kok_sozcukleri_bolmez():
    assert kok_ayir("ev") == ("ev", [])
    assert kok_ayir("güzel") == ("güzel", [])
    # Tek harfli tek ünlü eki çoğunlukla kök ünlüsüdür; ayrılmaz.
    assert kok_ayir("kapı") == ("kapı", [])


def test_ses_uyumu_orani():
    assert ses_uyumu_orani("evlerimizden gözlerinde") == 0.0
    assert ses_uyumu_orani("evler telefon") == pytest.approx(0.5)


def test_turkce_kucuk_harf_kurali():
    assert turkce_normalize("İSTANBUL") == "istanbul"
    assert turkce_normalize("ISPARTA") == "ısparta"


# ---- tokenizer -----------------------------------------------------------------

def test_tokenizer_geri_donusum_kayipsiz(tok):
    for metin in [
        "Evlerimizden gelen kitaplarımızda İSTANBUL 🙂 ğüşiöç",
        "Müşterilerimize kargo ücreti iade edilir.",
        "Çince 中文 ve Arapça يمن de bayt düzeyinde kodlanır.",
    ]:
        assert tok.coz(tok.kodla(metin)) == turkce_normalize(metin)


def test_morfem_siniri_birlestirmeyle_asilmaz(tok):
    for parcalar in on_isleme("evlerimizden kitaplarımızda"):
        for parca in parcalar:
            ids = tok._parca_kodla(parca)
            # Her ön-belirteç parçası tek başına çözülmeli: hiçbir token parça sınırını aşmamalı.
            assert tok.coz(ids) == parca.replace(ISARETCI, "")


def test_ek_parcasi_isaretlenir():
    parcalar = on_isleme("evlerden")[0]
    assert parcalar[0] == "ev"
    assert all(p.startswith(ISARETCI) for p in parcalar[1:])


def test_duz_bpe_kipi_ve_sozlukten_geri_yukleme(tok):
    duz = MorfemBPE(morfem=False).egit(KORPUS, boyut=400)
    s = "evlerimizden kitaplar"
    assert duz.coz(duz.kodla(s)) == s
    yeniden = MorfemBPE.sozlukten(tok.sozluge())
    assert yeniden.kodla("Kargo ücreti") == tok.kodla("Kargo ücreti")


# ---- model ---------------------------------------------------------------------

def _mini(vocab: int = 120) -> DilModeli:
    torch.manual_seed(0)
    return DilModeli(ModelAyar(vocab_size=vocab, d_model=64, n_layers=2, n_heads=4, n_kv_heads=2, ctx_len=32))


def test_gqa_gecersiz_yapilandirma_reddedilir():
    with pytest.raises(ValueError):
        ModelAyar(d_model=64, n_heads=6, n_kv_heads=4)


def test_model_nedensel_bilgi_akisi_yok():
    m = _mini().eval()
    idx = torch.randint(0, 120, (1, 12))
    with torch.no_grad():
        a, _ = m(idx)
        degisik = idx.clone()
        degisik[0, 8:] = (degisik[0, 8:] + 7) % 120  # gelecek token'ları değiştir
        b, _ = m(degisik)
    assert torch.allclose(a[0, :8], b[0, :8], atol=1e-5)


def test_kv_onbellek_tam_ileri_gecisle_ayni():
    m = _mini().eval()
    idx = torch.randint(0, 120, (1, 10))
    with torch.no_grad():
        tam, _ = m(idx)
        onb = KVOnbellek(m.ayar.n_layers)
        m(idx[:, :6], onbellek=onb)           # çoklu token ön doldurma
        adimlar = [m(idx[:, i:i + 1], onbellek=onb)[0][0, 0] for i in range(6, 10)]
    for k, adim in enumerate(adimlar):
        assert torch.allclose(tam[0, 6 + k], adim, atol=1e-4)


def test_bagli_embedding_ve_kayip():
    m = _mini()
    assert m.lm_head.weight.data_ptr() == m.emb.weight.data_ptr()
    idx = torch.randint(0, 120, (2, 16))
    _, kayip = m(idx, idx)
    assert kayip.item() > 0 and torch.isfinite(kayip)


def test_newton_schulz_tekil_degerleri_birim_civari():
    torch.manual_seed(0)
    g = torch.randn(64, 32)
    x = newton_schulz(g)
    s = torch.linalg.svdvals(x)
    # Muon'un amacı tekil değerleri ~1 yakınına çekmek; kesin 1 değil, geniş bir bant.
    assert s.min() > 0.5 and s.max() < 1.5


def test_lr_carpani_isinma_ve_inme():
    toplam = 200
    assert lr_carpani(0, toplam) < lr_carpani(9, toplam)
    assert lr_carpani(toplam - 1, toplam) == pytest.approx(0.1, abs=0.02)


def test_onceden_ayarlar_tutarli():
    for ad, ayar in ONCEDEN_AYARLAR.items():
        assert ayar.d_model % ayar.n_heads == 0, ad
        assert ayar.n_heads % ayar.n_kv_heads == 0, ad
        assert ayar.gizli_boyut % 64 == 0, ad


# ---- eğitim, kayıt ve üretim -------------------------------------------------------

@pytest.fixture(scope="module")
def egitilmis(tmp_path_factory):
    kok = tmp_path_factory.mktemp("veri")
    dosya = kok / "korpus.txt"
    dosya.write_text("\n".join(KORPUS), encoding="utf-8")
    cikti = kok / "model.pt"
    ayar = EgitAyar(adim=40, batch=4, log_her=10, dogrulama_her=20, sozluk_boyutu=300, adam_lr=3e-3)
    sonuc = egit([dosya], ModelAyar(d_model=64, n_layers=2, n_heads=4, n_kv_heads=2, ctx_len=64), ayar, cikti=cikti)
    return sonuc, cikti


def test_egitim_kaybi_duser(egitilmis):
    sonuc, _ = egitilmis
    adimlar = [k for k in sonuc.gecmis if "egitim_kaybi" in k]
    ilk, son = adimlar[0]["egitim_kaybi"], adimlar[-1]["egitim_kaybi"]
    assert son < ilk - 0.5


def test_kaydet_yukle_ve_deterministik_uretim(egitilmis):
    sonuc, cikti = egitilmis
    yuklenen = yukle(cikti)
    assert yuklenen.tok.boyut == sonuc.tok.boyut
    a = uret(yuklenen, "Kargo", azami_yeni=20, sicaklik=0.0)
    b = uret(sonuc, "Kargo", azami_yeni=20, sicaklik=0.0)
    assert a == b
    assert isinstance(a, str)
