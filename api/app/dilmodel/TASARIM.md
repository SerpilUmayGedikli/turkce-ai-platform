# Türkçe düşünen dil modeli: araştırma notları ve tasarım

Bu belge üç şeyi kaydeder: (1) ne araştırıldı, (2) hangi yöntem hangi katsayıyla kodda, (3) neyin doğrulandığı,
neyin doğrulanmadığı. Tüm kod ücretsiz ve açık kaynak kütüphanelerle yazıldı (PyTorch, Hugging Face `tokenizers`, pytest).
Ücretli API yok.

Durum: kod yazıldı ve testlerden geçiyor (`api/tests/test_dilmodel.py`, 45 test). Model **eğitilmedi**; yalnızca
uçtan uca akışın (veri -> tokenizer -> ön eğitim -> üretim) çalıştığı doğrulandı. Gerçek kalite testi sonraki adım.

---

## 1. Araştırma bulguları

### 1.1 Yıldızı yüksek LLM / agent repoları (2026)

Kaynak: arama özetleri (en yeni görünen snapshot Temmuz 2026). Yıldız sayıları **doğrulanmış değil**; güncel
sayılar için OSS Insight (`ossinsight.io/trending/ai`) veya GitHub konu sayfaları kontrol edilmeli.

| Proje | Yaklaşık yıldız | Ne için | Bu projede ilgisi |
|---|---|---|---|
| Open WebUI | ~147K | Yerel LLM arayüzü | Arayüz düzeyi; kapsam dışı |
| llama.cpp | ~122K | Yerel çıkarım motoru (GGUF) | Dağıtım için; model çıktısı GGUF'a dönüştürülebilir |
| LangChain | ~143K | Agent / zincir kütüphanesi | Mevcut gateway ile örtüşüyor |
| awesome-llm-apps | ~129K | Örnek uygulamalar listesi | Referans |
| modded-nanogpt | (speedrun deposu) | Hızlı GPT eğitimi; Muon optimizer ve Newton-Schulz yinelemesi | **Eğitim yöntemleri buradan** |
| Karpathy autoresearch | ~79K | Otomatik araştırma | Kapsam dışı |

Kaynaklar: [Sifted awesome-ai-agents](https://raw.githubusercontent.com/sifted-network/sifted-awesome-ai-agents/main/README.md),
[bitdoze top AI repos](https://www.bitdoze.com/md/top-ai-github-repos.md),
[modded-nanogpt](https://github.com/KellerJordan/modded-nanogpt).

Karar: bu projenin eğitim kısmı için en ilgili kaynak modded-nanogpt (Muon) ve Llama ailesi mimarisidir. Diğer
repolar (arayüz, agent çatıları) bu modelin kendisini geliştirmez; mevcut gateway/agent katmanında kalır.

### 1.2 Yöntemler ve katsayılar

| Yöntem | Kaynak | Kodda | Katsayı / değer | Doğrulama durumu |
|---|---|---|---|---|
| Chinchilla bütçesi | Hoffmann ve ark. 2022, [arXiv:2203.15556](https://arxiv.org/abs/2203.15556) | `egitim.chinchilla_butcesi` | D ≈ 20·N; C ≈ 6·N·D | Oran makalede; kayıp eğrisi katsayıları replikasyonda farklı çıkıyor (Epoch AI) |
| Muon (Newton-Schulz) | modded-nanogpt | `optimizasyon.newton_schulz`, `Muon` | (3.4445, −4.7750, 2.0315), 5 adım, lr 0.02, momentum 0.95 | Katsayılar bellekten; **kaynakta doğrulanmalı** |
| Muon ölçek | modded-nanogpt | `Muon.step` | `max(1, satır/sütun)^0.5` | Aynı kaynak |
| RMSNorm | Zhang & Sennrich 2019 | `model.RMSNorm` | eps = 1e-6 | Standart |
| RoPE | Su ve ark. 2021 | `model.rope_tablosu` | taban 10000 | Standart |
| GQA | Ainslie ve ark. 2023 | `model.Dikkat` | 6 dikkat / 2 KV başı (kucuk) | Standart |
| SwiGLU | Shazeer 2020 | `model.SwiGLU` | ara boyut = 8/3·d, 32'ye yuvarlanır | Llama geleneği |
| Artık ölçekleme | GPT-2 geleneği | `DilModeli._ilk_deger_ata` | çıkış projeksiyonu × (2L)^−0.5 | Standart |
| Kosinüs öğrenme oranı | — | `optimizasyon.ogrenme_orani` | %5 ısınma, en az %10 | Standart |
| GRPO | DeepSeek-R1, [arXiv:2501.12948](https://arxiv.org/abs/2501.12948) | `pekistirme.grpo_kaybi` | kırpma ε=0.2; KL β=0.04 (kod); R1-Zero'da lr 3e-6, KL 0.001 | R1-Zero değerleri makalede; β=0.04 kod varsayılanı |
| GRPO grup avantajı | DeepSeek-R1 | `pekistirme.grup_avantaji` | (r − ortalama)/std | Makaleye uygun |
| k3 KL tahmincisi | DeepSeekMath | `pekistirme.grpo_kaybi` | exp(ref−π) − (ref−π) − 1 | Standart |
| Morfem farkında BPE | TurkishTokenizer, [arXiv:2508.14292](https://arxiv.org/abs/2508.14292) | `tokenizer.py` | BPE sözlük 8000 (varsayılan) | Fikir makaleden; kendi uygulamamız, TTP oranı ölçülmedi |
| Top-p / tekrar cezası | — | `uretim.uret` | top_p 0.9, tekrar 1.1 | Standart varsayılanlar |

Kaynak not: GRPO için [DeepSeek-R1](https://arxiv.org/pdf/2501.12948) ve [survey](https://arxiv.org/pdf/2503.06072).

### 1.3 Türkiye'de geliştirilen modeller

- **EVREN** (Savunma Sanayii Başkanlığı): 11 açık ağırlıklı modeli tek noktadan sunan platform. Haberlere göre
  ~7.500 kullanıcı. Ücretsiz kredi dönemi 1 Kasım 2026'da bitmiş görünüyor; bu proje EVREN'e bağlı değil.
  Kaynak: [Dünya](https://www.dunya.com/sektorler/bilim-ve-teknoloji/yapay-zekada-yerli-altyapi-buyudu-11-model-evrene-baglandi-haberi-841742),
  [Uzmanpara](https://uzmanpara.milliyet.com.tr/uzmanpara/milli-yapay-zeka-platformu-evren-kullanima-acildi-7668652).
  Rakamlar haber kaynaklarından; bağımsız doğrulanmadı.
- **Kumru-2B** (VNGRS): Türkçe için sıfırdan eğitilmiş, Apache-2.0 lisanslı. Yapılandırma (Hugging Face config):
  18 katman, gizli boyut 3072, 16 dikkat / 4 KV başı, ara boyut 10752, sözlük 50176, bağlam 8192; ~300B token,
  500 GB temizlenmiş Türkçe metin. Bu proje mimariyi aynı ailede ama çok daha küçük tutar.
  Kaynak: [Kumru-2B-Base](https://huggingface.co/vngrs-ai/Kumru-2B-Base), [VNGRS Medium](https://medium.com/vngrs/kumru-llm-34d1628cfd93).
- **TURNA** (Boğaziçi, TABI): encoder-decoder, UL2 çerçevesi. [arXiv:2401.14373](https://arxiv.org/abs/2401.14373).
- **TR-MMLU** (Türkçe değerlendirme): [arXiv:2508.13044](https://arxiv.org/html/2508.13044v1). Test aşamasında kullanılacak.
- **Türkçe veri**: TurMix (AdaMLLab, 168B token, beş açık kaynağın birleşimi, [arXiv:2512.18834](https://arxiv.org/abs/2512.18834)
  ile açıklanıyor); Hugging Face'te Ethosoft/Turkish_corpus (MIT). Lisanslar her kaynak için ayrıca kontrol edilmeli.
- **TDK**: büyük dil modeli açıklaması (2025) — "Türkçe düşünen, Türkçe cevap veren" hedefi. Projenin hedefiyle uyumlu.

### 1.4 Türkçe morfoloji çalışmaları

- TurkishTokenizer ([arXiv:2508.14292](https://arxiv.org/abs/2508.14292)): sözlük tabanlı morfem bölme + istatistiksel
  BPE + kayıpsız geri dönüşüm. Bu projedeki tokenizer'ın fikir kaynağı.
- Morpheus ([arXiv:2606.18717](https://arxiv.org/pdf/2606.18717)): sinir ağı tabanlı morfem sınırı; BPE'den ~%30 fazla token.
- Altınok, "Optimal Turkish Subword Strategies at Scale" ([arXiv:2602.06942](https://arxiv.org/html/2602.06942v1)):
  sözlük boyutu ve veri miktarı etkileşimi.
- Klasik referans: Oflazer (1994) sonlu durum çözümleyicisi. Açık kaynak alternatif: zemberek-nlp (Apache-2.0).

---

## 2. Kodda ne var

| Dosya | İşlev |
|---|---|
| `turkce.py` | I/İ kuralları, Türkçe büyük/küçük harf, dil tespiti (`dil_puani`) |
| `morfoloji.py` | Ünlü uyumu (A, I arşifonemleri), ünsüz benzeşmesi (kitab+ı→kitap), tampon ünsüzler (y, n, s), ünlü düşmesi (oku+yor), kök-ek ayrıştırma, kayıpsız |
| `tokenizer.py` | Morfem farkında BPE; büyük harf işaretleri (⇧, ⇪) ve kelime başı (▁) ile kayıpsız geri dönüşüm |
| `model.py` | Llama tarzı decoder: RMSNorm, RoPE, GQA, SwiGLU, bağlı embedding; boyut hazır ayarları test/mini/kucuk |
| `optimizasyon.py` | Muon + AdamW birleşik optimizer, kosinüs öğrenme oranı |
| `egitim.py` | Ön eğitim, SFT (yalnızca asistan kısmı öğrenilir), kaydetme/yükleme, Chinchilla bütçesi |
| `pekistirme.py` | GRPO kaybı, grup avantajı, Türkçe ödülü (biçim %40 + dil %60; doğruluk fonksiyonu isteğe bağlı) |
| `uretim.py` | Sıcaklık, top-p, tekrar cezası, açgözlü mod |
| `veri.py` | Satır temizleme (NFC, en az 4 kelime, Türkçe ağırlık), tekilleştirme |
| `__main__.py` | `analiz`, `butce`, `egit`, `uret` komutları |

Sohbet biçimi (SFT ve üretim):
```
<kullanıcı> soru <eos> <asistan> <düşünce> akıl yürütme </düşünce> <cevap> yanıt </cevap> <eos>
```
"Düşünme" burada bir biçim sözleşmesidir: model `<düşünce>` bloğunu önce yazmayı GRPO ödülüyle öğrenir.
Gerçek akıl yürütme kapasitesi değildir; bu bir iddia olarak sunulmuyor.

Kullanım:
```bash
cd api
python -m app.dilmodel analiz evlerinden kitaplarda geliyor
python -m app.dilmodel butce 19000000
python -m app.dilmodel egit --veri data/belgeler/*.md --cikti /tmp/model --boyut test --sozluk 800 --adim 300
python -m app.dilmodel uret --model /tmp/model --istem "Kargo ne zaman" --uzunluk 30
python -m pytest tests/test_dilmodel.py -q
```

---

## 3. Bu makinede ölçülen sonuçlar

- Biçimbilim: `evlerinden → ev+ler+in+den`, `kitabın → kitab+ın` (sözlük biçimi `kitap`), `gidiyorlar → gid+iyor+lar` (kök `git`),
  `gözlüklerimizden → gözlük+ler+imiz+den`. Kayıpsızlık testi tüm örneklerde geçiyor.
- Tokenizer: Türkçe örneklerde geri dönüşüm birebir (büyük harf ve kesme işareti dahil).
- Eğitim: 58 belge, 4.523 token, 150K parametre, 300 adım: kayıp 5.37 → 3.21. Üretilen metin hâlâ anlamsız.
- Bütçe: 19M parametre için Chinchilla ~380M token ve ~4.3·10¹⁶ FLOP. 100 GFLOP/s varsayımıyla ~5 gün (bu CPU'da).

---

## 4. Sınırlar (dürüst liste)

1. **Eğitilmiş model yok.** Bu ortam 4 çekirdek CPU ve 15 GB RAM. Anlamlı bir Türkçe model için GPU ve birkaç yüz milyon
   token gerekir. Kod hazır; eğitim başka bir makinede çalıştırılmalı.
2. **Biçimbilim sezgisel.** Sonlu durum çözümleyici değil. Kişi ekleri (yapıyorum → yap+ıyor+um) yanlış etiketlenebilir;
   yuvarlaklık uyumu kontrol edilmez; `yapacağım` gibi ünsüz yumuşaması ek içinde (k→ğ) ele alınmaz.
   Gerçek kullanım için zemberek-nlp arkasına geçilmeli.
3. **Kök sözlüğü küçük** (~50 kelime). TDK sözlüğü `sozluk=` parametresiyle verilmeli.
4. **Ödül ölçümü kaba.** Dil oranı, yabancı durak kelimelere dayanıyor. Doğruluk için görevlere özgü bir doğrulayıcı
   (`dogruluk_fn`) gerekir; bu proje için henüz yazılmadı.
5. **Değerlendirme yapılmadı.** TR-MMLU ile ölçüm sonraki adım; kullanıcı testleri sona bıraktı.
6. **Muon katsayıları ve GRPO β** bellekten alındı; kaynak kodla doğrulanmalı.
7. **Chinchilla kayıp katsayıları** farklı replikasyonlarda farklı çıktığı için kod yalnızca oranı (20×) kullanır.

## 5. Sonraki adımlar (önerilen sıra)

1. Ücretsiz Türkçe korpus (TurMix veya Ethosoft/Turkish_corpus) lisansını kontrol et; ~10–20B token ile `mini`'den başla.
2. Kumru-2B'nin tokenizer'ını ve mimarisini referans alarak `kucuk` boyutunu GPU'da eğit.
3. TR-MMLU ile ölçüm: kayıp ve doğruluk; morfoloji çözümleyicisini zemberek ile karşılaştır.
4. Sohbet verisi: Türkçe talimat veri setleriyle SFT, sonra GRPO (biçim + dil + doğruluk ödülleri).
