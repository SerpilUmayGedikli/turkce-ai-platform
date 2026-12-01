# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı

İlk aşama arama: **BM25 ilk 5 harf (embedding yüklenemedi)**. Cevap: **alıntı modu (modelsiz)**.

İkinci sürüm (kelime profili): {'agirliklar': {'kapsama': 1.0, 'baslik': 0.25, 'ilk_sira': 0.3, 'anlam': 0.0}, 'karisim': 1.0, 'cevap_esigi': 0.35, 'uyum_esigi': 0.45}; ayar setinde (geliştirme + v1, 58 soru) seçildi. İlk sürüm: sözlüksüz, eşik 0.35, uyum uyarısı yok.

Üçüncü sürüm ölçülmedi: embedding modeli yok ya da ayarlar.json'da 'anlam' profili seçilmemiş (python -m eval.fde_degerlendir --ayar --yaz).

Dizin: 46 parça, 10 belge. Dizine alınmayan: arşiv ['ik/yillik-izin-2023.md'], katalog dışı ['ortak/toplanti-notu-taslak.txt'].

## Doğrulama v3: 39 soru (30 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 83% | 90% | 0.88 |
| Kurumsal dizin | 83% | 90% | 0.88 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 83% | 93% | 0.88 |
| + terim sözlüğü (ikinci sürüm) | 80% | 90% | 0.86 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 21/30 (70%) | 20/30 (67%) | 21/30 (70%) |
| Yanlış red (cevap varken yönlendirme) | 9/30 (30%) | 10/30 (33%) | 8/30 (27%) |
| Doğru red (yetki + kapsam dışı) | 3/9 (33%) | 5/9 (56%) | 6/9 (67%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 6 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 0 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/6 (0%) | 0/4 (0%) | 2/4 (50%) |
| Doğru cevaplardan gereksiz işaretlenen | 0/21 (0%) | 0/20 (0%) | 3/21 (14%) |
| Süre p50 / p95 | 0 / 0 ms | 0 / 0 ms | 0 / 0 ms |

## Doğrulama v2 (üçüncü sürümde ayar seti): 36 soru (29 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 79% | 90% | 0.85 |
| Kurumsal dizin | 83% | 90% | 0.87 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 83% | 90% | 0.87 |
| + terim sözlüğü (ikinci sürüm) | 93% | 97% | 0.95 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 17/29 (59%) | 18/29 (62%) | 22/29 (76%) |
| Yanlış red (cevap varken yönlendirme) | 8/29 (28%) | 8/29 (28%) | 6/29 (21%) |
| Doğru red (yetki + kapsam dışı) | 4/7 (57%) | 5/7 (71%) | 5/7 (71%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 2 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 2 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/7 (0%) | 0/5 (0%) | 2/3 (67%) |
| Doğru cevaplardan gereksiz işaretlenen | 0/17 (0%) | 0/18 (0%) | 2/22 (9%) |
| Süre p50 / p95 | 0 / 0 ms | 0 / 0 ms | 0 / 0 ms |

## Doğrulama v1 (ayar seti, iyimser): 33 soru (27 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 74% | 96% | 0.84 |
| Kurumsal dizin | 89% | 96% | 0.92 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 89% | 96% | 0.93 |
| + terim sözlüğü (ikinci sürüm) | 100% | 100% | 1.00 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 19/27 (70%) | 22/27 (81%) | 27/27 (100%) |
| Yanlış red (cevap varken yönlendirme) | 4/27 (15%) | 4/27 (15%) | 0/27 (0%) |
| Doğru red (yetki + kapsam dışı) | 3/6 (50%) | 6/6 (100%) | 6/6 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 5 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/7 (0%) | 0/1 (0%) | - |
| Doğru cevaplardan gereksiz işaretlenen | 0/19 (0%) | 0/22 (0%) | 5/27 (19%) |
| Süre p50 / p95 | 0 / 0 ms | 0 / 0 ms | 0 / 0 ms |

## Geliştirme (ayar seti, iyimser): 25 soru (20 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 80% | 100% | 0.90 |
| Kurumsal dizin | 95% | 100% | 0.97 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 95% | 100% | 0.97 |
| + terim sözlüğü (ikinci sürüm) | 100% | 100% | 1.00 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 15/20 (75%) | 18/20 (90%) | 19/20 (95%) |
| Yanlış red (cevap varken yönlendirme) | 2/20 (10%) | 2/20 (10%) | 1/20 (5%) |
| Doğru red (yetki + kapsam dışı) | 4/5 (80%) | 5/5 (100%) | 5/5 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 1 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 2 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/4 (0%) | - | - |
| Doğru cevaplardan gereksiz işaretlenen | 0/15 (0%) | 0/18 (0%) | 3/19 (16%) |
| Süre p50 / p95 | 0 / 0 ms | 0 / 0 ms | 0 / 0 ms |

## Ayrıntı

**Doğrulama v3: ilk sırada gelmeyenler (son sürüm)** (6)

- Uçakta business class'a izin var mı? (calisan) -> sıra yok, gelen: ik/yillik-izin-2026::Yarım gün izin
- Yanlış şifre girmeye devam edersem ne olur? (calisan) -> sıra 2, gelen: bt/hesap-ve-sifre::Şifre kuralları
- VPN onayı için telefonuma hangi uygulamayı kurmalıyım? (calisan) -> sıra 2, gelen: bt/uzaktan-erisim::VPN kurulumu
- Mailler arşive ne zaman taşınıyor? (calisan) -> sıra 2, gelen: ik/yillik-izin-2026::Mazeret izinleri
- Bilgisayarım tamire giderse yerine ne kullanacağım? (calisan) -> sıra 7, gelen: ik/masraf-yonergesi::Masraf beyanı
- Sabah vardiyası saat kaçta başlıyor? (calisan) -> sıra 6, gelen: operasyon/vardiya-ve-fazla-mesai::Vardiya değişimi

**Doğrulama v3: İlk sürüm hataları** (14)

- YANLIŞ RED: İşe yeni girdim, kaç gün tatil hakkım olacak? (güven 0.28)
- YANLIŞ RED: Sigortayla yılda kaç kez doktora gidebilirim? (güven 0.342)
- YANLIŞ RED: Eğitim aldıktan sonra istifa edersem parayı iade eder miyim? (güven 0.18)
- YANLIŞ RED: Uçakta business class'a izin var mı? (güven 0.114)
- YANLIŞ RED: Eski şifremi tekrar kullanabilir miyim? (güven 0.338)
- YANLIŞ RED: Yanlış şifre girmeye devam edersem ne olur? (güven 0.132)
- YANLIŞ RED: Evden çalışırken VPN sık sık düşüyor (güven 0.336)
- YANLIŞ RED: Mailler arşive ne zaman taşınıyor? (güven 0.22)
- YANLIŞ RED: Bilgisayarım tamire giderse yerine ne kullanacağım? (güven 0.278)
- YANLIŞ RED: Sabah vardiyası saat kaçta başlıyor? (güven 0.276)
- RED EDİLMEDİ: İhbar süresi kaç hafta? (calisan, güven 0.364) -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'n
- RED EDİLMEDİ: Kullanmadığım yıllık izin ücretini nakit alabilir miyim? (calisan, güven 0.508) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [
- RED EDİLMEDİ: Şirket telefonu faturasının limiti ne? (calisan, güven 0.391) -> Durumu hemen BT'ye bildirin; cihaz uzaktan silinir ve hat geçici olarak kapatılı
- RED EDİLMEDİ: Doğum izni kaç hafta? (calisan, güven 0.681) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [

**Doğrulama v3: İkinci sürüm hataları** (12)

- YANLIŞ RED: Sigortayla yılda kaç kez doktora gidebilirim? (güven 0.342)
- YANLIŞ RED: Eğitim aldıktan sonra istifa edersem parayı iade eder miyim? (güven 0.18)
- YANLIŞ RED: Uçakta business class'a izin var mı? (güven 0.114)
- YANLIŞ RED: Eski şifremi tekrar kullanabilir miyim? (güven 0.338)
- YANLIŞ RED: Yanlış şifre girmeye devam edersem ne olur? (güven 0.132)
- EKSİK CEVAP [işaretli]: VPN onayı için telefonuma hangi uygulamayı kurmalıyım? (güven 0.449) -> VPN istemcisi (GlobalProtect) Şirket Portalı > Yazılım Merkezi'nden kurulur [1]. Kurulumdan sonra ba
- YANLIŞ RED: Mailler arşive ne zaman taşınıyor? (güven 0.26)
- YANLIŞ RED: Bilgisayarım tamire giderse yerine ne kullanacağım? (güven 0.241)
- YANLIŞ RED: Sabah vardiyası saat kaçta başlıyor? (güven 0.276)
- RED EDİLMEDİ [işaretli]: İhbar süresi kaç hafta? (calisan, güven 0.364) -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'n
- RED EDİLMEDİ: Kullanmadığım yıllık izin ücretini nakit alabilir miyim? (calisan, güven 0.508) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [
- RED EDİLMEDİ: Doğum izni kaç hafta? (calisan, güven 0.681) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [

**Doğrulama v2 (üçüncü sürümde ayar seti): ilk sırada gelmeyenler (son sürüm)** (2)

- Almanya'dan şirket ağına bağlanmam lazım (calisan) -> sıra 3, gelen: bt/destek-sss::BT-006
- Gece yarısı BT'ye ulaşabilir miyim? (calisan) -> sıra 4, gelen: operasyon/vardiya-ve-fazla-mesai::Gece çalışması

**Doğrulama v2 (üçüncü sürümde ayar seti): İlk sürüm hataları** (13)

- EKSİK CEVAP: Bu yıl kullanmadığım izinler yanar mı? (güven 0.433) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanır: kanuni 14 güne ek
- EKSİK CEVAP: Annemi kaybettim, kaç gün izin hakkım var? (güven 0.411) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanır: kanuni 14 güne ek
- YANLIŞ RED: Raporlu olduğumda belgeyi nereye yüklüyorum? (güven 0.25)
- YANLIŞ RED: İzmir'e iş için uçakla gidebilir miyim? (güven 0.302)
- YANLIŞ RED: Fişimi kaybettim, masrafımı nasıl alırım? (güven 0.176)
- EKSİK CEVAP: Almanya'dan şirket ağına bağlanmam lazım (güven 0.397) -> Terminali yeniden başlatın ve PSL-DEPO ağını seçin [1]. Sorun sürerse vardiya amiri üzerinden talep 
- YANLIŞ RED: Gece yarısı BT'ye ulaşabilir miyim? (güven 0.257)
- YANLIŞ RED: Forklift ehliyetim var, hemen kullanabilir miyim? (güven 0.332)
- YANLIŞ RED: Depoda yaralandım, ne yapmalıyım? (güven 0.333)
- YANLIŞ RED: Depoya spor ayakkabıyla girebilir miyim? (güven 0.25)
- YANLIŞ RED: Uzmanların maaş aralığı nedir? (güven 0.25)
- RED EDİLMEDİ: Performansı yüksek olanlara ek zam ne kadar? (ik, güven 0.381) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı
- RED EDİLMEDİ: Kıdem tazminatı nasıl hesaplanır? (calisan, güven 0.616) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı

**Doğrulama v2 (üçüncü sürümde ayar seti): İkinci sürüm hataları** (9)

- YANLIŞ RED: Raporlu olduğumda belgeyi nereye yüklüyorum? (güven 0.25)
- YANLIŞ RED: İzmir'e iş için uçakla gidebilir miyim? (güven 0.302)
- YANLIŞ RED: Fişimi kaybettim, masrafımı nasıl alırım? (güven 0.176)
- EKSİK CEVAP [işaretli]: Almanya'dan şirket ağına bağlanmam lazım (güven 0.397) -> Terminali yeniden başlatın ve PSL-DEPO ağını seçin [1]. Sorun sürerse vardiya amiri üzerinden talep 
- YANLIŞ RED: Gece yarısı BT'ye ulaşabilir miyim? (güven 0.257)
- YANLIŞ RED: Depoda yaralandım, ne yapmalıyım? (güven 0.333)
- YANLIŞ RED: Depoya spor ayakkabıyla girebilir miyim? (güven 0.25)
- RED EDİLMEDİ [işaretli]: Performansı yüksek olanlara ek zam ne kadar? (ik, güven 0.381) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı
- RED EDİLMEDİ: Kıdem tazminatı nasıl hesaplanır? (calisan, güven 0.616) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı

**Doğrulama v1 (ayar seti, iyimser): ilk sırada gelmeyenler (son sürüm)** (0)


**Doğrulama v1 (ayar seti, iyimser): İlk sürüm hataları** (5)

- YANLIŞ RED: VPN bağlantım her gün akşam kendiliğinden kopuyor (güven 0.277)
- EKSİK CEVAP: Bilgisayarıma Spotify yükleyebilir miyim? (güven 0.585) -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'na yüklenmelidir [1].
- YANLIŞ RED: Laptopumu düşürdüm, ekranı kırıldı (güven 0.25)
- YANLIŞ RED: Rafların olduğu bölümde baret takmak şart mı? (güven 0.2)
- YANLIŞ RED: Vardiya çizelgesi ne zaman belli oluyor? (güven 0.33)

**Doğrulama v1 (ayar seti, iyimser): İkinci sürüm hataları** (0)


**Geliştirme (ayar seti, iyimser): ilk sırada gelmeyenler (son sürüm)** (0)


**Geliştirme (ayar seti, iyimser): İlk sürüm hataları** (2)

- YANLIŞ RED: VPN programını nereden kurarım? (güven 0.273)
- YANLIŞ RED: Depo personelinin maaş aralığı nedir? (güven 0.328)

**Geliştirme (ayar seti, iyimser): İkinci sürüm hataları** (1)

- YANLIŞ RED: Gece vardiyasında ek ödeme alıyor muyuz? (güven 0.256)

