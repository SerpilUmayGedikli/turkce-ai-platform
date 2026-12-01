# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı

İlk aşama arama: **BM25 ilk 5 harf (embedding yüklenemedi)**. Cevap: **alıntı modu (modelsiz)**.

İkinci sürüm ayarları: yeniden sıralama {'kapsama': 1.0, 'baslik': 0.25, 'ilk_sira': 0.3, 'anlam': 0.0}, cevap eşiği 0.35, uyum uyarısı eşiği 0.45; ayar setinde (geliştirme + v1, 58 soru) seçildi. İlk sürüm: sözlüksüz, eşik 0.35, uyum uyarısı yok.

Dizin: 46 parça, 10 belge. Dizine alınmayan: arşiv ['ik/yillik-izin-2023.md'], katalog dışı ['ortak/toplanti-notu-taslak.txt'].

## Doğrulama v2: 36 soru (29 cevaplanabilir)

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

## Doğrulama v1 (ayar setine dönüştü, iyimser): 33 soru (27 cevaplanabilir)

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

**Doğrulama v2: ilk sırada gelmeyenler (ikinci sürüm)** (2)

- Almanya'dan şirket ağına bağlanmam lazım (calisan) -> sıra 3, gelen: bt/destek-sss::BT-006
- Gece yarısı BT'ye ulaşabilir miyim? (calisan) -> sıra 4, gelen: operasyon/vardiya-ve-fazla-mesai::Gece çalışması

**Doğrulama v2: İlk sürüm hataları** (13)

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

**Doğrulama v2: İkinci sürüm hataları** (9)

- YANLIŞ RED: Raporlu olduğumda belgeyi nereye yüklüyorum? (güven 0.25)
- YANLIŞ RED: İzmir'e iş için uçakla gidebilir miyim? (güven 0.302)
- YANLIŞ RED: Fişimi kaybettim, masrafımı nasıl alırım? (güven 0.176)
- EKSİK CEVAP [işaretli]: Almanya'dan şirket ağına bağlanmam lazım (güven 0.397) -> Terminali yeniden başlatın ve PSL-DEPO ağını seçin [1]. Sorun sürerse vardiya amiri üzerinden talep 
- YANLIŞ RED: Gece yarısı BT'ye ulaşabilir miyim? (güven 0.257)
- YANLIŞ RED: Depoda yaralandım, ne yapmalıyım? (güven 0.333)
- YANLIŞ RED: Depoya spor ayakkabıyla girebilir miyim? (güven 0.25)
- RED EDİLMEDİ [işaretli]: Performansı yüksek olanlara ek zam ne kadar? (ik, güven 0.381) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı
- RED EDİLMEDİ: Kıdem tazminatı nasıl hesaplanır? (calisan, güven 0.616) -> Kıdemi 1 ile 5 yıl arasında olan çalışanlar yılda 16 iş günü yıllık izin kullanı

**Doğrulama v1 (ayar setine dönüştü, iyimser): ilk sırada gelmeyenler (ikinci sürüm)** (0)


**Doğrulama v1 (ayar setine dönüştü, iyimser): İlk sürüm hataları** (5)

- YANLIŞ RED: VPN bağlantım her gün akşam kendiliğinden kopuyor (güven 0.277)
- EKSİK CEVAP: Bilgisayarıma Spotify yükleyebilir miyim? (güven 0.585) -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'na yüklenmelidir [1].
- YANLIŞ RED: Laptopumu düşürdüm, ekranı kırıldı (güven 0.25)
- YANLIŞ RED: Rafların olduğu bölümde baret takmak şart mı? (güven 0.2)
- YANLIŞ RED: Vardiya çizelgesi ne zaman belli oluyor? (güven 0.33)

**Doğrulama v1 (ayar setine dönüştü, iyimser): İkinci sürüm hataları** (0)


**Geliştirme (ayar seti, iyimser): ilk sırada gelmeyenler (ikinci sürüm)** (0)


**Geliştirme (ayar seti, iyimser): İlk sürüm hataları** (2)

- YANLIŞ RED: VPN programını nereden kurarım? (güven 0.273)
- YANLIŞ RED: Depo personelinin maaş aralığı nedir? (güven 0.328)

**Geliştirme (ayar seti, iyimser): İkinci sürüm hataları** (1)

- YANLIŞ RED: Gece vardiyasında ek ödeme alıyor muyuz? (güven 0.256)

