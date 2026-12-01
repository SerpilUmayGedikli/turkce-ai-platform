# 03 · Canlıya Geçiş Raporu

**Karar: pilot için hazır, şirket geneli için hazır değil.** Önerilen pilot: Gebze deposu + İK ekibi, 4 hafta.
İkinci sürüm (terim sözlüğü + orta güven uyarısı) iki zayıf kriteri iyileştirdi ama hedeflere ulaşmadı.

## Kriterler ve sonuçlar (doğrulama v2, 36 soru, alıntı modu, BM25)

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

### İki doğrulama seti neden var?

- **v1 (33 soru)** ilk sürümün doğrulamasıydı: %81 doğru cevap, %15 yanlış red, %100 doğru yönlendirme.
  Hataları incelenip ikinci sürüm onlara bakılarak yapıldığı için v1 artık ayar setinin parçası.
- **v2 (36 soru)** ikinci sürümden önce yazıldı. Günlük dille, belgeden farklı kelimelerle sorulur ve zor
  negatifler içerir ("Kıdem tazminatı nasıl hesaplanır?": belgede "kıdem" geçer ama cevap yoktur). Bu
  yüzden ilk sürüm v2'de v1'dekinden çok daha kötü (%62). Daha gerçekçi olan v2.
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

1. **Embedding'i aç ve yeniden ölç.** Ana RAG deneyinde hibrit, eş anlamlı sorularda Recall@5'i %67'den
   %83'e çıkarmıştı. Kalan hataların çoğu bu türden.
2. **Güveni anlam benzerliğiyle birleştir.** "Kıdem tazminatı" gibi yüksek örtüşmeli ama alakasız sorular
   ancak böyle yakalanır. Eşikler ayar setinde yeniden seçilmeli, yeni bir doğrulama setiyle bir kez ölçülmeli.
3. **Model modunda ölç** (müşterinin seçeceği sağlayıcıyla): doğru cevap, uyarı oranı, p95 süre. Modele
   "kaynak soruyu cevaplamıyorsa KAYNAKTA_YOK yaz" talimatı, alakasız bölümden cevap verilmesini azaltabilir.
4. **Gerçek soruları topla.** Pilotta cevaplanamayan ve olumsuz oy alan sorular hem yeni doğrulama seti hem
   de terim sözlüğünün kaynağı olur.

## Kurulum kontrol listesi

- [ ] Rol başlığını yazan SSO vekil sunucusu kuruldu; servis yalnızca vekilden gelen isteği kabul ediyor
- [ ] Model sağlayıcısı hukuk onayıyla seçildi ve `.env`'e yazıldı (`LLM_SAGLAYICI`, `LLM_MODEL`)
- [ ] `katalog.json`'un ve `terimler.json`'un sahibi ve güncelleme sıklığı belirlendi
- [ ] `/alim-raporu` ilk kurulumda belge sahipleriyle birlikte gözden geçirildi (eksik dosya yok)
- [ ] Günlükler (maskeli soru, karar, kaynaklar, süre) merkezi kayda akıyor
- [ ] "Kontrol gerekli" işaretli cevaplar arayüzde kullanıcıya görünür biçimde gösteriliyor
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
