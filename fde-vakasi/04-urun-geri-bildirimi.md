# 04 · Ürün Ekibine Geri Bildirim

FDE'nin ikinci işi: müşteride elle çözülen her sorunun ürüne dönüşüp dönüşmeyeceğine karar vermek.
Bu vakadan platforma taşınması önerilenler, önem sırasıyla:

| # | Müşteride ne oldu | Ürün önerisi | Neden önemli |
|---|---|---|---|
| 1 | Sürüm ve yetki için katalog dosyası elle yazıldı | Belge kataloğu ve rol bazlı dizin `app/rag`'ın parçası olsun | Kurumsal kurulumdaki kazancın çoğu buradan geldi (sızıntı 3 → 0, eski alıntı 3 → 0) |
| 2 | Wiki HTML'i, Word'den kopyalanmış metin ve SSS CSV'si için ayrı okuyucular yazıldı | Okuyucular ortak bir modüle taşınsın; PDF ve DOCX eklensin (CV uyarlayıcıda okuyucular zaten var) | Her müşteri farklı biçimle gelir |
| 3 | "Cevap yok" kararı kelime örtüşmesine bağlı kaldı | Güven hesabı embedding benzerliğiyle birleşsin, eşik müşteri başına ayarlanabilsin | Yanlış redlerin hepsi eş anlamlı sorulardan |
| 4 | Ana RAG raporunda ayrı doğrulama seti eksikti; burada geliştirme / doğrulama ayrımı yapıldı | `eval/` için ortak bir şablon: iki set, `--ayar` taraması, naif kurulumla karşılaştırma | Her müşteride aynı soru soruluyor: "Ne kadar iyi?" |
| 5 | Sadakat denetimi yanlış bölümden verilen cevabı yakalayamadı | Denetime "soru-cevap uyumu" kontrolü eklensin (sorunun konusu cevapta geçiyor mu) | Denetimin sınırı müşteriye dürüstçe anlatılmalı |
| 6 | CSV satırlarında kimlik olarak soru metni değil kayıt numarası kullanıldı | Parça kimlikleri içerikten bağımsız olsun | Belge düzeltilince değerlendirme seti bozulmasın |

## Ürüne taşınmaması önerilenler

- **Pusula'ya özel rol adları** (`calisan`, `ik`, `yonetim`): her müşterinin rol yapısı farklı. Ürün, rol
  adlarını değil "rol → erişim düzeyleri" eşlemesini yapılandırılabilir yapmalı.
- **Yönlendirme metni**: müşteriye özel kanal adları içeriyor, yapılandırmaya taşınmalı.
