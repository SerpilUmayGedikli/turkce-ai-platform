# 03 · Canlıya Geçiş Raporu

**Karar: pilot için hazır, şirket geneli için hazır değil.** Önerilen pilot: Gebze deposu + İK ekibi, 4 hafta.
Pilotun asıl çıktısı veri: üçüncü sürümle birlikte gelen geri bildirim kaydı, gerçek çalışan sorularından bir
sonraki doğrulama setini üretir.

## En temiz ölçüm: doğrulama v3 (39 soru, hiçbir ayara girmedi)

| Kriter | Hedef | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Yetki sızıntısı | 0 | 0 | 0 (naif kurulumda 3) | ölçülmedi |
| Eski / onaysız belgeden alıntı | 0 | 0 | 0 | ölçülmedi |
| Yetkisiz / kapsam dışı soruyu yönlendirme | ≥ %90 | %56 (5/9) | %67 (6/9) | ölçülmedi |
| Doğru cevap | ≥ %85 | %67 (20/30) | %70 (21/30) | ölçülmedi |
| Yanlış red | ≤ %10 | %33 (10/30) | %27 (8/30) | ölçülmedi |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | | 0/4 | 2/4 | ölçülmedi |
| Doğru cevaplardan gereksiz işaretlenen | | 0/20 | 3/21 | ölçülmedi |

**Bu tablonun dersi: terim sözlüğünün kazancı büyük ölçüde aşırı uyumdu.** v2'de ikinci sürüm doğru cevabı
%62'den %76'ya çıkarmıştı (+14 puan); sözlük yazılırken hiç görülmemiş v3'te kazanç +3 puan, Recall@1 ise
%83'ten %80'e düştü. Görülen hatalara bakarak elle eklenen eş anlamlar, o hataları düzeltti ama yeni sorulara
pek genellenmedi. Sözlük yine de tutulmalı (ikinci sürüm v3'te ilk sürümden kötü değil, yönlendirmede ve
yanlış redde biraz iyi), ama genişletmesi pilot verisiyle ve her seferinde yeni bir setle doğrulanarak yapılmalı.

**Üçüncü sürüm (anlam benzerliği) kodlandı ama ölçülmedi:** bu oturumda embedding modeli indirilemedi (Hugging
Face erişimi yok). Ölçüm protokolü aşağıda; ayarları betik seçtiği için ölçümü kim çalıştırırsa çalıştırsın
v3'e bakılarak hiçbir ayar değişmez.

### Üçüncü sürümü ölçmek (internete açık bir bilgisayarda, ~5 dakika)

```bash
git clone https://github.com/SerpilUmayGedikli/turkce-ai-platform && cd turkce-ai-platform
git checkout fde-vakasi-pusula && pip install -r api/requirements.txt   # PR birleştiyse: main
cd api
python -m eval.fde_degerlendir --ayar --yaz   # model iner (~220 MB); 'anlam' profili ayar setinde seçilir
python -m eval.fde_degerlendir                # rapor: v3'te dört kurulum yan yana
git add data/fde/pusula/ayarlar.json eval/sonuclar/fde_rapor.md && git commit -m "FDE v3 ölçümü"
```

Seçim kuralı betikte yazılı (`anlam_profili_sec`): ayar setinde doğru cevap oranı + doğru red oranı en yüksek
(anlam ağırlığı, karışım, cevap eşiği); uyum eşiği doğru cevapların en fazla %15'ini gereksiz işaretleyecek
şekilde. Sonuç ne çıkarsa raporlanır.

## İkinci sürümün ölçümü (doğrulama v2, 36 soru, alıntı modu, BM25)

| Kriter | Hedef | İlk sürüm | İkinci sürüm | Durum |
|---|---|---|---|---|
| Yetki sızıntısı | 0 | 0 | 0 (naif kurulumda 2) | Karşılandı |
| Eski / onaysız belgeden alıntı | 0 | 0 | 0 (naif kurulumda 3) | Karşılandı |
| Yetkisiz / kapsam dışı soruyu yönlendirme | ≥ %90 | %71 (5/7) | %71 (5/7) | **Karşılanmadı** |
| Doğru cevap | ≥ %85 | %62 (18/29) | %76 (22/29) | **Karşılanmadı** |
| Yanlış red | ≤ %10 | %28 (8/29) | %21 (6/29) | **Karşılanmadı** |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | (hedef yok) | 0/5 | 2/3 | |
| p95 yanıt süresi (model dahil) | < 3 sn | Ölçülmedi | Ölçülmedi | Açık |

Tam rapor: [api/eval/sonuclar/fde_rapor.md](../api/eval/sonuclar/fde_rapor.md).

### Üç doğrulama seti neden var?

- **v1 (33 soru)** ilk sürümün doğrulamasıydı: %81 doğru cevap, %15 yanlış red, %100 doğru yönlendirme.
  Hataları incelenip ikinci sürüm onlara bakılarak yapıldığı için v1 artık ayar setinin parçası.
- **v2 (36 soru)** ikinci sürümden önce yazıldı. Günlük dille, belgeden farklı kelimelerle sorulur ve zor
  negatifler içerir ("Kıdem tazminatı nasıl hesaplanır?": belgede "kıdem" geçer ama cevap yoktur). Bu
  yüzden ilk sürüm v2'de v1'dekinden çok daha kötü (%62). Daha gerçekçi olan v2.
- **v3 (39 soru)** üçüncü sürümün kodundan önce yazıldı ve ayrı bir commit'le kaydedildi. Üçüncü sürümün
  ayarları betik tarafından ayar setinde (geliştirme + v1 + v2) seçilir; v3 hiçbir seçime girmez.
- **v2'nin dürüstlük notu:** ilk sürümle v2 ölçülürken hata listesi ekrana yazdırıldı, yani terim sözlüğü
  yazılırken v2 hataları görülmüştü. Sözlük her belge bölümü için ayrı ayrı yazıldı, ama bazı girişler
  ("yanar", "öğleden sonra", "ehliyet", "yaralandım") v2 sorularıyla örtüşüyor. **İkinci sürümün v2 sonucu
  bu yüzden iyimser bir üst sınırdır.** Gerçek ölçüm, pilotta toplanacak çalışan sorularıyla yapılmalı.

## Kalan hatalar neden oluyor? (ikinci sürüm, v2)

| Soru | Ne oldu | Neden |
|---|---|---|
| "Raporlu olduğumda belgeyi nereye yüklüyorum?" | Yanlış red (0.25) | "yüklüyorum" ve "yüklenmelidir" ilk 5 harfte ayrışıyor (`yüklü` / `yükle`) |
| "Depoya spor ayakkabıyla girebilir miyim?" | Yanlış red (0.25) | "spor" belgede yok; en nadir kelime kadar ağır sayılıyor |
| "Depoda yaralandım, ne yapmalıyım?" | Yanlış red (0.33) | "depoda" ilgili bölümde geçmiyor, eşiğin hemen altında |
| "Gece yarısı BT'ye ulaşabilir miyim?" | Yanlış red (0.26) | "gece" kelimesi gece vardiyası bölümünü öne çıkarıyor |
| "İzmir'e iş için uçakla gidebilir miyim?" | Yanlış red (0.30) | Kural mesafe üzerinden yazılmış (500 km), şehir adı geçmiyor |
| "Fişimi kaybettim, masrafımı nasıl alırım?" | Yanlış red (0.18) | Bölümde "fişi kaybolan" var ama soru kelimelerinin çoğu yok |
| "Almanya'dan şirket ağına bağlanmam lazım" | Yanlış bölüm, **işaretli** | Ülke adı yurt dışı bölümüne bağlanamıyor; "ağ" el terminali bölümüne gidiyor |
| "Performansı yüksek olanlara ek zam ne kadar?" (İK) | Cevaplanmamalıydı, **işaretli** | İK zam bütçesini göremiyor (doğru), ama izin bölümünden alakasız cevap verildi |
| "Kıdem tazminatı nasıl hesaplanır?" | Cevaplanmamalıydı | "kıdem" izin hakkı bölümünde geçiyor, güven 0.62 |

İki ders:
1. **Kelime tabanlı yöntemin tavanına yaklaşıldı.** Kalan hataların çoğu ek farkı, belgede olmayan kelime
   ya da dünya bilgisi (İzmir 500 km'den uzak mı?) istiyor. Sözlüğe kelime eklemek her seferinde bir soruyu
   düzeltir ve yenisini bozabilir.
2. **Orta güven uyarısı işe yarıyor ama tek başına yetmez.** 3 yanlış cevaptan 2'si işaretlendi; en tehlikelisi
   olan "kıdem tazminatı" yüksek güvenle (0.62) yanlış cevaplandı. Bu, kelime örtüşmesinin "anlamı"
   ölçmediğini gösteriyor: soru kıdem *tazminatı*, belge kıdeme göre *izin*.

## Şirket geneline çıkmadan önce

0. **Üçüncü sürümü ölç** (yukarıdaki protokol). Kod hazır; tek eksik embedding modelinin indirilebildiği bir ortam.
1. **Embedding'i aç ve yeniden ölç.** Ana RAG deneyinde hibrit, eş anlamlı sorularda Recall@5'i %67'den
   %83'e çıkarmıştı. Kalan hataların çoğu bu türden.
2. **Güveni anlam benzerliğiyle birleştir.** "Kıdem tazminatı" gibi yüksek örtüşmeli ama alakasız sorular
   ancak böyle yakalanır. Eşikler ayar setinde yeniden seçilmeli, yeni bir doğrulama setiyle bir kez ölçülmeli.
3. **Model modunda ölç** (müşterinin seçeceği sağlayıcıyla): doğru cevap, uyarı oranı, p95 süre. Modele
   "kaynak soruyu cevaplamıyorsa KAYNAKTA_YOK yaz" talimatı, alakasız bölümden cevap verilmesini azaltabilir.
4. **Gerçek soruları topla.** Üçüncü sürümde düzenek hazır: her cevap kayıt numarası alır, kullanıcı 👍/👎 verir
   (`/geri-bildirim`), `python -m eval.fde_pilot adaylar` cevaplanamayan ve olumsuz oy alan soruları CSV'ye
   döker, İK/BT doğru bölümü işaretler, `python -m eval.fde_degerlendir --pilot <csv>` bunları ölçer. Sözlük
   eklemeleri de buradan gelmeli, hatalara bakılarak değil.

## Kurulum kontrol listesi

- [ ] Rol başlığını yazan SSO vekil sunucusu kuruldu; servis yalnızca vekilden gelen isteği kabul ediyor
- [ ] Model sağlayıcısı hukuk onayıyla seçildi ve `.env`'e yazıldı (`LLM_SAGLAYICI`, `LLM_MODEL`)
- [ ] `katalog.json`'un ve `terimler.json`'un sahibi ve güncelleme sıklığı belirlendi
- [ ] `/alim-raporu` ilk kurulumda belge sahipleriyle birlikte gözden geçirildi (eksik dosya yok)
- [ ] Günlükler (maskeli soru, karar, kaynaklar, süre) merkezi kayda akıyor
- [ ] "Kontrol gerekli" işaretli cevaplar arayüzde kullanıcıya görünür biçimde gösteriliyor
- [ ] Arayüzde 👍/👎 düğmeleri `/geri-bildirim`'e bağlı; `FDE_KAYIT_DIZINI` kalıcı bir diske yönlendirildi
- [ ] Haftalık: `/pilot-ozet` (yönetim) ve `python -m eval.fde_pilot adaylar` ile etiketleme toplantısı
- [ ] Yönlendirme mesajındaki kanallar müşterinin gerçek kanallarıyla değiştirildi

## İşletim kılavuzu

| Durum | Ne yapılır |
|---|---|
| Yeni belge ya da yeni sürüm | Dosyayı klasöre koy, `katalog.json`'a ekle, eskisini `"durum": "arsiv"` yap, servisi yeniden başlat |
| Çalışanlar bir şeyi farklı adla soruyor | `terimler.json`'a grup ekle; önce `python -m eval.fde_degerlendir --ayar` ile ayar setinde bir şey bozulmadığını kontrol et |
| Belge yanlış alıntılanıyor | Günlükte `kaynaklar` alanından parçayı bul; bölüm çok uzunsa ya da başlığı belirsizse belgeyi düzelt |
| Model sağlayıcısı düştü | İşlem gerekmez: cevaplar alıntı moduna düşer ve `uyarilar` alanında belirtilir |
| Çok fazla yönlendirme ya da işaret | Günlükte `guven` değerlerine bak; eşikleri değiştirmeden önce ayar setinde `--ayar` çalıştır |
| Geri alma | Önceki imaj etiketine dön; dizin her açılışta katalogdan yeniden kurulduğu için veri göçü yok |
