# 04 · Ürün Ekibine Geri Bildirim

FDE'nin ikinci işi: müşteride elle çözülen her sorunun ürüne dönüşüp dönüşmeyeceğine karar vermek.
Bu vakadan platforma taşınması önerilenler, önem sırasıyla:

| # | Müşteride ne oldu | Ürün önerisi | Neden önemli |
|---|---|---|---|
| 1 | Sürüm ve yetki için katalog dosyası elle yazıldı | Belge kataloğu ve rol bazlı dizin `app/rag`'ın parçası olsun | Kurumsal kurulumdaki kazancın çoğu buradan geldi (sızıntı 3 → 0, eski alıntı 3 → 0) |
| 2 | Wiki HTML'i, Word'den kopyalanmış metin ve SSS CSV'si için ayrı okuyucular yazıldı | Okuyucular ortak bir modüle taşınsın; PDF ve DOCX eklensin (CV uyarlayıcıda okuyucular zaten var) | Her müşteri farklı biçimle gelir |
| 3 | "Cevap yok" kararı kelime örtüşmesine bağlı kaldı; müşteri terim sözlüğü yarısını kapattı (v2 doğru cevap %62 → %76) | Sözlük formatı ve güven hesabı ürüne taşınsın; güven embedding benzerliğiyle birleşsin, eşikler müşteri başına ayarlanabilsin | "Kıdem tazminatı" sorusu kelime örtüşmesiyle yüksek güven aldı ve yanlış cevaplandı: anlam ölçülmeden güven güvenilir değil |
| 4 | Ana RAG raporunda ayrı doğrulama seti eksikti; burada geliştirme / doğrulama ayrımı yapıldı | `eval/` için ortak bir şablon: iki set, `--ayar` taraması, naif kurulumla karşılaştırma | Her müşteride aynı soru soruluyor: "Ne kadar iyi?" |
| 5 | Sadakat denetimi yanlış bölümden verilen cevabı yakalayamadı; ikinci sürümde "orta güven" bandı eklendi (v2: yanlış cevapların 2/3'ü işaretlendi) | "Kontrol gerekli" işareti ürünün cevap biçiminin standart bir alanı olsun, arayüzler göstermek zorunda olsun | Denetimin sınırı müşteriye dürüstçe anlatılmalı: işaretsiz cevap da yanlış olabilir |
| 6 | Doğrulama setinin hataları incelendikten sonra o set artık ayar setidir; v2 yazılmak zorunda kalındı | Değerlendirme şablonu "set sürümü" tutsun: hangi set hangi kod sürümünde görüldü | Aynı seti tekrar tekrar kullanmak sonucu sessizce şişirir |
| 7 | Elle yazılan terim sözlüğü görülen hataları düzeltti (v2: +14 puan) ama temiz sette az genellendi (v3: +3 puan) | Sözlük ürüne "pilot verisinden öneri + insan onayı" akışıyla girsin; her ekleme yeni sorularla doğrulansın | Hatalara bakarak kural eklemek, ölçümü sessizce şişiren en yaygın tuzak |
| 8 | Eşikler elle seçilince hangi sete bakıldığını takip etmek zorlaştı; üçüncü sürümde betik seçiyor. Kural "kontrol gerekli" uyarısını kapattı, çünkü %15 gereksiz işaret sınırının altında hiçbir bant yanlış cevap yakalamadı | Değerlendirme şablonu ayar seçimini kodla yapsın ve seçimin hangi setle yapıldığını ayar dosyasına yazsın | Tekrar üretilebilir, denetlenebilir ayar |
| 9 | CSV satırlarında kimlik olarak soru metni değil kayıt numarası kullanıldı | Parça kimlikleri içerikten bağımsız olsun | Belge düzeltilince değerlendirme seti bozulmasın |

## Ürüne taşınmaması önerilenler

- **Pusula'ya özel rol adları** (`calisan`, `ik`, `yonetim`): her müşterinin rol yapısı farklı. Ürün, rol
  adlarını değil "rol → erişim düzeyleri" eşlemesini yapılandırılabilir yapmalı.
- **Yönlendirme metni**: müşteriye özel kanal adları içeriyor, yapılandırmaya taşınmalı.
