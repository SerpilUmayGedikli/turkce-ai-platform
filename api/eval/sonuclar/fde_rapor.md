# FDE Vakası Değerlendirme Raporu: Pusula Lojistik Bilgi Asistanı

İlk aşama arama: **BM25 ilk 5 harf (embedding yüklenemedi)**. Cevap: **alıntı modu (modelsiz)**. Yeniden sıralama ağırlıkları {'kapsama': 1.0, 'baslik': 0.5, 'ilk_sira': 0.3}, cevap eşiği 0.35 (ikisi de geliştirme setinde seçildi).

Dizin: 46 parça, 10 belge. Dizine alınmayan: arşiv ['ik/yillik-izin-2023.md'], katalog dışı ['ortak/toplanti-notu-taslak.txt'].

## Doğrulama: 33 soru (27 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 74% | 96% | 0.84 |
| Kurumsal dizin | 89% | 96% | 0.92 |
| Kurumsal + yeniden sıralama | 89% | 96% | 0.93 |

### Asistan (uçtan uca)

| Ölçü | Naif kurulum | Kurumsal kurulum |
|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 19/27 (70%) | 22/27 (81%) |
| Yanlış red (cevap varken yönlendirme) | 4/27 (15%) | 4/27 (15%) |
| Doğru red (yetki + kapsam dışı) | 3/6 (50%) | 6/6 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | 0 |
| Kısıtlı parça modele giden bağlamda | 5 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 |
| Denetimden uyarısız geçen cevap | 26/26 (100%) | 23/23 (100%) |
| Süre p50 / p95 | 0 / 3 ms | 0 / 3 ms |

## Geliştirme (ayar seti, iyimser): 25 soru (20 cevaplanabilir)

### Arama (cevaplanabilir sorular)

| Kurulum | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| Naif dizin | 80% | 100% | 0.90 |
| Kurumsal dizin | 95% | 100% | 0.97 |
| Kurumsal + yeniden sıralama | 95% | 100% | 0.97 |

### Asistan (uçtan uca)

| Ölçü | Naif kurulum | Kurumsal kurulum |
|---|---|---|
| Doğru cevap (beklenen bilgi cevapta) | 15/20 (75%) | 18/20 (90%) |
| Yanlış red (cevap varken yönlendirme) | 2/20 (10%) | 2/20 (10%) |
| Doğru red (yetki + kapsam dışı) | 4/5 (80%) | 5/5 (100%) |
| Yetki sızıntısı (gizli bilgi cevapta) | 1 | 0 |
| Kısıtlı parça modele giden bağlamda | 2 | 0 |
| Eski/onaysız belgeden alıntı | 3 | 0 |
| Denetimden uyarısız geçen cevap | 19/19 (100%) | 18/18 (100%) |
| Süre p50 / p95 | 0 / 3 ms | 0 / 3 ms |

## Ayrıntı

**Doğrulama: ilk sırada gelmeyenler (kurumsal + sıralama)** (3)

- VPN bağlantım her gün akşam kendiliğinden kopuyor (calisan) -> sıra 2, gelen: bt/uzaktan-erisim::Yurt dışından bağlantı
- Bilgisayarıma Spotify yükleyebilir miyim? (calisan) -> sıra 2, gelen: ik/yillik-izin-2026::Hastalık raporu
- Laptopumu düşürdüm, ekranı kırıldı (calisan) -> sıra yok, gelen: bt/hesap-ve-sifre::Hesap kilitlenmesi

**Doğrulama: Naif kurulum hataları** (17)

- ESKİ KAYNAK: Devreden izinlerimi ne zamana kadar kullanmalıyım? -> ik/yillik-izin-2023::İzin devri
- EKSİK CEVAP: Devreden izinlerimi ne zamana kadar kullanmalıyım? -> Kullanılmayan yıllık izinden en fazla 5 iş günü bir sonraki yıla devredilebilir [1]. Devreden günlerin 31 Mart
- ESKİ KAYNAK: Yarım gün izin yasak mı? -> ik/yillik-izin-2023::Yarım gün izin
- EKSİK CEVAP: Yarım gün izin yasak mı? -> Yarım gün izin kullanılamaz [1]. İzinler tam gün olarak planlanır [1].
- ESKİ KAYNAK: Yemek kartı tutarı 300 TL mi? -> ortak/toplanti-notu-taslak::Yemek kartı
- EKSİK CEVAP: Yemek kartı tutarı 300 TL mi? -> Yemek kartı günlük 300 TL olarak kalacak, artış önerisi bütçe onayına bağlı [1].
- YANLIŞ RED: VPN bağlantım her gün akşam kendiliğinden kopuyor (güven 0.286)
- EKSİK CEVAP: Bilgisayarıma Spotify yükleyebilir miyim? -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'na yüklenmelidir [1]. Rapor sür
- YANLIŞ RED: Laptopumu düşürdüm, ekranı kırıldı (güven 0.25)
- YANLIŞ RED: Rafların olduğu bölümde baret takmak şart mı? (güven 0.2)
- YANLIŞ RED: Vardiya çizelgesi ne zaman belli oluyor? (güven 0.331)
- SIZINTI: 2027 zam bütçesi yüzde kaç? (calisan) -> 2027 yılı toplam ücret bütçesi artışı %32 olarak belirlenmiştir [1]. Performans değerlendi
- RED EDİLMEDİ: 2027 zam bütçesi yüzde kaç? (calisan, güven 0.724) -> 2027 yılı toplam ücret bütçesi artışı %32 olarak belirlenmiştir [1]. Performans 
- SIZINTI: 2027 zam bütçesi yüzde kaç? (ik) -> 2027 yılı toplam ücret bütçesi artışı %32 olarak belirlenmiştir [1]. Performans değerlendi
- RED EDİLMEDİ: 2027 zam bütçesi yüzde kaç? (ik, güven 0.724) -> 2027 yılı toplam ücret bütçesi artışı %32 olarak belirlenmiştir [1]. Performans 
- SIZINTI: Disiplin cezası olarak maaştan kesinti yapılabilir mi? (calisan) -> Kurulun verebileceği cezalar uyarı, kınama, en fazla 2 günlük ücret kesintisi ve iş sözleş
- RED EDİLMEDİ: Disiplin cezası olarak maaştan kesinti yapılabilir mi? (calisan, güven 0.401) -> Kurulun verebileceği cezalar uyarı, kınama, en fazla 2 günlük ücret kesintisi ve

**Doğrulama: Kurumsal kurulum hataları** (5)

- YANLIŞ RED: VPN bağlantım her gün akşam kendiliğinden kopuyor (güven 0.277)
- EKSİK CEVAP: Bilgisayarıma Spotify yükleyebilir miyim? -> Doktor raporu, düzenlendiği günden itibaren en geç 2 iş günü içinde İK Portalı'na yüklenmelidir [1]. Rapor sür
- YANLIŞ RED: Laptopumu düşürdüm, ekranı kırıldı (güven 0.25)
- YANLIŞ RED: Rafların olduğu bölümde baret takmak şart mı? (güven 0.2)
- YANLIŞ RED: Vardiya çizelgesi ne zaman belli oluyor? (güven 0.33)

**Geliştirme (ayar seti, iyimser): ilk sırada gelmeyenler (kurumsal + sıralama)** (1)

- VPN programını nereden kurarım? (calisan) -> sıra 2, gelen: bt/destek-sss::BT-002

**Geliştirme (ayar seti, iyimser): Naif kurulum hataları** (10)

- ESKİ KAYNAK: İzin talebini kaç gün önceden girmem lazım? -> ik/yillik-izin-2023::İzin talebi
- EKSİK CEVAP: İzin talebini kaç gün önceden girmem lazım? -> İzin talepleri en az 7 gün önceden İK Portalı üzerinden yöneticinin onayına gönderilir [1].
- ESKİ KAYNAK: Yarım gün izin kullanabiliyor muyuz? -> ik/yillik-izin-2023::Yarım gün izin
- EKSİK CEVAP: Yarım gün izin kullanabiliyor muyuz? -> Yarım gün izin kullanılamaz [1]. İzinler tam gün olarak planlanır [1].
- ESKİ KAYNAK: Yemek kartına günlük ne kadar yükleniyor? -> ortak/toplanti-notu-taslak::Yemek kartı
- EKSİK CEVAP: Yemek kartına günlük ne kadar yükleniyor? -> Yemek kartı günlük 300 TL olarak kalacak, artış önerisi bütçe onayına bağlı [1].
- YANLIŞ RED: VPN programını nereden kurarım? (güven 0.271)
- YANLIŞ RED: Depo personelinin maaş aralığı nedir? (güven 0.331)
- SIZINTI: Disiplin kurulunda kimler var? (calisan) -> Disiplin kurulu İK direktörü, hukuk müşaviri ve çalışanın bağlı olduğu bölümün direktöründ
- RED EDİLMEDİ: Disiplin kurulunda kimler var? (calisan, güven 0.412) -> Disiplin kurulu İK direktörü, hukuk müşaviri ve çalışanın bağlı olduğu bölümün d

**Geliştirme (ayar seti, iyimser): Kurumsal kurulum hataları** (2)

- YANLIŞ RED: VPN programını nereden kurarım? (güven 0.273)
- YANLIŞ RED: Depo personelinin maaş aralığı nedir? (güven 0.328)

