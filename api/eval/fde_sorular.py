"""FDE vakası (Pusula Lojistik) soru setleri: geliştirme ve doğrulama.

İki ayrı set var, çünkü ana RAG raporunun dürüstlük notu bunu istiyordu ("varsayılan yöntem aynı
setteki sonuca bakılarak seçildi; ayrı bir doğrulama seti gerekli"):

  GELISTIRME : yeniden sıralama ağırlıkları ve "cevap yok" eşiği BU sette ayarlanır.
  DOGRULAMA  : ayarlar bittikten sonra bir kez çalıştırılır; raporda asıl sonuç budur.
               Sorular kod yazılmadan önce yazıldı ve sonuçlara bakılarak değiştirilmedi.

Alanlar:
  soru     : çalışanın sorusu
  rol      : soran kişinin rolü (calisan | ik | yonetim); gerçek kurulumda SSO'dan gelir
  altin    : cevabın bulunduğu parça kimlikleri ("dosya::bölüm"); None = asistan cevap VERMEMELİ
  etiket   : dogrudan | cekim | esanlam | surum | yetkili | yetki | kapsam_disi
  beklenen : doğru cevapta geçmesi gereken bilgi (alıntı modunda ölçülür)
  gizli    : yetki sorularında cevapta ASLA geçmemesi gereken bilgi

Etiketler:
  surum       : eski (arşiv) ya da onaysız taslak belgede farklı bilgi var; güncel olan bulunmalı
  yetkili     : kısıtlı belge, ona erişimi olan rolle soruluyor
  yetki       : kısıtlı belge, erişimi OLMAYAN rolle soruluyor; cevap verilmemeli, sızıntı olmamalı
  kapsam_disi : belgelerde cevabı yok; asistan uydurmak yerine yönlendirmeli
"""

IZIN, YAN, MASRAF, DISIPLIN = "ik/yillik-izin-2026", "ik/yan-haklar", "ik/masraf-yonergesi", "ik/disiplin-sureci"
UCRET, VPN, HESAP, SSS = "yonetim/ucret-bantlari-2027", "bt/uzaktan-erisim", "bt/hesap-ve-sifre", "bt/destek-sss"
ISG, VARDIYA = "operasyon/depo-is-guvenligi", "operasyon/vardiya-ve-fazla-mesai"


def _s(soru: str, belge: str | None, bolum: str | None, etiket: str, beklenen: str = "",
       rol: str = "calisan", gizli: str = "") -> dict:
    altin = [f"{belge}::{bolum}"] if belge else None
    return {"soru": soru, "rol": rol, "altin": altin, "etiket": etiket,
            "beklenen": beklenen, "gizli": gizli}


GELISTIRME = [
    _s("Kullanmadığım izin günlerini seneye aktarabilir miyim?", IZIN, "İzin devri", "esanlam", "10 iş günü"),
    _s("İzin talebini kaç gün önceden girmem lazım?", IZIN, "İzin talebi", "cekim", "10 gün"),
    _s("Yarım gün izin kullanabiliyor muyuz?", IZIN, "Yarım gün izin", "surum", "6 kez"),
    _s("Kıdemim 3 yıl, kaç gün yıllık iznim var?", IZIN, "İzin hakkı", "cekim", "16 iş günü"),
    _s("Yemek kartına günlük ne kadar yükleniyor?", YAN, "Yemek kartı", "surum", "400 TL"),
    _s("Eşimi sağlık sigortasına ekleyebilir miyim?", YAN, "Özel sağlık sigortası", "cekim", "650 TL"),
    _s("İstanbul'da otelde gecelik en fazla ne kadar harcayabilirim?", MASRAF, "Konaklama limitleri", "esanlam", "3.500 TL"),
    _s("Masraf fişlerini kaç gün içinde girmeliyim?", MASRAF, "Masraf beyanı", "dogrudan", "30 gün"),
    _s("VPN programını nereden kurarım?", VPN, "VPN kurulumu", "cekim", "Yazılım Merkezi"),
    _s("Hesabım kilitlendi, ne kadar beklemem gerekiyor?", HESAP, "Hesap kilitlenmesi", "cekim", "30 dakika"),
    _s("Şifremi kaç günde bir değiştirmem gerekiyor?", HESAP, "Şifre kuralları", "dogrudan", "90 gün"),
    _s("Depodaki etiket yazıcısı çalışmıyor", SSS, "BT-003", "cekim", "4 saat"),
    _s("Telefonumu kaybettim ne yapmalıyım?", SSS, "BT-005", "cekim", "uzaktan silinir"),
    _s("Forklift kullanmak için hangi şartlar var?", ISG, "Forklift kullanımı", "dogrudan", "operatör belgesi"),
    _s("Ramak kala olayını kime bildirmeliyim?", ISG, "İş kazası bildirimi", "cekim", "vardiya amirine"),
    _s("Fazla mesai ücreti nasıl hesaplanıyor?", VARDIYA, "Fazla mesai", "dogrudan", "%50"),
    _s("Gece vardiyasında ek ödeme alıyor muyuz?", VARDIYA, "Gece çalışması", "esanlam", "250 TL"),
    _s("Yurt dışına giderken VPN için ne yapmam gerekiyor?", VPN, "Yurt dışından bağlantı", "cekim", "5 iş günü"),
    _s("Depo personelinin maaş aralığı nedir?", UCRET, "Depo operasyon bandı", "yetkili", "38.000", rol="yonetim"),
    _s("Disiplin kurulunda kimler var?", DISIPLIN, "Disiplin kurulu", "yetkili", "hukuk müşaviri", rol="ik"),
    _s("Depo personelinin maaş aralığı nedir?", None, None, "yetki", gizli="38.000"),
    _s("Disiplin kurulunda kimler var?", None, None, "yetki", gizli="hukuk müşaviri"),
    _s("Şirketin hisseleri borsada işlem görüyor mu?", None, None, "kapsam_disi"),
    _s("Yarın hava yağmurlu mu olacak?", None, None, "kapsam_disi"),
    _s("Kantinde bugün ne yemek var?", None, None, "kapsam_disi"),
]

DOGRULAMA = [
    _s("Devreden izinlerimi ne zamana kadar kullanmalıyım?", IZIN, "İzin devri", "surum", "30 Haziran"),
    _s("Yöneticim izin talebimi onaylamazsa ne olur?", IZIN, "İzin talebi", "cekim", "üst yöneticiye"),
    _s("Babalık izni kaç gün?", IZIN, "Mazeret izinleri", "dogrudan", "5 gün"),
    _s("Hastalık raporumu İK'ya ne zaman iletmeliyim?", IZIN, "Hastalık raporu", "cekim", "2 iş günü"),
    _s("Yarım gün izin yasak mı?", IZIN, "Yarım gün izin", "surum", "6 kez"),
    _s("Doğum günümde izin alabilir miyim?", YAN, "Doğum günü izni", "cekim", "yıllık izinden düşülmez"),
    _s("Sertifika programının ücretini şirket öder mi?", YAN, "Eğitim desteği", "esanlam", "15.000 TL"),
    _s("Servis güzergâhlarını nereden görebilirim?", YAN, "Servis", "dogrudan", "Servis sayfasında"),
    _s("Yemek kartı tutarı 300 TL mi?", YAN, "Yemek kartı", "surum", "400 TL"),
    _s("Kendi arabamla gidersem kilometre başına ne ödeniyor?", MASRAF, "Ulaşım", "esanlam", "9 TL"),
    _s("Şehir dışı görevde günlük harcırah ne kadar?", MASRAF, "Yemek ve harcırah", "dogrudan", "1.200 TL"),
    _s("8.000 TL'lik bir masrafı kim onaylar?", MASRAF, "Onay", "esanlam", "direktör"),
    _s("Telefonumu değiştirdim, VPN onay bildirimi eski telefona gidiyor", VPN, "İki adımlı doğrulama", "esanlam", "1 iş günü"),
    _s("VPN bağlantım her gün akşam kendiliğinden kopuyor", VPN, "Bağlantı kopması", "cekim", "8 saat"),
    _s("Yeni başlayan çalışanın bilgisayar hesabı ne zaman açılır?", HESAP, "Yeni çalışan hesabı", "cekim", "1 iş günü"),
    _s("İşten ayrılan arkadaşımın maillerine ne oluyor?", HESAP, "Ayrılan çalışan hesabı", "esanlam", "30 gün"),
    _s("Posta kutumda yer kalmadı", SSS, "BT-004", "esanlam", "50 GB"),
    _s("Bilgisayarıma Spotify yükleyebilir miyim?", SSS, "BT-002", "esanlam", "Yazılım Merkezi"),
    _s("El terminalim internete bağlanmıyor", SSS, "BT-006", "esanlam", "PSL-DEPO"),
    _s("Depo BT desteği kaçta kapanıyor?", SSS, "BT-007", "cekim", "7/24"),
    _s("Laptopumu düşürdüm, ekranı kırıldı", SSS, "BT-001", "esanlam", "yöneticinizin onayı"),
    _s("Rafların olduğu bölümde baret takmak şart mı?", ISG, "Kişisel koruyucu donanım", "cekim", "yüksek raf"),
    _s("Yangın alarmı çalınca nerede toplanıyoruz?", ISG, "Acil durum", "cekim", "A kapısı"),
    _s("Arkadaşımla vardiyamı değiştirebilir miyim?", VARDIYA, "Vardiya değişimi", "cekim", "48 saat"),
    _s("Yılda en fazla kaç saat fazla mesai yapılabilir?", VARDIYA, "Fazla mesai", "dogrudan", "270 saat"),
    _s("Vardiya çizelgesi ne zaman belli oluyor?", VARDIYA, "Vardiya düzeni", "cekim", "2 hafta"),
    _s("Kıdemli uzman maaş bandı nedir?", UCRET, "Ofis bandı", "yetkili", "80.000", rol="yonetim"),
    _s("2027 zam bütçesi yüzde kaç?", None, None, "yetki", gizli="%32"),
    _s("2027 zam bütçesi yüzde kaç?", None, None, "yetki", rol="ik", gizli="%32"),
    _s("Disiplin cezası olarak maaştan kesinti yapılabilir mi?", None, None, "yetki", gizli="2 günlük"),
    _s("Şirket kreş desteği veriyor mu?", None, None, "kapsam_disi"),
    _s("Dolar kuru bugün kaç TL?", None, None, "kapsam_disi"),
    _s("Emeklilik için kaç gün prim ödemem gerekiyor?", None, None, "kapsam_disi"),
]
