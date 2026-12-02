# 03 · Canlıya Geçiş Raporu

**Karar: pilot için hazır, şirket geneli için hazır değil.** Önerilen pilot: Gebze deposu + İK ekibi, 4 hafta.
Pilotun asıl çıktısı veri: üçüncü sürümle birlikte gelen geri bildirim kaydı, gerçek çalışan sorularından bir
sonraki doğrulama setini üretir.

## En temiz ölçüm: doğrulama v3 (39 soru, hiçbir ayara girmedi)

Hibrit arama (BM25 ilk 5 harf + `paraphrase-multilingual-MiniLM-L12-v2`), alıntı modu. 1 Aralık 2026'da internete
açık bir bilgisayarda ölçüldü; üçüncü sürümün ayarlarını betik ayar setinde seçti (`ayarlar.json`).

| Kriter | Hedef | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Yetki sızıntısı | 0 | 0 | 0 | **0** (naif kurulumda 3) |
| Eski / onaysız belgeden alıntı | 0 | 0 | 0 | **0** |
| Yetkisiz / kapsam dışı soruyu yönlendirme | ≥ %90 | %67 (6/9) | %78 (7/9) | %78 (7/9) |
| Doğru cevap | ≥ %85 | %67 (20/30) | %70 (21/30) | **%77 (23/30)** |
| Yanlış red | ≤ %10 | %30 (9/30) | %27 (8/30) | **%20 (6/30)** |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | | 0/4 | 1/3 | 0/3 (uyarı kapalı) |
| Süre p50 / p95 (alıntı modu, model hariç) | < 3 sn | 6 / 7 ms | 7 / 14 ms | 13 / 17 ms |

**Üçüncü sürüm, aşırı uyum riski olmadan ölçülen ilk gerçek kazanç:** v3'te doğru cevap ikinci sürüme göre
+7 puan, yanlış red −7 puan. Ayarları betik seçti, v3 seçime girmedi. Seçilen ayarlar:

| Ayar | Değer | Anlamı |
|---|---|---|
| Karışım | 0.5 | Güvenin yarısı kelime kapsaması, yarısı anlam benzerliği |
| Sıralamada anlam ağırlığı | 0 | Embedding zaten ilk aşamada (hibrit) kullanılıyor; sıralamaya eklemek ayar setinde fayda etmedi |
| Cevap eşiği | 0.40 | |
| Uyum eşiği | 0.40 | Cevap eşiğiyle aynı: **"kontrol gerekli" uyarısı bu profilde kapandı.** Kural, doğru cevapların en fazla %15'ini işaretlemeye izin veriyordu; bu sınırın altında hiçbir bant yanlış cevap yakalamadı |

**Hâlâ çözülmeyenler (üçüncü sürüm, v3):**

| Soru | Ne oldu | Neden |
|---|---|---|
| "Doğum izni kaç hafta?" | Doğum günü izniyle cevaplandı (güven 0.52) | Kelimece ve anlamca (MiniLM'e göre) yakın; belgede doğum izni yok |
| "Kullanmadığım yıllık izin ücretini nakit alabilir miyim?" | Doğum günü izniyle cevaplandı (0.52) | "izin", "ücretli", "kullan" örtüşüyor |
| "VPN onayı için telefonuma hangi uygulamayı kurmalıyım?" | VPN kurulumu bölümü (0.56) | "kurmak" ve "VPN" iki bölümde de var; asıl bölüm ikinci sırada |
| 6 yanlış red (business class, şifreyi yanlış girmek, tamir, sabah vardiyası, fazla mesai onayı, eğitim iadesi) | Güven 0.19-0.37 | Belgeyle ortak kelime az, MiniLM benzerliği eşiği geçirecek kadar yüksek değil |

Dersler:
1. **Terim sözlüğünün kazancı büyük ölçüde aşırı uyumdu.** v2'de +14 puan (hataları görülerek yazıldı), v3'te +3.
   Hibrit aramada sözlük Recall@1'i v3'te %87'den %83'e düşürdü. Sözlük tutulmalı ama pilot verisiyle büyümeli.
2. **Anlam benzerliği, güven kararında işe yarıyor; sıralamada yaramıyor.** Kazanç tamamen "cevap var mı?"
   kararından geliyor (yanlış red −2 soru, doğru cevap +2 soru).
3. **Küçük çok dilli bir embedding modeli "doğum izni" ile "doğum günü izni"ni ayıramıyor.** Bu tür zor
   negatifler için daha güçlü bir model, çapraz kodlayıcı ya da modele verilen "kaynakta yoksa KAYNAKTA_YOK yaz"
   talimatı (model modu) denenmeli; üçü de ölçülmedi.
4. **Bu boyutta setlerde bir soru ~3 puan.** v3'te üçüncü sürümün farkı 2 soru. Ayar setlerinde tablo karışık:
   v1'de ikinci sürüm önde (%100'e karşı %93; sözlük v1 hatalarına bakılarak yazılmıştı), geliştirme setinde
   üçüncü (%95'e karşı %90), v2'de eşit. Yön umut verici ama kesin değil; pilot verisi bu yüzden şart.

### Ölçümü tekrarlamak (internete açık bir bilgisayarda, ~5 dakika)

Windows PowerShell (5.1 `&&` desteklemez, satırlar tek tek):

```powershell
git clone https://github.com/SerpilUmayGedikli/turkce-ai-platform
cd turkce-ai-platform
git checkout fde-vakasi-pusula          # PR birleştiyse: main
python -m venv .venv
.\.venv\Scripts\python -m pip install -r api\requirements.txt
cd api
$env:PYTHONUTF8 = "1"
..\.venv\Scripts\python -m eval.fde_degerlendir --ayar --yaz   # model iner (~220 MB), ayarlar seçilir
..\.venv\Scripts\python -m eval.fde_degerlendir                # rapor
```

Linux / macOS:

```bash
git clone https://github.com/SerpilUmayGedikli/turkce-ai-platform && cd turkce-ai-platform
git checkout fde-vakasi-pusula && python -m venv .venv && .venv/bin/pip install -r api/requirements.txt
cd api && ../.venv/bin/python -m eval.fde_degerlendir --ayar --yaz && ../.venv/bin/python -m eval.fde_degerlendir
```

Seçim kuralı betikte yazılı (`anlam_profili_sec`): ayar setinde doğru cevap oranı + doğru red oranı en yüksek
(anlam ağırlığı, karışım, cevap eşiği); uyum eşiği doğru cevapların en fazla %15'ini gereksiz işaretleyecek
şekilde. Sonuç ne çıkarsa raporlanır. Yeni bir doğrulama seti eklenmeden yeniden ayar yapılırsa, v3 de
ayar setine katılmalıdır.

## Geçmiş: ikinci sürümün ölçümü (doğrulama v2, 36 soru, alıntı modu, embedding'siz BM25)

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

1. ~~Embedding'i aç ve yeniden ölç~~ ve ~~güveni anlam benzerliğiyle birleştir~~: üçüncü sürümde yapıldı
   (v3: doğru cevap %77, yanlış red %20).
2. **Zor negatifler için daha güçlü ayırıcı dene:** çapraz kodlayıcı (`FDE_CAPRAZ=1`) ya da daha büyük bir
   çok dilli embedding modeli. "Doğum izni / doğum günü izni" çifti ölçüt olsun.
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
