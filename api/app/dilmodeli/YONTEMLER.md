# Türkçe dil modeli: yöntemler, katsayılar ve araştırma notları

Tarih: 2026-12-01. Bu belge üç şeyi kaydeder: (1) GitHub'da yıldızı yüksek LLM repolarının
hangi yöntemleri kullandığı, (2) bu yöntemlerin hangi katsayılarla kurulduğu ve kaynakların
ne kadarının doğrulanabildiği, (3) Türkiye'deki Türkçe model çalışmaları. Sonunda bu projede
neyin uygulandığı, ölçülen sonuçlar ve sınırlar yer alır.

Doğrulama notu: Aşağıdaki yıldız sayıları GitHub arama API'sinden bu oturumda alındı.
Yıldızlar hızla değişir. Makale katsayıları için arama sonuçları yalnızca ikincil kaynaklardı;
bu yüzden her katsayının durumu ayrıca işaretlendi.

---

## 1. GitHub taraması: yıldızı yüksek LLM repoları

GitHub arama API'si sonuçları ilgiye göre sıralar; "tüm repolar" bir liste değildir. Aşağıdaki
tablo, konuyla ilgili en çok yıldız alan repoların bir örneklemidir.

### 1a. Eğitim, ince ayar ve hizalama

| Repo | Yıldız | Ne yapar | Bu projede |
|---|---:|---|---|
| rasbt/LLMs-from-scratch | 109.365 | PyTorch ile sıfırdan LLM, adım adım | Mimari ve eğitim döngüsü referansı |
| unslothai/unsloth | 80.576 | Hızlı LoRA/QLoRA, GRPO/DPO eğitimi | Kullanılmadı (GPU odaklı) |
| hiyouga/LlamaFactory | 76.332 | 100+ model için SFT/DPO/GRPO çatısı | Kullanılmadı; SFT/DPO yaklaşımı benzer |
| karpathy/nanoGPT | 65.239 | Minimal GPT eğitimi | Eğitim döngüsü sadeliği referansı |
| karpathy/minbpe | 11.097 | Minimal BPE | BPE eğitim/kodlama mantığı referansı |
| artidoro/qlora | 11.077 | 4-bit taban + LoRA | Kullanılmadı (GPU; CPU'da gerekmiyor) |
| bitsandbytes-foundation/bitsandbytes | 8.562 | k-bit niceleme | Kullanılmadı |
| arcee-ai/mergekit | 7.498 | Model birleştirme | Kapsam dışı |
| linkedin/Liger-Kernel | 6.718 | Triton çekirdekleri (RMSNorm, RoPE, SwiGLU) | Kapsam dışı (GPU) |
| fla-org/flash-linear-attention | 6.103 | Doğrusal dikkat varyantları | Kapsam dışı |
| KellerJordan/Muon | 2.956 | Muon optimizer | **Uygulandı** (`optim.py`) |
| eric-mitchell/direct-preference-optimization | 2.924 | DPO referans uygulaması | **Uygulandı** (`hizalama.py`) |
| microsoft/Tutel | 1.029 | MoE kütüphanesi | Kapsam dışı |
| pjlab-sys4nlp/llama-moe | 1.004 | MoE'ye dönüştürme | Kapsam dışı |

Diğer büyük çatılar (arama sonuçlarında görüldü): DeepSpeed (43.382), axolotl (12.760).
Büyük ölçekli çıkarım motorları: vLLM (97.930), nano-vllm (16.647), LMCache (12.535). Dikkat
çekirdekleri: FlashAttention (25.363), FlashMLA (13.321). Değerlendirme: openai/evals (19.822),
OpenCompass (7.656). Bunlar bu projede kullanılmadı; eğitim boyutu büyürse ilk adaylar.

### 1b. Mimari ve yeni yöntemler (ilgili örnekler)

- **Doğrusal ve hibrit dikkat**: fla-org/flash-linear-attention (6.103).
- **MoE**: Tutel (1.029), llama-moe (1.004), OLMoE (allenai/OLMoE, 1.106).
- **1.58 bit (BitNet)**: exo-explore/mlx-bitnet (308), kotak-ai/1.58BitNet (73). Küçük ölçekli deneyler.
- **Muon**: KellerJordan/Muon (2.956); flash-muon (265) ve leo-optimizer (59) türevleri.
- **GRPO / RLVR**: GRPO uygulamaları çoğunlukla çatılarda (TRL, verl, OpenRLHF). Arama
  sonuçlarında doğrudan bir yıldız sıralaması çıkmadı; doğrulanabilir ödüllü RL için
  rdi-berkeley/awesome-RLVR-boundary (94) bir kaynak listesidir.

---

## 2. Yöntemler, katsayılar ve kaynak durumu

Durum sütunu: **D** = bu oturumda ikincil kaynaktan doğrulandı; **H** = yaygın/hatırlanan
değer, makale tablosu doğrulanmadı; **?** = kaynaklar çelişiyor ya da doğrulanamadı.

| Yöntem | Katsayı / ayar (kodda) | Kaynak | Durum |
|---|---|---|---|
| RMSNorm | eps = 1e-5 | Zhang & Sennrich 2019 | H |
| RoPE | taban θ = 10000 (Llama 3 500000 kullanır) | Su ve ark. 2021 | H |
| SwiGLU | gizli = 8/3 · d, 64'ün katına yuvarlanır | Shazeer 2020 | H |
| GQA | sorgu başı / kv başı = 4 (ayarlanabilir) | Ainslie ve ark. 2023 | H |
| Bağlı gömme | giriş = çıkış ağırlığı | Press & Wolf 2017 | H |
| Başlatma | std 0.02; artık çıkış ölçeği 1/√(2L) | GPT-2 tarzı | H |
| AdamW | β = (0.9, 0.95), weight decay 0.1 | Llama 2 tarzı | H |
| Gradyan kırpma | 1.0 | Yaygın | H |
| Öğrenme oranı | %5 doğrusal ısınma, kosinüs, son değer %10 | Llama 2 tarzı | H |
| Chinchilla bütçesi | token ≈ 20 × parametre | Hoffmann ve ark. 2022 | H |
| Muon NS katsayıları | (a, b, c) = (3.4445, −4.7750, 2.0315), 5 adım | Jordan; leloykun notu | D (a, b); c için H |
| Muon lr / momentum | 0.02 / 0.95 | modded-nanogpt | ? (doğrulanamadı) |
| Muon ölçek | max(1, satır/sütun)^0.5 | Jordan | H |
| DPO | β = 0.1 | Rafailov ve ark. 2023 | H |
| GRPO kırpma | ε = 0.2 | DeepSeekMath, arXiv:2402.03300 | D (ikincil kaynaklar) |
| GRPO KL | β = 0.04 (kodda) | TRL varsayılanı | ? (ikincil kaynaklar 0.001 diyor) |
| GRPO avantaj | (r − ort) / std, grup içinde | DeepSeekMath | D |
| Morfem BPE | birleştirme yalnızca morfem içinde (eğitim kısıtı) | MorphBPE, ACL Findings 2026 | D (özet düzeyi) |

Çelişki notu: GRPO KL katsayısı için iki farklı değer var (0.04 ve 0.001). Kodda 0.04 kullanıldı
ve `hizalama.py` içinde işaretlendi. Doğrusu, makalenin tablosu okunarak ya da resmi deponun
eğitim yapılandırmasından teyit edilmeli. Muon'un lr ve momentum değerleri de aynı şekilde
teyit bekliyor.

---

## 3. Türkiye ve Türkçe model çalışmaları

- **EVREN (Savunma Sanayii Başkanlığı, SSB)**: Milli yapay zeka platformu. Haberlere göre 11
  açık ağırlıklı model tek bir OpenAI uyumlu API'ye bağlandı; kullanıcılar e-Devlet ile giriş
  yapıyor, veri Türkiye'deki GPU altyapısında işleniyor. Bir habere göre 1 Kasım 2026'ya
  kadar çağrılar ücretsizdi; ücretsiz dönemin bittiği ve sonrasında katkı tabanlı bir kredi
  modeli (veri seti yükleme, veri etiketleme, model paylaşma) olduğu bildirildi. Bu bilgiler
  haberlerden geliyor; resmi fiyat sayfası doğrulanamadı. EVREN bir **platform**: model
  ağırlıkları yayımlanan bir proje değil, bu yüzden "nasıl geliştirilmiş" sorusunun teknik
  ayrıntısı kamuya açık değil. Repodaki EVREN ile ilgili üçüncü taraf istemciler
  (evren-sdk, evren-mcp, evren-codex-proxy) bu projenin dışında ve incelenmedi.
- **Kumru (VNGRS)**: Sıfırdan eğitilmiş 7.4B parametreli Türkçe model, ayrıca 2B sürümü açık.
- **T3AI (T3 Vakfı ve Baykar iş birliği)**: Temmuz 2025'te beta, açık kaynak olarak duyuruldu.
- **Turkish-LLM (Ogulcan Aydogan)**: Turkcell-LLM-7b-v1 ve Qwen2.5-14B-Instruct tabanlı 7B/14B
  talimat modelleri, GGUF nicelenmiş sürümleriyle.
- **MODA (SIGTURK 2026)**: Sürekli ön eğitim + PEFT + model birleştirme ile modüler bir Türkçe
  LLM hattı.
- **Cevahir (myylogic/cevahir-ai, 322 yıldız)**: "Bilgiyi kanıt olarak tutan" farklı bir
  mimari iddiası. Bu repo bu oturumun GitHub erişim kapsamı dışında olduğu için okunmadı;
  yalnızca arama özetinden biliniyor.
- **Türkçe tokenizasyon araştırmaları**: TurkishTokenizer (arXiv:2508.14292, sözlük
  morfolojisi + BPE hibriti), MorphBPE (ACL Findings 2026, eğitim kısıtı), "Optimal Turkish
  Subword Strategies" (arXiv:2602.06942, BPE/WordPiece/Unigram karşılaştırması), Morpheus
  (arXiv:2606.18717, öğrenilmiş segmentasyon). Bu projede MorphBPE fikri uygulandı.
- **Türkçe NLP ve morfoloji kaynakları (GitHub)**: zemberek-nlp (1.387 yıldız, Java/Python
  morfoloji), vngrs-ai/vnlp (291), coltekin/TRmorph (203, sonlu durum), google-research/
  turkish-morphology (186, iki düzeyli), zeyrek (68), stefan-it/turkish-bert (583),
  alicankiraz1/seneca-trbench (41, Türkçe LLM benchmark), saidsurucu/TRLawBench (43, hukuk),
  MatriksData/matriks-mask (36, KVKK için PII maskeleme). Türkçe morfoloji kaynakları
  (zemberek, TRmorph) bu projede kullanılmadı; sözlüksüz soyma uygulandı (aşağıda).

---

## 4. Bu projede uygulananlar

Kod `api/app/dilmodeli/` altında. Tüm bileşenler sıfırdan, yerelde, ücretsiz çalışır.

| Dosya | İçerik | Yöntem |
|---|---|---|
| `filoloji.py` | Türkçe harf (I/İ), ünlü uyumu (2'li kalınlık), ek kalıpları (ler/lar, da/de/ta/te, (y)I, (n)In...), sert ünsüz yumuşaması, sözlüksüz morfem parçalama | Arşifonem kuralları |
| `tokenizer.py` | Byte-level BPE; birleştirme yalnızca morfem içinde; kayıpsız encode/decode | MorphBPE fikri (eğitim kısıtı) |
| `model.py` | Decoder-only Transformer: RMSNorm, RoPE, SwiGLU, GQA, bağlı gömme, nükleus örnekleme | Llama tarzı |
| `optim.py` | Muon (Newton-Schulz) + AdamW hibriti, kosinüs öğrenme oranı takvimi | Muon, Chinchilla oranı |
| `egitim.py` | Ön eğitim döngüsü, perplexity, kayıt/yükleme, Chinchilla bütçesi | Ön eğitim |
| `gorev.py` | Doğrulanabilir ek görevleri (kök + ek → tek doğru biçim), eğitim/test kök ayrımı | RLVR ödülü |
| `hizalama.py` | SFT kaybı, DPO kaybı, GRPO avantajı + kırpılmış kayıp + k3 KL, doğruluk ölçümü | SFT, DPO, GRPO |
| `__main__.py` | CLI: `tokenizer`, `egit`, `uret`, `sft`, `grpo`, `karsilastir` | — |

Örnek komutlar (`api/` klasöründe):

```bash
python -m app.dilmodeli tokenizer --girdi data/belgeler/*.md --cikti veri/tokenizer.json --boyut 4096
python -m app.dilmodeli karsilastir --girdi data/belgeler/*.md --boyut 1024
python -m app.dilmodeli egit --metin data/belgeler/*.md --tok veri/tokenizer.json --cikti veri/model.pt --adim 300
python -m app.dilmodeli sft  --model veri/model.pt --tok veri/tokenizer.json --cikti veri/model_sft.pt --adim 1500
python -m app.dilmodeli grpo --model veri/model_sft.pt --tok veri/tokenizer.json --cikti veri/model_grpo.pt --adim 20
python -m app.dilmodeli uret "Kargo" --model veri/model.pt --tok veri/tokenizer.json
```

### Tasarım kararları

- **Morfem kısıtı yalnızca eğitimde değil, kodlamada da uygulanır.** Bu, eğitim ve çıkarımın
  aynı parçalamayı kullanmasını sağlar. MorphBPE makalesi de kısıtın eğitimde olduğunu, çıkarımda
  standart BPE gibi davrandığını belirtir; burada iki aşama da aynı kuralı izler.
- **Tokenizer kayıpsız.** Taban alfabe 256 bayt, birleştirmeler bayt dizisi üzerinde yapılır. Türkçe
  karakterler ve emoji dahil her metin geri çözülür.
- **Ücretsiz ödül.** GRPO'nun ödülü bir kurala dayanır (ek fonksiyonu tam eşleşme). İnsan etiketi,
  ücretli API veya hakem modeli gerekmez.
- **Eğitim ve test kökleri ayrı.** Genelleme ölçümü görülmemiş köklerde yapılır; eğitim kökleri
  test için kullanılmaz.

---

## 5. Ölçülen sonuçlar (bu oturum)

Ortam: CPU, PyTorch 2.15. Veri: repodaki `api/data/belgeler/*.md` (küçük, ~9 belge).

**Tokenizer (kelime başına token, düşük = verimli)**, 1024 sözcük, aynı derlem:

| Mod | Kelime başına token |
|---|---:|
| Düz BPE | 2.259 |
| Morfem duyarlı BPE | 2.811 |

Bu sonuç bir **bulgudur**: küçük derlemde ve küçük sözcük dağarcığında morfem kısıtı sıkıştırmayı
düşürüyor, çünkü birleştirmeler sınırları aşamıyor. MorphBPE'nin avantajı büyük derlem ve büyük
sözcük dağarcığında beklenir; bu iddia burada doğrulanmadı. Daha büyük bir Türkçe derlem
(ücretsiz kaynaklar için bkz. §6) ile tekrar ölçülmeli.

**Ön eğitim (300 adım, 0.5M parametre, 6K token)**: kayıp 4.04 → 0.87, derlem perplexity 2.25.
Aşırı küçük veri üzerinde ezber; genelleme anlamına gelmez.

**Ek üretimi (doğruluk, açgözlü)**:

| Aşama | Eğitim kökleri | Görülmemiş (test) kökler |
|---|---:|---:|
| Ön eğitimli model | — | 0.000 |
| SFT sonrası (58 kök, 1500 adım) | yüksek (birim testte ≥0.6 doğrulandı) | 0.000 |

Model eğitim köklerinde ekleri doğru üretiyor (`ev → evler/evi/eve`). Görülmemiş bir kökte
(`dağıtım`) ise eğitimdeki `dağ` kökünü kopyalıyor. 0.5M parametreli bir model ve ~58 kökle
genelleme kurulamıyor. Bu, pipeline'ın çalıştığını ama modelin henüz bir şey genellemediğini
gösteriyor. Doğruluk artırmak için daha büyük model, daha çok ve çeşitli kök/cümle gerekir.

**GRPO**: SFT yapılmamış modelde ödül 0 olduğu için grup farkı yok ve güncelleme yok (beklenen
davranış). SFT (14 eğitim kökü) sonrası 4 GRPO adımında eğitim köklerinde ortalama ödül 0.99'a
çıktı; aynı modelin görülmemiş köklerdeki doğruluğu 0.000 kaldı. Yani GRPO ödülü eğitim
görevlerinde öğrenildi ama genellemedi.

---

## 6. Sınırlar ve sonraki adımlar

**Sınırlar (bilerek açık bırakıldı):**
- Sözlüksüz morfem parçalama yanlış bölebilir (`masa → mas|a`, `araba → arab|a`). Tokenizer için
  kayıpsız olduğundan zararsız, ama dilbilgisel analiz değildir. Zemberek veya TRmorph ile
  karşılaştırma yapılmalı.
- Ünlü düşmesi (burun→burnu) ve bazı ödünç kelime istisnaları (saat→saati) modellenmedi.
  `saat + (y)I` şu anda `saatı` üretiyor; doğrusu `saati`. Bu bir bilinen sınırlama.
- Ünlü uyumu yalnızca kalınlık (2'li) için kontrol edilir; düzlük (4'lü) yalnızca ek seçiminde
  kullanılır.
- GRPO'nun KL katsayısı ve Muon'un lr/momentum değerleri doğrulanmadı (§2).
- Eğitim CPU'da küçük ölçekte yapıldı. Gerçek bir Türkçe model için GPU ve büyük derlem gerekir.

**Ücretsiz veri kaynakları (erişim ve lisans her biri için ayrıca kontrol edilmeli):**
Türkçe Vikipedi dökümü, mC4/OSCAR'ın Türkçe bölümleri, Türkçe haber ve hukuk metinleri (kamu
kaynakları). Bu oturumda Hugging Face erişimi test edilmedi.

**Sonraki adımlar (öncelik sırasıyla):**
1. Büyük bir Türkçe derlemle `karsilastir` ölçümünü tekrarla; morfem kısıtının etkisini ölç.
2. Muon lr/momentum ve GRPO KL için makale tablolarını oku, katsayıları güncelle.
3. Morfem parçalamayı Zemberek çıktısıyla karşılaştırarak doğrula.
4. Model boyutunu büyüt; genelleme için daha çok kök ve cümle üret (ek görevlerini genişlet).

---

## 7. Testler

```bash
cd api && python -m pytest -q tests/test_dilmodeli.py
```

Bu oturumda: **51 test geçti** (filoloji, tokenizer, model, Muon, kayıp fonksiyonları, SFT,
GRPO adımı). Torch yoksa model testleri `importorskip` ile atlanır; filoloji ve tokenizer testleri
torch olmadan çalışır.

Tüm proje testleri: 177 geçti, 3 başarısız. Başarısızlar `tests/test_cv.py` ve
`tests/test_cv_web.py` içinde; sistemdeki eski `cryptography` paketinin `fpdf` ile
Rust panic'i üretmesinden kaynaklanıyor (ortam sorunu, bu değişikliğin parçası değil).
