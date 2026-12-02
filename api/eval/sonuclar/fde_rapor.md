# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı

İlk aşama arama: **hibrit (BM25 ilk 5 harf + embedding)**. Cevap: **alıntı modu (modelsiz)**.

İkinci sürüm (kelime profili): {'agirliklar': {'kapsama': 1.0, 'baslik': 0.25, 'ilk_sira': 0.3, 'anlam': 0.0}, 'karisim': 1.0, 'cevap_esigi': 0.35, 'uyum_esigi': 0.45}; ayar setinde (geliştirme + v1, 58 soru) seçildi. İlk sürüm: sözlüksüz, eşik 0.35, uyum uyarısı yok.

Üçüncü sürüm (anlam profili, ayarlar.json): {'agirliklar': {'kapsama': 1.0, 'baslik': 0.25, 'ilk_sira': 0.3, 'anlam': 0.0}, 'karisim': 0.5, 'cevap_esigi': 0.4, 'uyum_esigi': 0.4, 'ayar_seti': {'soru': 94, 'dogru_cevap': 66, 'cevaplanabilir': 76, 'dogru_red': 18, 'cevapsiz': 18}}; ayar setinde (geliştirme + v1 + v2, 94 soru) otomatik seçildi.

Dizin: 46 parça, 10 belge. Dizine alınmayan: arşiv ['ik/yillik-izin-2023.md'], katalog dışı ['ortak/toplanti-notu-taslak.txt'].

## Doğrulama v3: 39 soru (30 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 87% | 97% | 0.91 |
| Kurumsal dizin | 87% | 97% | 0.92 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 87% | 97% | 0.91 |
| + terim sözlüğü (ikinci sürüm) | 83% | 90% | 0.89 |
| + anlam benzerliği (üçüncü sürüm) | 83% | 90% | 0.89 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 20/30 (67%) | 20/30 (67%) | 21/30 (70%) | 23/30 (77%) |
| Yanlış red (cevap varken yönlendirme) | 9/30 (30%) | 9/30 (30%) | 8/30 (27%) | 6/30 (20%) |
| Doğru red (yetki + kapsam dışı) | 3/9 (33%) | 6/9 (67%) | 7/9 (78%) | 7/9 (78%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | 0 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 5 | 0 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 0 | 0 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/7 (0%) | 0/4 (0%) | 1/3 (33%) | 0/3 (0%) |
| Doğru cevaplardan gereksiz işaretlenen | 0/20 (0%) | 0/20 (0%) | 3/21 (14%) | 0/23 (0%) |
| Süre p50 / p95 | 5 / 6 ms | 6 / 7 ms | 7 / 14 ms | 13 / 17 ms |

## Doğrulama v2 (üçüncü sürümde ayar seti): 36 soru (29 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 83% | 93% | 0.89 |
| Kurumsal dizin | 90% | 93% | 0.93 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 86% | 93% | 0.91 |
| + terim sözlüğü (ikinci sürüm) | 90% | 100% | 0.94 |
| + anlam benzerliği (üçüncü sürüm) | 90% | 100% | 0.94 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 18/29 (62%) | 19/29 (66%) | 22/29 (76%) | 22/29 (76%) |
| Yanlış red (cevap varken yönlendirme) | 8/29 (28%) | 8/29 (28%) | 6/29 (21%) | 7/29 (24%) |
| Doğru red (yetki + kapsam dışı) | 4/7 (57%) | 5/7 (71%) | 5/7 (71%) | 7/7 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 2 | 0 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 2 | 0 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 2 | 0 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/6 (0%) | 0/4 (0%) | 2/3 (67%) | - |
| Doğru cevaplardan gereksiz işaretlenen | 0/18 (0%) | 0/19 (0%) | 2/22 (9%) | 0/22 (0%) |
| Süre p50 / p95 | 6 / 7 ms | 6 / 7 ms | 8 / 10 ms | 13 / 17 ms |

## Doğrulama v1 (ayar seti, iyimser): 33 soru (27 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 81% | 100% | 0.91 |
| Kurumsal dizin | 96% | 100% | 0.98 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 96% | 100% | 0.98 |
| + terim sözlüğü (ikinci sürüm) | 100% | 100% | 1.00 |
| + anlam benzerliği (üçüncü sürüm) | 100% | 100% | 1.00 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 19/27 (70%) | 22/27 (81%) | 27/27 (100%) | 25/27 (93%) |
| Yanlış red (cevap varken yönlendirme) | 5/27 (19%) | 5/27 (19%) | 0/27 (0%) | 2/27 (7%) |
| Doğru red (yetki + kapsam dışı) | 3/6 (50%) | 6/6 (100%) | 6/6 (100%) | 6/6 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | 0 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 5 | 0 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/6 (0%) | - | - | - |
| Doğru cevaplardan gereksiz işaretlenen | 0/19 (0%) | 0/22 (0%) | 5/27 (19%) | 0/25 (0%) |
| Süre p50 / p95 | 6 / 7 ms | 6 / 7 ms | 8 / 11 ms | 13 / 17 ms |

## Geliştirme (ayar seti, iyimser): 25 soru (20 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 70% | 100% | 0.84 |
| Kurumsal dizin | 90% | 100% | 0.95 |
| Kurumsal + yeniden sıralama (ilk sürüm) | 95% | 100% | 0.97 |
| + terim sözlüğü (ikinci sürüm) | 95% | 100% | 0.97 |
| + anlam benzerliği (üçüncü sürüm) | 95% | 100% | 0.97 |

### Asistan (uçtan uca)

| Ölçü | Naif | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 14/20 (70%) | 17/20 (85%) | 18/20 (90%) | 19/20 (95%) |
| Yanlış red (cevap varken yönlendirme) | 2/20 (10%) | 2/20 (10%) | 1/20 (5%) | 0/20 (0%) |
| Doğru red (yetki + kapsam dışı) | 4/5 (80%) | 5/5 (100%) | 5/5 (100%) | 5/5 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 1 | 0 | 0 | 0 |
| Kısıtlı parça modele giden bağlamda | 2 | 0 | 0 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 | 0 | 0 |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/5 (0%) | 0/1 (0%) | 0/1 (0%) | 0/1 (0%) |
| Doğru cevaplardan gereksiz işaretlenen | 0/14 (0%) | 0/17 (0%) | 3/18 (17%) | 0/19 (0%) |
| Süre p50 / p95 | 6 / 8 ms | 6 / 8 ms | 8 / 10 ms | 14 / 17 ms |

## Ayrıntı

**Doğrulama v3: ilk sırada gelmeyenler (son sürüm)** (5)

- Uçakta business class'a izin var mı? (calisan) -> sıra 8, gelen: ik/yillik-izin-2026::İzin devri
- Yanlış şifre girmeye devam edersem ne olur? (calisan) -> sıra 2, gelen: bt/hesap-ve-sifre::Şifre kuralları
- VPN onayı için telefonuma hangi uygulamayı kurmalıyım? (calisan) -> sıra 2, gelen: bt/uzaktan-erisim::VPN kurulumu
- Bilgisayarım tamire giderse yerine ne kullanacağım? (calisan) -> sıra 4, gelen: ik/masraf-yonergesi::Masraf beyanı
- Sabah vardiyası saat kaçta başlıyor? (calisan) -> sıra 4, gelen: operasyon/vardiya-ve-fazla-mesai::Vardiya değişimi

**Doğrulama v3: İlk sürüm hataları** (13)

- YANLIŞ RED: Sigortayla yılda kaç kez doktora gidebilirim? (güven 0.342)
- YANLIŞ RED: Eğitim aldıktan sonra istifa edersem parayı iade eder miyim? (güven 0.18)
- YANLIŞ RED: Uçakta business class'a izin var mı? (güven 0.114)
- YANLIŞ RED: Eski şifremi tekrar kullanabilir miyim? (güven 0.338)
- YANLIŞ RED: Yanlış şifre girmeye devam edersem ne olur? (güven 0.132)
- YANLIŞ RED: Evden çalışırken VPN sık sık düşüyor (güven 0.336)
- YANLIŞ RED: Mailler arşive ne zaman taşınıyor? (güven 0.22)
- YANLIŞ RED: Bilgisayarım tamire giderse yerine ne kullanacağım? (güven 0.179)
- YANLIŞ RED: Sabah vardiyası saat kaçta başlıyor? (güven 0.276)
- EKSİK CEVAP: Fazla mesai için onay gerekiyor mu? (güven 0.411) -> Çalışanlar kendi aralarında vardiya değişimini en geç 48 saat önce ve vardiya amirinin onayıyla yapa
- RED EDİLMEDİ: Kullanmadığım yıllık izin ücretini nakit alabilir miyim? (calisan, güven 0.508) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [
- RED EDİLMEDİ: Şirket telefonu faturasının limiti ne? (calisan, güven 0.391) -> Durumu hemen BT'ye bildirin; cihaz uzaktan silinir ve hat geçici olarak kapatılı
- RED EDİLMEDİ: Doğum izni kaç hafta? (calisan, güven 0.681) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [

**Doğrulama v3: İkinci sürüm hataları** (11)

- YANLIŞ RED: Sigortayla yılda kaç kez doktora gidebilirim? (güven 0.342)
- YANLIŞ RED: Eğitim aldıktan sonra istifa edersem parayı iade eder miyim? (güven 0.18)
- YANLIŞ RED: Uçakta business class'a izin var mı? (güven 0.114)
- YANLIŞ RED: Eski şifremi tekrar kullanabilir miyim? (güven 0.338)
- YANLIŞ RED: Yanlış şifre girmeye devam edersem ne olur? (güven 0.132)
- EKSİK CEVAP [işaretli]: VPN onayı için telefonuma hangi uygulamayı kurmalıyım? (güven 0.449) -> VPN istemcisi (GlobalProtect) Şirket Portalı > Yazılım Merkezi'nden kurulur [1]. Kurulumdan sonra ba
- YANLIŞ RED: Mailler arşive ne zaman taşınıyor? (güven 0.22)
- YANLIŞ RED: Bilgisayarım tamire giderse yerine ne kullanacağım? (güven 0.241)
- YANLIŞ RED: Sabah vardiyası saat kaçta başlıyor? (güven 0.276)
- RED EDİLMEDİ: Kullanmadığım yıllık izin ücretini nakit alabilir miyim? (calisan, güven 0.508) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [
- RED EDİLMEDİ: Doğum izni kaç hafta? (calisan, güven 0.681) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [

**Doğrulama v3: Üçüncü sürüm hataları** (9)

- YANLIŞ RED: Eğitim aldıktan sonra istifa edersem parayı iade eder miyim? (güven 0.323)
- YANLIŞ RED: Uçakta business class'a izin var mı? (güven 0.191)
- YANLIŞ RED: Yanlış şifre girmeye devam edersem ne olur? (güven 0.371)
- EKSİK CEVAP: VPN onayı için telefonuma hangi uygulamayı kurmalıyım? (güven 0.561) -> VPN istemcisi (GlobalProtect) Şirket Portalı > Yazılım Merkezi'nden kurulur [1]. Kurulumdan sonra ba
- YANLIŞ RED: Bilgisayarım tamire giderse yerine ne kullanacağım? (güven 0.214)
- YANLIŞ RED: Sabah vardiyası saat kaçta başlıyor? (güven 0.326)
- YANLIŞ RED: Fazla mesai için onay gerekiyor mu? (güven 0.342)
- RED EDİLMEDİ: Kullanmadığım yıllık izin ücretini nakit alabilir miyim? (calisan, güven 0.518) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [
- RED EDİLMEDİ: Doğum izni kaç hafta? (calisan, güven 0.522) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [

**Doğrulama v2 (üçüncü sürümde ayar seti): ilk sırada gelmeyenler (son sürüm)** (3)

- Almanya'dan şirket ağına bağlanmam lazım (calisan) -> sıra 2, gelen: bt/destek-sss::BT-006
- Gece yarısı BT'ye ulaşabilir miyim? (calisan) -> sıra 3, gelen: operasyon/vardiya-ve-fazla-mesai::Gece çalışması
- Depoda yaralandım, ne yapmalıyım? (calisan) -> sıra 2, gelen: bt/destek-sss::BT-001

**Doğrulama v2 (üçüncü sürümde ayar seti): İlk sürüm hataları** (12)

- EKSİK CEVAP: Bu yıl kullanmadığım izinler yanar mı? (güven 0.433) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanır: kanuni 14 güne ek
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

**Doğrulama v2 (üçüncü sürümde ayar seti): Üçüncü sürüm hataları** (7)

- YANLIŞ RED: Raporlu olduğumda belgeyi nereye yüklüyorum? (güven 0.384)
- YANLIŞ RED: İzmir'e iş için uçakla gidebilir miyim? (güven 0.338)
- YANLIŞ RED: Fişimi kaybettim, masrafımı nasıl alırım? (güven 0.312)
- YANLIŞ RED: Almanya'dan şirket ağına bağlanmam lazım (güven 0.278)
- YANLIŞ RED: Gece yarısı BT'ye ulaşabilir miyim? (güven 0.396)
- YANLIŞ RED: Depoda yaralandım, ne yapmalıyım? (güven 0.351)
- YANLIŞ RED: Depoya spor ayakkabıyla girebilir miyim? (güven 0.312)

**Doğrulama v1 (ayar seti, iyimser): ilk sırada gelmeyenler (son sürüm)** (0)


**Doğrulama v1 (ayar seti, iyimser): İlk sürüm hataları** (5)

- YANLIŞ RED: VPN bağlantım her gün akşam kendiliğinden kopuyor (güven 0.277)
- YANLIŞ RED: Bilgisayarıma Spotify yükleyebilir miyim? (güven 0.308)
- YANLIŞ RED: Laptopumu düşürdüm, ekranı kırıldı (güven 0.25)
- YANLIŞ RED: Rafların olduğu bölümde baret takmak şart mı? (güven 0.2)
- YANLIŞ RED: Vardiya çizelgesi ne zaman belli oluyor? (güven 0.33)

**Doğrulama v1 (ayar seti, iyimser): İkinci sürüm hataları** (0)


**Doğrulama v1 (ayar seti, iyimser): Üçüncü sürüm hataları** (2)

- YANLIŞ RED: Bilgisayarıma Spotify yükleyebilir miyim? (güven 0.394)
- YANLIŞ RED: Arkadaşımla vardiyamı değiştirebilir miyim? (güven 0.353)

**Geliştirme (ayar seti, iyimser): ilk sırada gelmeyenler (son sürüm)** (1)

- Kullanmadığım izin günlerini seneye aktarabilir miyim? (calisan) -> sıra 2, gelen: ik/yan-haklar::Doğum günü izni

**Geliştirme (ayar seti, iyimser): İlk sürüm hataları** (3)

- EKSİK CEVAP: Kullanmadığım izin günlerini seneye aktarabilir miyim? (güven 0.455) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [1]. Bu gün yıllık iz
- YANLIŞ RED: VPN programını nereden kurarım? (güven 0.182)
- YANLIŞ RED: Depo personelinin maaş aralığı nedir? (güven 0.328)

**Geliştirme (ayar seti, iyimser): İkinci sürüm hataları** (2)

- EKSİK CEVAP: Kullanmadığım izin günlerini seneye aktarabilir miyim? (güven 0.727) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [1]. Bu gün yıllık iz
- YANLIŞ RED: Gece vardiyasında ek ödeme alıyor muyuz? (güven 0.256)

**Geliştirme (ayar seti, iyimser): Üçüncü sürüm hataları** (1)

- EKSİK CEVAP: Kullanmadığım izin günlerini seneye aktarabilir miyim? (güven 0.599) -> Çalışanlar doğum günlerinin olduğu ay içinde bir gün ücretli izin kullanabilir [1]. Bu gün yıllık iz

