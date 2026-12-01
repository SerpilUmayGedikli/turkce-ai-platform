# 03 · Canlıya Geçiş Raporu

**Karar: pilot için hazır, şirket geneli için hazır değil.** Önerilen pilot: Gebze deposu + İK ekibi, 4 hafta.

## Kriterler ve sonuçlar (doğrulama seti, 33 soru, alıntı modu, BM25)

| Kriter | Hedef | Sonuç | Durum |
|---|---|---|---|
| Yetki sızıntısı | 0 | 0 (naif kurulumda 3) | Karşılandı |
| Eski / onaysız belgeden alıntı | 0 | 0 (naif kurulumda 3) | Karşılandı |
| Yetkisiz / kapsam dışı soruyu yönlendirme | ≥ %90 | %100 (6/6) | Karşılandı |
| Doğru cevap | ≥ %85 | %81 (22/27) | **Karşılanmadı** |
| Yanlış red | ≤ %10 | %15 (4/27) | **Karşılanmadı** |
| p95 yanıt süresi (model dahil) | < 3 sn | Ölçülmedi (alıntı modunda 3 ms) | Açık |

Tam rapor: [api/eval/sonuclar/fde_rapor.md](../api/eval/sonuclar/fde_rapor.md). Geliştirme setinde sonuçlar
daha iyi (%90 doğru cevap); aradaki fark, ayarların o sette yapılmasının beklenen iyimserliği.

## Hatalar neden oluyor?

Kurumsal kurulumdaki 5 hatanın hepsi **farklı kelimelerle sorulan sorular**:

| Soru | Belgedeki ifade | Ne oldu |
|---|---|---|
| "Rafların olduğu bölümde baret takmak şart mı?" | "yüksek raf bölgesinde zorunludur" | Yanlış red (güven 0.20) |
| "Laptopumu düşürdüm, ekranı kırıldı" | "Dizüstü bilgisayarım arızalandı" | Yanlış red (güven 0.25) |
| "VPN bağlantım her gün akşam kendiliğinden kopuyor" | "8 saat sonra otomatik kapanır" | Yanlış red (güven 0.28) |
| "Vardiya çizelgesi ne zaman belli oluyor?" | "en az 2 hafta önceden yayınlanır" | Yanlış red (güven 0.33) |
| "Bilgisayarıma Spotify yükleyebilir miyim?" | "program kurabilir miyim" | **Yanlış bölümden cevap** |

Son satır en önemli bulgu: "yükleyebilir" kelimesi hastalık raporu bölümündeki "yüklenmelidir" ile
eşleşti ve asistan hastalık raporu kuralını cevap olarak verdi. **Denetim bunu yakalamadı**, çünkü cevap
gösterdiği kaynağa sadıktı; yanlış olan kaynağın kendisiydi. Sadakat denetimi doğruluğu garanti etmez.

Deneme sırasında bir örnek daha görüldü: "Kullanmadığım **izinleri** seneye aktarabilir miyim?" reddedildi
(güven 0.26), "Kullanmadığım **izin günlerini** seneye aktarabilir miyim?" doğru cevaplandı. Güven
hesabı kelime örtüşmesine dayandığı için sorunun ifadesine hassas.

## Şirket geneline çıkmadan önce

1. **Embedding'i aç ve yeniden ölç.** Hatalar tam olarak embedding'in güçlü olduğu türden (eş anlam).
   Ana RAG deneyinde hibrit, eş anlamlı sorularda Recall@5'i %67'den %83'e çıkarmıştı.
2. **Güveni yalnızca kelime örtüşmesinden hesaplama.** Embedding benzerliğini de kat; eşiği geliştirme
   setinde yeniden seç, doğrulama setinde bir kez ölç.
3. **Model modunda ölç** (müşterinin seçeceği sağlayıcıyla): doğru cevap, denetim uyarı oranı, p95 süre.
4. **Gerçek soruları topla.** Pilotta cevaplanamayan ve olumsuz oy alan sorular yeni bir doğrulama seti
   olur. Bu setteki sorular aynı kişi tarafından yazıldı; gerçek sorular daha dağınık olacak.

## Kurulum kontrol listesi

- [ ] Rol başlığını yazan SSO vekil sunucusu kuruldu; servis yalnızca vekilden gelen isteği kabul ediyor
- [ ] Model sağlayıcısı hukuk onayıyla seçildi ve `.env`'e yazıldı (`LLM_SAGLAYICI`, `LLM_MODEL`)
- [ ] `katalog.json`'un sahibi ve güncelleme sıklığı belirlendi
- [ ] `/alim-raporu` ilk kurulumda belge sahipleriyle birlikte gözden geçirildi (eksik dosya yok)
- [ ] Günlükler (maskeli soru, karar, kaynaklar, süre) merkezi kayda akıyor
- [ ] Yönlendirme mesajındaki kanallar müşterinin gerçek kanallarıyla değiştirildi

## İşletim kılavuzu

| Durum | Ne yapılır |
|---|---|
| Yeni belge ya da yeni sürüm | Dosyayı klasöre koy, `katalog.json`'a ekle, eskisini `"durum": "arsiv"` yap, servisi yeniden başlat |
| Belge yanlış alıntılanıyor | Günlükte `kaynaklar` alanından parçayı bul; bölüm çok uzunsa ya da başlığı belirsizse belgeyi düzelt |
| Model sağlayıcısı düştü | İşlem gerekmez: cevaplar alıntı moduna düşer ve `uyarilar` alanında belirtilir |
| Çok fazla yönlendirme | Günlükte `guven` değerlerine bak; eşiği değiştirmeden önce geliştirme setinde `--ayar` çalıştır |
| Geri alma | Önceki imaj etiketine dön; dizin her açılışta katalogdan yeniden kurulduğu için veri göçü yok |
