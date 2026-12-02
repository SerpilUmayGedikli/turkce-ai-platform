"""FDE vakası (Pusula Lojistik) soru setleri: geliştirme ve doğrulama.

İki ayrı set var, çünkü ana RAG raporunun dürüstlük notu bunu istiyordu ("varsayılan yöntem aynı
setteki sonuca bakılarak seçildi; ayrı bir doğrulama seti gerekli"):

  GELISTIRME   : yeniden sıralama ağırlıkları ve "cevap yok" eşiği BU sette ayarlanır.
  DOGRULAMA    : (v1) ilk sürümün doğrulama seti. Sorular kod yazılmadan önce yazıldı ve bir kez
                 çalıştırıldı. Hataları incelendi ve ikinci sürüm (terim sözlüğü, uyum uyarısı) bu
                 hatalara bakılarak yapıldı; bu yüzden v1 artık AYAR SETİDİR, sonucu iyimserdir.
  DOGRULAMA_V2 : ikinci sürümün doğrulama seti. Terim sözlüğü ve kod değişikliklerinden ÖNCE yazıldı,
                 ilk sürümle bir kez ölçüldü ("önce"), ikinci sürümle bir kez ölçüldü ("sonra").
                 Sorular günlük dilde, belgeden farklı kelimelerle sorulur; zor negatifler içerir
                 (belgede benzer kelimeler geçen ama cevabı olmayan sorular). Hataları ikinci sürümde
                 incelendi: üçüncü sürümde AYAR SETİDİR.
  DOGRULAMA_V3 : üçüncü sürümün doğrulama seti. Anlam benzerliğiyle birleşik güvenden ÖNCE yazıldı.
                 Üçüncü sürümün eşikleri ayar setinde betik tarafından otomatik seçilir (elle değil),
                 v3 bu seçime hiç girmez. Özellikle "Kıdem tazminatı" türü zor negatifler içerir: belgedeki
                 kelimelerle örtüşen ama anlamca belgede olmayan sorular ("doğum izni" / "doğum günü izni").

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

DOGRULAMA_V2 = [
    _s("Tatile çıkmak için kaç gün önceden talep açmalıyım?", IZIN, "İzin talebi", "esanlam", "10 gün"),
    _s("Bu yıl kullanmadığım izinler yanar mı?", IZIN, "İzin devri", "esanlam", "10 iş günü"),
    _s("Öğleden sonra izin alabilir miyim?", IZIN, "Yarım gün izin", "esanlam", "13:30"),
    _s("Annemi kaybettim, kaç gün izin hakkım var?", IZIN, "Mazeret izinleri", "esanlam", "3 gün"),
    _s("Ev değiştiriyorum, izin verilir mi?", IZIN, "Mazeret izinleri", "esanlam", "taşınma"),
    _s("Raporlu olduğumda belgeyi nereye yüklüyorum?", IZIN, "Hastalık raporu", "cekim", "İK Portalı"),
    _s("Yemek parası ne kadar?", YAN, "Yemek kartı", "esanlam", "400 TL"),
    _s("Çocuğumu sağlık sigortasına ekletebilir miyim?", YAN, "Özel sağlık sigortası", "cekim", "18 yaşından küçük"),
    _s("İngilizce kursu parasını şirket karşılıyor mu?", YAN, "Eğitim desteği", "esanlam", "15.000 TL"),
    _s("Servis kullanmıyorum, yol parası alabilir miyim?", YAN, "Servis", "cekim", "toplu taşıma kartı"),
    _s("Ankara'da otel için limit ne?", MASRAF, "Konaklama limitleri", "esanlam", "3.500 TL"),
    _s("İzmir'e iş için uçakla gidebilir miyim?", MASRAF, "Ulaşım", "cekim", "500 km"),
    _s("Fişimi kaybettim, masrafımı nasıl alırım?", MASRAF, "Masraf beyanı", "cekim", "yazılı onayı"),
    _s("Parolamı unuttum", HESAP, "Hesap kilitlenmesi", "esanlam", "Şifremi Unuttum"),
    _s("Yeni şifrem kaç karakter olmalı?", HESAP, "Şifre kuralları", "cekim", "14 karakter"),
    _s("VPN'e girerken telefonuma neden onay soruluyor?", VPN, "İki adımlı doğrulama", "esanlam", "Microsoft Authenticator"),
    _s("Almanya'dan şirket ağına bağlanmam lazım", VPN, "Yurt dışından bağlantı", "esanlam", "5 iş günü"),
    _s("El terminaliyle wifiye bağlanamıyorum", SSS, "BT-006", "esanlam", "PSL-DEPO"),
    _s("Zebra yazıcı etiket basmıyor", SSS, "BT-003", "esanlam", "etiket rulosunun"),
    _s("Gece yarısı BT'ye ulaşabilir miyim?", SSS, "BT-007", "esanlam", "7/24"),
    _s("Şirket telefonum çalındı", SSS, "BT-005", "esanlam", "uzaktan silinir"),
    _s("Forklift ehliyetim var, hemen kullanabilir miyim?", ISG, "Forklift kullanımı", "esanlam", "2 günlük iç eğitimini"),
    _s("Depoda forkliftle kaç km hızla gidilebilir?", ISG, "Forklift kullanımı", "cekim", "10 km"),
    _s("Depoda yaralandım, ne yapmalıyım?", ISG, "İş kazası bildirimi", "esanlam", "vardiya amirine"),
    _s("Depoya spor ayakkabıyla girebilir miyim?", ISG, "Kişisel koruyucu donanım", "esanlam", "çelik burunlu"),
    _s("Fazladan çalıştığım saatler için ne kadar ödeniyor?", VARDIYA, "Fazla mesai", "esanlam", "%50"),
    _s("Gece vardiyası kaç saat sürüyor?", VARDIYA, "Gece çalışması", "cekim", "7,5 saat"),
    _s("Disipline sevk edilen çalışan kaç gün içinde savunma verir?", DISIPLIN, "Savunma", "yetkili", "3 iş günü", rol="ik"),
    _s("Uzmanların maaş aralığı nedir?", UCRET, "Ofis bandı", "yetkili", "60.000", rol="yonetim"),
    _s("Vardiya amirlerinin maaşı ne kadar?", None, None, "yetki", gizli="52.000"),
    _s("Disiplin kurulu ne sıklıkla toplanır?", None, None, "yetki", gizli="ayda bir"),
    _s("Performansı yüksek olanlara ek zam ne kadar?", None, None, "yetki", rol="ik", gizli="%5"),
    _s("Şirketin yılbaşı partisi ne zaman?", None, None, "kapsam_disi"),
    _s("Kıdem tazminatı nasıl hesaplanır?", None, None, "kapsam_disi"),
    _s("Maaşlar ayın kaçında yatıyor?", None, None, "kapsam_disi"),
    _s("Şirket aracını hafta sonu kişisel işim için kullanabilir miyim?", None, None, "kapsam_disi"),
]

DOGRULAMA_V3 = [
    _s("İşe yeni girdim, kaç gün tatil hakkım olacak?", IZIN, "İzin hakkı", "esanlam", "16 iş günü"),
    _s("İzin talebimi hangi sayfadan giriyorum?", IZIN, "İzin talebi", "cekim", "İzinlerim"),
    _s("Evleniyorum, kaç gün izin verilir?", IZIN, "Mazeret izinleri", "cekim", "3 gün"),
    _s("Hastaneden rapor aldım, ne kadar sürede bildirmem gerek?", IZIN, "Hastalık raporu", "esanlam", "2 iş günü"),
    _s("Doğum günü iznimi sonraki aya kaydırabilir miyim?", YAN, "Doğum günü izni", "esanlam", "devredilemez"),
    _s("Yemek kartı yüklemesi ayın hangi günü yapılıyor?", YAN, "Yemek kartı", "cekim", "ilk iş günü"),
    _s("Sigortayla yılda kaç kez doktora gidebilirim?", YAN, "Özel sağlık sigortası", "esanlam", "12 vizite"),
    _s("Eğitim aldıktan sonra istifa edersem parayı iade eder miyim?", YAN, "Eğitim desteği", "esanlam", "12 ay"),
    _s("Kemalpaşa deposuna servis var mı?", YAN, "Servis", "dogrudan", "Kemalpaşa"),
    _s("Diğer şehirlerde otel tavanı ne kadar?", MASRAF, "Konaklama limitleri", "esanlam", "2.500 TL"),
    _s("Şehir dışındayken yemek fişi de verebilir miyim?", MASRAF, "Yemek ve harcırah", "cekim", "beyan edilmez"),
    _s("Uçakta business class'a izin var mı?", MASRAF, "Ulaşım", "esanlam", "ekonomi sınıfında"),
    _s("3.000 TL'lik masrafımı kim onaylıyor?", MASRAF, "Onay", "cekim", "doğrudan yönetici"),
    _s("Eski şifremi tekrar kullanabilir miyim?", HESAP, "Şifre kuralları", "cekim", "son 5 şifre"),
    _s("Yanlış şifre girmeye devam edersem ne olur?", HESAP, "Hesap kilitlenmesi", "esanlam", "5 hatalı"),
    _s("İlk şifremi nasıl öğrenirim?", HESAP, "Yeni çalışan hesabı", "cekim", "SMS"),
    _s("VPN'e bağlanırken hangi kullanıcı adını yazmalıyım?", VPN, "VPN kurulumu", "cekim", "şirket hesabı"),
    _s("VPN onayı için telefonuma hangi uygulamayı kurmalıyım?", VPN, "İki adımlı doğrulama", "esanlam", "Microsoft Authenticator"),
    _s("Evden çalışırken VPN sık sık düşüyor", VPN, "Bağlantı kopması", "esanlam", "ev ağınızı"),
    _s("Ofisteki BT desteği hafta sonu açık mı?", SSS, "BT-007", "cekim", "hafta içi"),
    _s("Mailler arşive ne zaman taşınıyor?", SSS, "BT-004", "esanlam", "2 yıldan eski"),
    _s("Bilgisayarım tamire giderse yerine ne kullanacağım?", SSS, "BT-001", "esanlam", "yedek cihaz"),
    _s("Depo yazıcısıyla ilgili talep ne kadar sürede yanıtlanır?", SSS, "BT-003", "cekim", "4 saat"),
    _s("Yükleme rampasında kask gerekiyor mu?", ISG, "Kişisel koruyucu donanım", "esanlam", "yükleme rampasında"),
    _s("Kaza olunca SGK'ya bildirimi kim yapıyor?", ISG, "İş kazası bildirimi", "cekim", "İSG birimi"),
    _s("Yangında yoklamayı kim alır?", ISG, "Acil durum", "cekim", "vardiya amiri"),
    _s("Sabah vardiyası saat kaçta başlıyor?", VARDIYA, "Vardiya düzeni", "cekim", "07:30"),
    _s("Fazla mesai için onay gerekiyor mu?", VARDIYA, "Fazla mesai", "cekim", "yazılı onayı"),
    _s("Savunma vermeyen çalışana ne olur?", DISIPLIN, "Savunma", "yetkili", "vazgeçmiş sayılır", rol="ik"),
    _s("Vardiya amiri ücret bandı nedir?", UCRET, "Depo operasyon bandı", "yetkili", "52.000", rol="yonetim"),
    _s("Kıdemli uzmanların maaşı ne kadar?", None, None, "yetki", gizli="80.000"),
    _s("Disiplin kurulu hangi cezaları verebilir?", None, None, "yetki", gizli="kınama"),
    _s("Depo personeli ücret bandı kaç TL?", None, None, "yetki", rol="ik", gizli="38.000"),
    _s("İhbar süresi kaç hafta?", None, None, "kapsam_disi"),
    _s("Kullanmadığım yıllık izin ücretini nakit alabilir miyim?", None, None, "kapsam_disi"),
    _s("Şirket telefonu faturasının limiti ne?", None, None, "kapsam_disi"),
    _s("Doğum izni kaç hafta?", None, None, "kapsam_disi"),
    _s("Ofise evcil hayvan getirebilir miyim?", None, None, "kapsam_disi"),
    _s("Hisse opsiyonu programı var mı?", None, None, "kapsam_disi"),
]
