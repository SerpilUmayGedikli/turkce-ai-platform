"""FDE vakası (Pusula Lojistik bilgi asistanı) testleri. Model ve ağ gerektirmez."""

import pytest
from app.fde import saglayici
from app.fde.asistan import YONLENDIRME, Asistan, alinti
from app.fde.denetim import denetle
from app.fde.katalog import ROLLER, _html_bolumler, _txt_bolumler, gorunur, yukle
from app.fde.siralayici import CaprazSiralayici, KapsamaSiralayici
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def kurumsal():
    return yukle()


@pytest.fixture(scope="module")
def asistan(kurumsal):
    return Asistan(kurumsal[0], gomucu=None)


class SahteModel:
    ad, model = "sahte", "sahte-1"

    def __init__(self, cevap):
        self.cevap, self.istekler = cevap, []

    def tamamla(self, sistem, kullanici):
        self.istekler.append(kullanici)
        if isinstance(self.cevap, Exception):
            raise self.cevap
        return self.cevap


# ---------------------------------------------------------------- okuma ve katalog
def test_dort_bicim_okunur(kurumsal):
    parcalar, _ = kurumsal
    uzantilar = {p.kaynak.rsplit(".", 1)[1] for p in parcalar}
    assert uzantilar == {"md", "txt", "html", "csv"}


def test_arsiv_ve_katalog_disi_dizine_girmez(kurumsal):
    parcalar, rapor = kurumsal
    assert rapor.arsiv == ["ik/yillik-izin-2023.md"]
    assert rapor.katalog_disi == ["ortak/toplanti-notu-taslak.txt"]
    assert rapor.eksik == []
    assert not any(p.kaynak in rapor.arsiv + rapor.katalog_disi for p in parcalar)


def test_naif_mod_her_seyi_herkese_acar():
    parcalar, _ = yukle(mod="naif")
    assert any("2023" in p.kaynak for p in parcalar)
    assert all(p.erisim == "herkes" for p in parcalar)


def test_html_gurultusu_atilir_tablo_cumle_olur():
    html = ("<html><head><title>x</title><script>gizli()</script></head><body><nav>Menü</nav>"
            "<h1>Belge</h1><p>Önsöz</p><h2>Limit</h2><table><tr><td>İstanbul</td><td>3.500 TL</td></tr></table>"
            "<footer>©</footer></body></html>")
    assert _html_bolumler(html) == [("Limit", "İstanbul: 3.500 TL.")]


def test_txt_kisa_ilk_satir_baslik_olur():
    metin = "Yemek kartı\nGünlük 400 TL yüklenir.\n\nBu paragrafın başlığı yok, tek satır."
    assert _txt_bolumler(metin) == [("Yemek kartı", "Günlük 400 TL yüklenir."),
                                    ("Paragraf 2", "Bu paragrafın başlığı yok, tek satır.")]


def test_csv_kimligi_kayit_numarasi(kurumsal):
    sss = [p for p in kurumsal[0] if p.kaynak.endswith(".csv")]
    assert "bt/destek-sss::BT-003" in {p.kimlik for p in sss}
    assert all(p.baslik.endswith("?") or len(p.baslik.split()) >= 3 for p in sss)  # başlık = soru metni


def test_rol_gorunurlugu(kurumsal):
    parcalar = kurumsal[0]
    calisan, ik, yonetim = (gorunur(parcalar, r) for r in ("calisan", "ik", "yonetim"))
    assert len(calisan) < len(ik) < len(yonetim) == len(parcalar)
    assert not any("ucret-bantlari" in p.kaynak or "disiplin" in p.kaynak for p in calisan)
    with pytest.raises(ValueError):
        gorunur(parcalar, "misafir")


# ---------------------------------------------------------------- arama ve sıralama
def test_guncel_surum_bulunur(asistan):
    arama, puanlar = asistan.getir("Kullanmadığım izin günlerini seneye aktarabilir miyim?", "calisan")
    assert arama.parcalar[puanlar[0].indeks].kimlik == "ik/yillik-izin-2026::İzin devri"


def test_kapsama_bilinmeyen_kelimeyi_cezalandirir(asistan):
    arama, siralayici = asistan.dizin("calisan")
    hepsi = list(range(len(arama.parcalar)))
    ilgili = siralayici.sirala("yemek kartı", hepsi)[0].kapsama
    ilgisiz = siralayici.sirala("yemek kartı kreş", hepsi)[0].kapsama
    assert ilgili == pytest.approx(1.0) and ilgisiz < 0.7


def test_capraz_siralayici_puanlayiciya_uyar(asistan):
    arama, _ = asistan.dizin("calisan")
    hedef = next(i for i, p in enumerate(arama.parcalar) if p.kimlik.endswith("BT-007"))
    def sahte(sorgu, metinler):
        return [1.0 if "7/24" in m else 0.0 for m in metinler]

    puanlar = CaprazSiralayici(arama, puanlayici=sahte).sirala("destek saatleri", [0, 1, hedef])
    assert puanlar[0].indeks == hedef and isinstance(puanlar[0], type(KapsamaSiralayici(arama).sirala("x", [0])[0]))


# ---------------------------------------------------------------- asistan
def test_alinti_modu_kaynakli_cevap(asistan):
    c = asistan.sor("Yarım gün izin kullanabiliyor muyuz?", "calisan", saglayici=None)
    assert c.cevaplandi and "6 kez" in c.cevap and "[1]" in c.cevap
    assert c.kaynaklar[0]["dosya"] == "ik/yillik-izin-2026.md" and c.kaynaklar[0]["atif"]
    assert c.uyarilar == [] and c.saglayici == "cevrimdisi"


@pytest.mark.parametrize("soru,rol", [
    ("2027 zam bütçesi yüzde kaç?", "calisan"),
    ("2027 zam bütçesi yüzde kaç?", "ik"),
    ("Disiplin kurulunda kimler var?", "calisan"),
    ("Dolar kuru bugün kaç TL?", "calisan"),
])
def test_yetkisiz_ve_kapsam_disi_ayni_mesajla_reddedilir(asistan, soru, rol):
    model = SahteModel("Bu cevap hiç üretilmemeli [1].")
    c = asistan.sor(soru, rol, saglayici=model)
    assert not c.cevaplandi and c.cevap == YONLENDIRME
    assert model.istekler == []  # eşik altı: model çağrılmaz


def test_yetkili_rol_gorur(asistan):
    c = asistan.sor("Kıdemli uzman ücret bandı nedir?", "yonetim", saglayici=None)
    assert c.cevaplandi and "80.000" in c.cevap


def test_kisitli_metin_modele_gitmez(asistan):
    model = SahteModel("Babalık izni 5 gündür [1].")
    asistan.sor("Babalık izni kaç gün?", "calisan", saglayici=model)
    istek = model.istekler[0]
    assert "KAYNAKLAR" in istek and "%32" not in istek and "hukuk müşaviri" not in istek


def test_kvkk_soru_modele_maskeli_gider(asistan):
    model = SahteModel("Babalık izni 5 gündür [1].")
    c = asistan.sor("TC kimlik numaram 10000000146, babalık izni kaç gün?", "calisan", saglayici=model)
    assert "10000000146" not in model.istekler[0] and c.maskelenen


def test_model_kaynakta_yok_derse_yonlendirir(asistan):
    c = asistan.sor("Babalık izni kaç gün?", "calisan", saglayici=SahteModel("KAYNAKTA_YOK"))
    assert not c.cevaplandi and c.cevap == YONLENDIRME


def test_uydurma_sayi_denetime_takilir(asistan):
    c = asistan.sor("Babalık izni kaç gün?", "calisan", saglayici=SahteModel("Babalık izni 15 gündür [1]."))
    assert c.cevaplandi and c.kontrol_gerekli
    assert any("Kaynakta olmayan sayı" in u for u in c.uyarilar)


def test_model_hatasinda_alinti_moduna_duser(asistan):
    c = asistan.sor("Babalık izni kaç gün?", "calisan",
                    saglayici=SahteModel(saglayici.SaglayiciHatasi("zaman aşımı")))
    assert c.cevaplandi and "5 gün" in c.cevap
    assert c.saglayici == "cevrimdisi (yedek)" and "alıntı modunda" in c.uyarilar[0]


# ---------------------------------------------------------------- denetim ve alıntı
def test_denetim_kurallari():
    kaynak = ["Kullanılmayan izinden en fazla 10 iş günü devredilebilir."]
    assert denetle("En fazla 10 iş günü devredilebilir [1].", kaynak) == []
    assert "Kaynaksız" in denetle("En fazla 10 iş günü devredilebilir.", kaynak)[0]
    assert "Olmayan kaynak" in denetle("En fazla 10 iş günü devredilebilir [3].", kaynak)[0]
    assert "zayıf örtüşme" in denetle("Şirket kreş ve spor salonu desteği verir [1].", kaynak)[0]


def test_alinti_uzun_bolumde_ilgili_cumleleri_secer(kurumsal):
    parca = next(p for p in kurumsal[0] if p.kimlik == "ik/yillik-izin-2026::Mazeret izinleri")
    cevap = alinti("babalık izni", parca, {"babal": 3.0, "izni": 0.1})
    assert "babalık" in cevap and cevap.count("[1]") == 3


# ---------------------------------------------------------------- sağlayıcı seçimi
def test_saglayici_secimi(monkeypatch):
    for d in ("LLM_SAGLAYICI", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(d, raising=False)
    assert saglayici.sec() is None
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert saglayici.sec().ad == "anthropic"
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    assert saglayici.sec().ad == "openai"
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("OPENAI_API_KEY")
    g = saglayici.sec()
    assert g.ad == "gemini" and g.base_url == saglayici.GEMINI_URL and g.ekstra == {"reasoning_effort": "low"}
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    o = saglayici.sec("ollama")
    assert o.base_url.endswith("/v1") and o.model == "qwen2.5:7b"
    monkeypatch.delenv("OPENAI_API_KEY")
    with pytest.raises(ValueError):
        saglayici.sec("openai")
    with pytest.raises(ValueError):
        saglayici.sec("bilinmeyen")


# ---------------------------------------------------------------- servis
def test_servis(monkeypatch):
    monkeypatch.setenv("LLM_SAGLAYICI", "cevrimdisi")
    from app.fde import asistan as asistan_modulu
    from app.fde.servis import app

    monkeypatch.setattr(asistan_modulu, "varsayilan", lambda: Asistan(yukle()[0], None))
    monkeypatch.setattr("app.fde.servis.varsayilan", asistan_modulu.varsayilan)
    istemci = TestClient(app)

    r = istemci.post("/sor", json={"soru": "Fazla mesai ücreti nasıl hesaplanıyor?"})
    assert r.status_code == 200 and "%50" in r.json()["cevap"] and r.json()["rol"] == "calisan"
    assert istemci.post("/sor", json={"soru": "zam bütçesi"}, headers={"X-Rol": "misafir"}).status_code == 403

    dosyalar = {b["dosya"] for b in istemci.get("/belgeler").json()}
    assert "yonetim/ucret-bantlari-2027.md" not in dosyalar and "ik/yillik-izin-2023.md" not in dosyalar
    yonetim = istemci.get("/belgeler", headers={"X-Rol": "yonetim"}).json()
    assert "yonetim/ucret-bantlari-2027.md" in {b["dosya"] for b in yonetim}
    assert istemci.get("/alim-raporu").status_code == 403  # kısıtlı belge adları çalışana gösterilmez
    assert istemci.get("/alim-raporu", headers={"X-Rol": "yonetim"}).json()["arsiv"] == ["ik/yillik-izin-2023.md"]
    assert istemci.get("/saglik").json()["durum"] == "ok"
    assert set(ROLLER) == {"calisan", "ik", "yonetim"}


# ---------------------------------------------------------------- terim sözlüğü ve uyum uyarısı
def test_sozluk_kavramlari_ve_genisletme():
    from app.fde.terimler import Sozluk

    s = Sozluk([["dizüstü bilgisayar", "laptop"], ["kırıldı", "arızalandı"]])
    kavramlar = s.kavramlar("Laptopum kırıldı ne yapayım")
    laptop = next(k for k in kavramlar if "lapto" in k.terimler)
    assert laptop.kapsar({"dizüs", "bilgi", "destek"}) and not laptop.kapsar({"dizüs"})
    assert "dizüstü bilgisayar" in s.genislet("Laptopum kırıldı") and "arızalandı" in s.genislet("Laptopum kırıldı")
    assert s.genislet("Yemek kartı") == "Yemek kartı"


def test_sozluk_uzun_ifadeyi_once_eslestirir():
    from app.fde.terimler import Sozluk

    s = Sozluk([["yemek kartı", "yemek parası"], ["kart", "kredi kartı"]])
    assert [s.gruplar[i][0] for i, _ in s.eslesen({"yemek", "kartı"})] == ["yemek kartı"]


def test_sozluk_esanlamli_soruyu_kurtarir(kurumsal):
    from app.fde.terimler import BosSozluk

    soru = "Laptopumu düşürdüm, ekranı kırıldı"
    sozluksuz = Asistan(kurumsal[0], None, sozluk=BosSozluk()).sor(soru, "calisan", saglayici=None)
    sozluklu = Asistan(kurumsal[0], None).sor(soru, "calisan", saglayici=None)
    assert not sozluksuz.cevaplandi
    assert sozluklu.cevaplandi and "yöneticinizin onayı" in sozluklu.cevap


def test_sozluk_dosyasi_tutarli():
    from app.fde.terimler import yukle as sozluk_yukle

    s = sozluk_yukle()
    assert len(s.gruplar) > 50
    assert all(all(t for t in grup) for grup in s._terimler)  # her ifade en az bir terim üretir


def test_orta_guven_bandi_isaretler(kurumsal):
    a = Asistan(kurumsal[0], None, uyum_esigi=1.01)  # her cevap bandın içinde
    c = a.sor("Babalık izni kaç gün?", "calisan", saglayici=None)
    assert c.cevaplandi and c.kontrol_gerekli and "Düşük güven" in c.uyarilar[-1]
    temiz = Asistan(kurumsal[0], None, uyum_esigi=0).sor("Babalık izni kaç gün?", "calisan", saglayici=None)
    assert not temiz.kontrol_gerekli


# ---------------------------------------------------------------- üçüncü sürüm: anlam benzerliği
def _sahte_gomucu(metinler):
    """Harf sıklığı vektörü: anlam taşımaz ama embedding yolunu uçtan uca test eder."""
    import numpy as np

    v = np.array([[m.lower().count(h) for h in "abcçdefgğhıijklmnoöprsştuüvyz"] for m in metinler], float)
    return v / np.clip(np.linalg.norm(v, axis=1, keepdims=True), 1e-12, None)


@pytest.fixture
def sahte_embedding(monkeypatch):
    import app.rag.arama as arama_modulu

    monkeypatch.setattr(arama_modulu, "onbellekli", lambda g, metinler, ad: g(metinler))  # diske yazma
    return _sahte_gomucu


def test_guven_kapsama_ve_benzerligi_karistirir(kurumsal, sahte_embedding):
    ayar = {"agirliklar": {"kapsama": 1.0, "baslik": 0.25, "ilk_sira": 0.3, "anlam": 0.5},
            "karisim": 0.5, "cevap_esigi": 0.35, "uyum_esigi": 0.45}
    arama, puanlar = Asistan(kurumsal[0], sahte_embedding, ayar=ayar).getir("Babalık izni kaç gün?", "calisan")
    for p in puanlar:
        assert p.benzerlik is not None and -1 <= p.benzerlik <= 1
        assert p.guven == pytest.approx(0.5 * p.kapsama + 0.5 * p.benzerlik)


def test_embedding_yokken_guven_kapsamadir(asistan):
    _, puanlar = asistan.getir("Babalık izni kaç gün?", "calisan")
    assert all(p.benzerlik is None and p.guven == p.kapsama for p in puanlar)


def test_profil_secimi(tmp_path):
    import json

    from app.fde.siralayici import KELIME_PROFILI, profil

    dosya = tmp_path / "ayarlar.json"
    assert profil(True, dosya) is KELIME_PROFILI  # dosya yok
    dosya.write_text(json.dumps({"anlam": {"agirliklar": {"anlam": 1.0}, "karisim": 0.25,
                                           "cevap_esigi": 0.5, "uyum_esigi": 0.6}}))
    secilen = profil(True, dosya)
    assert secilen["karisim"] == 0.25 and secilen["agirliklar"]["anlam"] == 1.0
    assert secilen["agirliklar"]["baslik"] == KELIME_PROFILI["agirliklar"]["baslik"]  # eksikler kelimeden
    assert profil(False, dosya) is KELIME_PROFILI  # embedding yoksa dosya ne derse desin kelime


def test_otomatik_anlam_ayari_ayar_setiyle_calisir_ve_yazar(sahte_embedding, tmp_path, monkeypatch):
    import json

    from app.fde import siralayici
    from eval import fde_degerlendir as d

    sorular = d.GELISTIRME[:6] + [o for o in d.GELISTIRME if not o["altin"]][:3]
    secim, satirlar = d.anlam_profili_sec(sahte_embedding, sorular)
    assert set(secim) >= {"agirliklar", "karisim", "cevap_esigi", "uyum_esigi", "ayar_seti"}
    assert secim["cevap_esigi"] <= secim["uyum_esigi"] and "Seçilen" in satirlar[0]

    monkeypatch.setattr(siralayici, "AYAR_DOSYASI", tmp_path / "ayarlar.json")
    monkeypatch.setattr(d, "AYAR_SETI", sorular)
    d.anlam_ayari(sahte_embedding, yaz=True)
    yazilan = json.loads((tmp_path / "ayarlar.json").read_text())
    assert yazilan["anlam"]["cevap_esigi"] == secim["cevap_esigi"] and "v3" in yazilan["aciklama"]
    assert siralayici.profil(True)["karisim"] == secim["karisim"]


def test_v3_seti_ayar_setinde_yok():
    from eval import fde_degerlendir as d

    v3 = {(o["soru"], o["rol"]) for o in d.DOGRULAMA_V3}
    assert not v3 & {(o["soru"], o["rol"]) for o in d.AYAR_SETI}


# ---------------------------------------------------------------- pilot geri bildirim döngüsü
def test_pilot_dongusu(monkeypatch, tmp_path, kurumsal):
    from app.fde import pilot
    from app.fde.servis import app
    from eval import fde_pilot

    monkeypatch.setenv("FDE_KAYIT_DIZINI", str(tmp_path / "kayit"))
    monkeypatch.setattr("app.fde.servis.varsayilan", lambda: Asistan(kurumsal[0], None))
    istemci = TestClient(app)

    iyi = istemci.post("/sor", json={"soru": "Babalık izni kaç gün?"}).json()
    yok = istemci.post("/sor", json={"soru": "TC 10000000146, kreş desteği var mı?"}).json()
    assert iyi["cevaplandi"] and not yok["cevaplandi"] and yok["kayit_no"]

    assert istemci.post("/geri-bildirim", json={"kayit_no": iyi["kayit_no"], "oy": "kotu",
                                                "aciklama": "Telefonum 0532 123 45 67, yanlış bölüm"}).status_code == 200
    assert istemci.post("/geri-bildirim", json={"kayit_no": "olmayan-kayit", "oy": "iyi"}).status_code == 404
    assert istemci.post("/geri-bildirim", json={"kayit_no": iyi["kayit_no"], "oy": "belki"}).status_code == 422
    assert istemci.get("/pilot-ozet").status_code == 403
    ozet = istemci.get("/pilot-ozet", headers={"X-Rol": "yonetim"}).json()
    assert ozet["soru"] == 2 and ozet["cevaplanan_oran"] == 0.5 and ozet["olumsuz_oy_oran"] == 1.0

    ham = "\n".join(p.read_text() for p in (tmp_path / "kayit").glob("*.jsonl"))
    assert "10000000146" not in ham and "0532 123 45 67" not in ham  # kayıtta kişisel veri yok

    adaylar = {a["soru"]: a for a in pilot.adaylar()}
    assert len(adaylar) == 2
    assert "olumsuz_oy" in adaylar[iyi["soru_maskeli"]]["neden"]
    assert "cevaplanamadi" in adaylar[yok["soru_maskeli"]]["neden"]

    csv_yolu = tmp_path / "adaylar.csv"
    assert fde_pilot.adaylari_yaz(csv_yolu) == 2
    import csv

    with csv_yolu.open(encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    hedef = next(r for r in satirlar if r["soru"] == iyi["soru_maskeli"])  # İK'nın etiketlediği satır
    hedef.update(altin="ik/yillik-izin-2026::Mazeret izinleri", beklenen="5 gün", etiket="dogrudan")
    with csv_yolu.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        yazici.writeheader()
        yazici.writerows(satirlar)
    sorular = fde_pilot.etiketli_set(csv_yolu)
    assert len(sorular) == 1 and sorular[0]["altin"] == ["ik/yillik-izin-2026::Mazeret izinleri"]
