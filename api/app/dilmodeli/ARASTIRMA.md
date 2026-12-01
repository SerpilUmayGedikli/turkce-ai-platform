# Türkçe düşünebilen dil modeli: yöntem araştırması ve tasarım kararları

Bu belge, `api/app/dilmodeli/` altındaki modelin neden bu şekilde kurulduğunu açıklar.
Her yöntemin yanında **kaynağı** ve **bizim kullanımımızı** ayrı ayrı belirttim.

> **Kaynak notu (dürüst sınır):** Bu araştırma çevrimiçi aramalar ve bazı açık GitHub sayfalarının
> okunmasıyla yapıldı. `arxiv.org` bu oturumda erişilemedi; makalelerdeki sayılar arama özetlerinden
> geldi, makalenin tamamı okunmadı. Bu nedenle makale sayılarını "özetine göre" diye işaretledim.
> Yıldız sayıları arama anındaki (2026-12-01) anlık görüntüdür. Kapsam anahtar kelime aramasıyla
> sınırlıdır; "tüm" repoların listesi değildir.

---

## 1. Yıldızı yüksek ve yeni repolar (GitHub, 2026-12-01 anlık görüntü)

### Sıfırdan LLM eğitimi ve model mimarisi

| Repo | Yıldız | Son güncelleme | Ne işe yarıyor |
|---|---:|---|---|
| [karpathy/nanoGPT](https://github.com/karpathy/nanoGPT) | 65 239 | 2025-11 | Sıfırdan GPT eğitimi için en sade referans |
| [jingyaogong/minimind](https://github.com/jingyaogong/minimind) | 73 855 | aktif | 64M parametreli model, tek GPU'da ~2 saat (Çince odaklı) |
| [KellerJordan/modded-nanogpt](https://github.com/KellerJordan/modded-nanogpt) | 6 079 | 2026-09 | NanoGPT hız rekoru yarışı; Muon ve 36 teknik |
| [KellerJordan/Muon](https://github.com/KellerJordan/Muon) | 2 956 | 2026-05 | Gizli katmanlar için Muon optimizer |
| [karpathy/minbpe](https://github.com/karpathy/minbpe) | 11 097 | 2024-07 | Minimal BPE tokenizer referansı |
| [Lightning-AI/lit-llama](https://github.com/Lightning-AI/lit-llama) | 6 080 | 2025-07 | LLaMA mimarisi, nanoGPT tabanlı |
| [FareedKhan-dev/train-llm-from-scratch](https://github.com/FareedKhan-dev/train-llm-from-scratch) | 13 347 | — | Veri indirmeden metin üretmeye uçtan uca |
| [rohitg00/ai-engineering-from-scratch](https://github.com/rohitg00/ai-engineering-from-scratch) | 81 295 | — | Geniş eğitim müfredatı (kod tabanı değil) |
| [tanishqkumar/beyond-nanogpt](https://github.com/tanishqkumar/beyond-nanogpt) | 1 361 | 2026-01 | Modern DL fikirlerinin minimal uygulamaları |

### Türkçe dil işleme ve Türkçe LLM girişimleri

| Repo | Yıldız | Not |
|---|---:|---|
| [ahmetaa/zemberek-nlp](https://github.com/ahmetaa/zemberek-nlp) | 1 387 | Türkçe NLP araç takımı (kök, ek analizi); Java tabanlı |
| [vngrs-ai/vnlp](https://github.com/vngrs-ai/vnlp) | 291 | VNGRS'in hafif Türkçe NLP araçları |
| [google-research/turkish-morphology](https://github.com/google-research/turkish-morphology) | 186 | İki seviyeli biçimbilim çözümleyici |
| [agmmnn/turkish-nlp-resources](https://github.com/agmmnn/turkish-nlp-resources) | 192 | Türkçe NLP kaynak listesi |
| [myylogic/cevahir-ai](https://github.com/myylogic/cevahir-ai) | 322 | "Cevahir Zihin": Transformer olmayan, kanıt-tabanlı bir yaklaşım (aşağıda) |
| [yabasi/toprak](https://github.com/yabasi/toprak) | 15 | Sıfırdan Türkçe LLM (kendi beyanı; aşağıda) |
| [KUIS-AI/cetvel](https://github.com/KUIS-AI/cetvel) | 32 | Türkçe LLM değerlendirme kıyaslaması |
| [alicankiraz1/seneca-trbench](https://github.com/alicankiraz1/seneca-trbench) | 41 | Türkçe LLM kıyaslaması |
| [kesimeg/awesome-turkish-language-models](https://github.com/kesimeg/awesome-turkish-language-models) | 103 | Türkçe model/veri/makale listesi |
| [loodos/turkish-language-models](https://github.com/loodos/turkish-language-models) | 77 | Transformer tabanlı Türkçe modeller |
| [malibayram/custom-embedder](https://github.com/malibayram/custom-embedder) | 15 | Rust arka uçlu Türkçe tokenizer |

**Gözlem:** Sıfırdan LLM repolarının yıldızları çok yüksek (10⁴ düzeyi); Türkçe'ye özel repoların çoğu
10²'nin altında. Türkçe'ye özgü sıfırdan eğitim projeleri (Toprak, Cevahir) henüz doğrulanmış sonuç
ve yaygın kullanım göstermiyor.

---

## 2. Yöntemler, katsayılar ve kaynakları

| Yöntem | Katsayı / ayar | Kaynak | Bizde |
|---|---|---|---|
| Pre-norm RMSNorm | eps=1e-6 | minimind, toprak | `model.RMSNorm` |
| RoPE | theta=1e6 | minimind (`rope_theta=1e6`) | `model.rope_*` |
| GQA (grup sorgu dikkati) | 8/4 (minimind), 12/4 (toprak) | minimind, toprak | varsayılan `kucuk`: 6/2 |
| SwiGLU | gizli ≈ 8/3·d, 64'ün katı | minimind, toprak | `model.SwiGLU` |
| QK-norm | RMSNorm on q, k | modded-nanogpt | `Dikkat.q_norm/k_norm` |
| Logit softcap | cap = 15 (önce 30 idi) | modded-nanogpt (kayıt #18) | `ModelAyar.softcap` |
| Bağlı embedding | — | toprak ("weight tying") | `DilModeli.lm_head` |
| Artık ölçekleme | std·1/√(2L) | GPT-2 tarzı | `_agirlik_ilk_deger` |
| Muon (NS adım) | (a,b,c)=(3.4445, −4.7750, 2.0315), 5 adım, Nesterov, momentum 0.95 | modded-nanogpt | `optim.newton_schulz`, `optim.Muon` |
| AdamW | β=(0.9, 0.95), wd=0.1 | toprak | `optim.optimizer_kur` |
| Gradyan kırpma | 1.0 | toprak | `egit.egit` |
| Öğrenme oranı takvimi | %5 ısınma, kosinüs, taban 0.1 | modded-nanogpt (LR tabanı 0.1) | `optim.lr_carpani` |
| KV önbellek | — | toprak (5–10× hız iddiası, ölçülmedi) | `model.KVOnbellek` |
| Veri-token oranı | ≈ 20 token/parametre | Chinchilla (Hoffmann ve ark., 2022; makaleden değil, bilinen bir sonuç) | `egit` çıktısında raporlanır |

Minimind'in ölçülmüş yapısı (sayfadan): d=768, 8 katman, 8/4 baş, vocab 6400, ~64M parametre, tek
RTX 3090'da pretrain ≈ 1.2 saat. Bu rakamlar bizim `orta` ayarımızın referansıdır.

Modded-nanogpt'nin 92. kayıt (0.665 dk, 8×H100) teknikleri arasında biz **yalnızca** Muon, QK-norm,
logit softcap ve LR tabanını kullandık. FP8, CUDA graph, sparse embedding, hashed n-gram gibi
teknikler tek GPU/CPU deneyimi için gereksiz karmaşıklık olduğu için kapsam dışı.

---

## 3. Türkçe özel çalışmalar

| Çalışma | Bulgu (özet) | Bizim karar |
|---|---|---|
| Altınok, [arXiv:2602.06942](https://arxiv.org/html/2602.06942v1) | BPE, WordPiece, Unigram; morfoloji seviyesi ve karakter seviyesi tokenizer karşılaştırması. NER'de karakter seviyesi rekabetçi. Kod ve checkpoint'ler açık. | Morfoloji seviyesi yaklaşımını benimsedik, ama **token verimliliği** ölçütünde kazanmadığını gördük (bkz. §5). |
| TurkishTokenizer, [arXiv:2508.14292](https://arxiv.org/pdf/2508.14292v2) | Sözlük tabanlı kök/ek ayırma + normalleştirme; neredeyse kayıpsız. Ünlü uyumu alternasyonlarını hedefler. | Benzer kural tabanlı ek ayırma; ama sözlüksüz. |
| Toraman ve ark. (TurkishTokenizer makalesinde atıf) | Morfoloji-farkında tokenizasyon, daha büyük tabanların performansının önemli kısmını geri kazandırabiliyor (özet). | Hipotez olarak aldık, doğrulamadık. |
| Hamza-xl, [arXiv:2405.04685](https://arxiv.org/pdf/2405.04685) | 1.3B model, 300B token; kod, checkpoint ve veri açık. | Ölçek referansı. |
| Kumru (VNGRS), [Medium](https://medium.com/vngrs/kumru-llm-34d1628cfd93) | Kumru-7B/2B açık; yerel Türkçe tokenizer'ın verim, hız ve maliyete katkısını savunuyor. | Yerel tokenizer fikri. |
| TR-MMLU, [arXiv:2508.13044](https://arxiv.org/html/2508.13044v1) | ~6.200 soruluk Türkçe anlama/akıl yürütme kıyaslaması. | Değerlendirme için hedef kıyas. |
| Toprak (yabasi) | Sıfırdan Türkçe model. SentencePiece 32k, AdamW(0.1, 0.9/0.95), grad clip 1.0, planlı 10.5 GB veri. Model boyutları 80M–941M. **Perplexity veya kıyas sonucu yok**; "dünyada ilk" iddiası için sayfada önceki çalışmalarla karşılaştırma yok. | Hiperparametreleri aldık; iddialarını almadık. |
| Cevahir Zihin (myylogic/cevahir-ai, Apache-2.0) | Transformer içermeyen, kanıt-tabanlı bir zihin. Morfoloji opsiyonel (`--parca cevahir`). SCAN/COGS sonuçları iddia ediliyor; küçük örneklem ve yazarın kendi verisiyle. | Doğrulanmamış; mimarisini kullanmadık. Morfoloji kullanımı fikrini okuduk. |
| EVREN (SSB) — [Dünya haberi](https://www.dunya.com/sektorler/bilim-ve-teknoloji/yapay-zekada-yerli-altyapi-buyudu-11-model-evrene-baglandi-haberi-841742), [Uzmanpara haberi](https://uzmanpara.milliyet.com.tr/uzmanpara/milli-yapay-zeka-platformu-evren-kullanima-acildi-7668652) | 11 açık ağırlıklı modeli tek API altında sunan bir platform; yerli büyük dil modeli planı. Haberlere göre 1 Kasım 2026'ya kadar çağrılar kredi düşmüyordu; bugün (1 Aralık 2026) bu dönem geçmiş olabilir. | Bağımlılık yok; yerel ve ücretsiz kalmak için kendi modelimizi yazdık. |
| Türkçe Büyük Dil Temel Modeli ([alomaliye](https://www.alomaliye.com/2026/06/14/turkce-buyuk-dil-temel-modeli-nedir/)) | Türkçe için sıfırdan model hedefi, proje başına hibe duyurusu. | Ölçek hedefi için referans. |

**Türkçe'nin dilbilgisel özelliklerinin modele yansıması:**
1. *Sondan eklemelilik:* kök + ek zinciri. Tokenizer'da ek sınırı korunur (`tokenizer.py`).
2. *Ünlü uyumu:* kalın/ince ve dört yönlü (ı/i/u/ü). `morfoloji.gerceklestir` ek biçimini köke göre üretir.
3. *Ünsüz benzeşmesi:* -DA→-ta/-de, -Dİ→-tı/-di. `D` ve `C` arşifonemleri.
4. *Büyük/küçük harf:* I→ı, İ→i kuralı (`turkce_normalize`). Python'un `lower()` yanlış sonuç verir.
5. *Ünlü düşmesi / yardımcı ünsüz:* `[y]`, `[n]` (ünlüyle biten köke), `{I}` (ünsüzle biten köke).

---

## 4. Uyguladığımız tasarım (kodla birebir)

```
metin ─► kucult (I→ı, İ→i) ─► kok_ayir (ünlü uyumu + ünsüz benzeşmesi doğrulamalı ek ayırma)
       ─► ön-belirteç parçaları: [kök, \x01ek1, \x01ek2 …]
       ─► BPE: birleştirme yalnızca bir ön-belirteç içinde (morfem sınırı korunur)
       ─► byte-fallback: bilinmeyen karakter → UTF-8 baytları (kayıpsız)
model ─► bağlı embedding → [RMSNorm → GQA+RoPE+QK-norm → RMSNorm → SwiGLU]×L → lm_head (softcap)
eğitim ─► Muon (2B iç ağırlıklar) + AdamW (embedding, normlar), kosinüs takvimi
üretim ─► KV önbellek, sıcaklık, top-k, top-p
```

Dosyalar: `api/app/dilmodeli/{morfoloji,tokenizer,model,optim,veri,egit,uret,__main__}.py`,
testler: `api/tests/test_dilmodeli.py` (18 test).

---

## 5. Ölçüm sonuçları

Ölçüm korpusu: repodaki Türkçe belgeler (`api/data/belgeler/*.md`) + `README.md`, toplam ~35 000
karakter. Bu, **pipeline'ı doğrulamak içindir**; genel Türkçe kalite ölçümü değildir.

**Tokenizer (aynı korpus, aynı sözlük boyutu):**

| Sözlük | Morfem-farkında: token/sözcük | Düz BPE: token/sözcük | Morfem-farkında: token/karakter | Düz BPE: token/karakter |
|---:|---:|---:|---:|---:|
| 500 | 4.743 | 4.495 | 0.631 | 0.598 |
| 1000 | 3.244 | 3.009 | 0.432 | 0.400 |
| 2000 | 2.514 | 2.205 | 0.335 | 0.293 |

**Eğitim (`kucuk`, 10.2M parametre, 150 adım, CPU, 4 çekirdek):**

| Adım | Eğitim kaybı | Doğrulama kaybı |
|---:|---:|---:|
| 0 | 7.678 | 7.633 |
| 50 | 2.049 | — |
| 100 | 0.436 | **7.135** (en iyi, geri yüklendi) |
| 149 | 0.179 | 7.289 |

Rastgele tahmin seviyesi ln(2000) ≈ 7.60. Yani doğrulama kaybı yalnızca küçük bir iyileşme gösteriyor.
Üretilen örnekler (`uret`) bu aşamada anlamlı Türkçe değil; bu beklenen bir sonuç.

**Yorum (dürüst):**
- **Morfem sınırlı BPE, düz BPE'ye göre token sayısını ~%14 artırıyor** (2000 sözlükte 2.51 ve 2.21).
  Sınır birleştirmeleri yasak olduğu için aynı sözlükte daha az sıkıştırma olur. Bu bir hata değil,
  bilinen bir ödünleşim: morfem tutarlılığının kazancı sıkıştırmada değil, genellemede beklenir.
- **Bu genelleme kazancı henüz ölçülmedi.** Doğru karşılaştırma aynı modeli iki tokenizer ile eğitip
  **karakter başına bit (BPC)** ölçmektir. Korpus bu deneme için çok küçük olduğu için yaptırmadım; sonucu
  yorumlamak için anlamlı olmazdı.
- **Eğitim verisi çok küçük** (~35 bin karakter, ~12 bin token). Model eğitim kaybını 0.18'e indiriyor ama
  doğrulama kaybı ~7.1'de kalıyor: ezberliyor, genellemiyor. Ayrıca doğrulama kümesi korpusun sonundan
  (README) alındığı için belge türü de değişiyor. Ciddi bir karar için en az birkaç GB Türkçe metin gerekir.
- Ölçüm kodu ve ham çıktı bu repoda değil (geçici dosyalarda). Yeniden üretmek için:
  `python -m app.dilmodeli istatistik --veri data/belgeler ../README.md`.

---

## 6. Sınırlar (bilinçli olarak kabul edilenler)

- **Kural tabanlı ek ayırma kök bilmez.** Kök ünlüsüyle biten sözcüklerde yanlış bölme olur:
  `arabayla` → `arab + a + yla`. Tek harfli tek ünlü eki içeren sözcükler geri alınır (`kapı` korunur).
  `ğ`'li ekler (`gitmeyeceğim`) ve düzensiz çekimler kapsam dışı.
- **Ünlü uyumu metriği kesin değildir.** Ödünç sözcükler (`telefon`) ihlal sayılır. Metrik "üretilen metin
  bu uyuma ne kadar yakın" sorusuna yön verir; dilbilgisi kararı vermez.
- **Model ölçeği.** `kucuk` ayarı ~10M parametre (vocab 2000). Tutarlı Türkçe üretmesi için yeterli
  değildir; yapısal doğruluğu ve kodun çalıştığını göstermek içindir.
- **Muon ve AdamW'nin CPU'daki hızı.** 384 boyutlu bir model için ~0.75 sn/adım (4 çekirdek, batch 8, ctx 256).

## 7. Ücretsiz veri ve ölçek yol haritası

Tamamen ücretsiz kaynaklar (lisanslarını kontrol edin):
- Türkçe Vikipedi dökümü (CC BY-SA)
- Açık kamu ve mevzuat metinleri
- Lisansı açık Türkçe haber/edebiyat derlemleri (kendi temizlemeniz gerekir)

Ölçek kuralı: Chinchilla oranına göre 10M parametre için ~200M token, 100M için ~2B token hedeflenir.
Bu repo bu verileri indirmez; `veri.metin_dosyalari` yerel klasörleri okur.

## 8. Kaynakça

- Repolar: yukarıdaki tablolardaki bağlantılar.
- Makaleler: [arXiv:2602.06942](https://arxiv.org/html/2602.06942v1), [arXiv:2508.14292](https://arxiv.org/pdf/2508.14292v2), [arXiv:2604.10665](https://arxiv.org/pdf/2604.10665) (HeceTokenizer: geri getirme için, üretken LLM için değil), [arXiv:2405.04685](https://arxiv.org/pdf/2405.04685), [arXiv:2508.13044](https://arxiv.org/html/2508.13044v1), [arXiv:2404.17010](https://arxiv.org/pdf/2404.17010) (Türkçe dil modellerinin karşılaştırması).
- Chinchilla: Hoffmann ve ark., "Training Compute-Optimal Large Language Models" (2022).
