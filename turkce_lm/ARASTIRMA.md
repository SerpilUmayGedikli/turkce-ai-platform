# Türkçe Dil Modeli Araştırma Notları

Amaç: tamamen ücretsiz araçlarla, Türkçenin biçimbilimsel (morfolojik) yapısını gözeten, sıfırdan eğitilebilir küçük bir dil modeli.

> Dürüstlük notu: Aşağıdaki bilgiler web aramasından alındı. Yıldız sayıları ve hiperparametrelerin çoğu **doğrulanmadı**; "doğrulandı" yazmayanları kendi kaynağından kontrol edin. Makale sayıları ön-baskı (preprint) iddialarıdır.

## 1. Türkiye'deki ve Türkçe modeller

| Model | Ne yapılmış | Bu projeye dersi |
|---|---|---|
| **BİLGE** (TÜBİTAK BİLGEM) | Ulusal Türkçe temel model ailesi; ~1 trilyon kelimelik ham veri, uçtan uca yerli. Boyutlar kaynaklara göre tutarsız (1,9B / 27B / 37B / 122B). Teknik rapor bağımsız doğrulanmadı. "TRGPT"/"Evren" adına rastlanmadı. | Veri havuzu + temizleme en büyük yatırım. |
| **Kumru** (VNGRS) | 7,4B, sıfırdan Türkçe; ~500 GB temizlenmiş/dedupe metin, ~300B token; sonra ~1M örnekle SFT. 2B sürümü açık. | Tek dilli sıfırdan eğitim + sıkı dedupe + SFT hattı. |
| **Turkcell-LLM-7b** | Mistral-7B + genişletilmiş Türkçe tokenizer; ~5B token DoRA, sonra LoRA SFT. | Düşük bütçede: mevcut modele Türkçe uyarlama. |
| **Trendyol-LLM** | Llama/Qwen tabanlı, LoRA ile ~180k Türkçe talimat. | Ucuz yol: PEFT + talimat verisi. |
| **TURNA** (Boğaziçi) | 1,1B encoder-decoder, UL2 hedefleri. | Üretim + anlama için UL2 karışık hedef. |
| **cosmosGPT** (arXiv 2404.17336) | Tek dilli Türkçe küçük GPT. | Küçük tek dilli model çok dilli devlerle yarışabilir. |
| **TR-MMLU** (arXiv 2501.00593) | Türkçe değerlendirme ölçütü. | Test aşamasında kullanılacak ölçüt. |

## 2. Yeni yöntemler (Türkçe'ye özel)

1. **Biçimbirim-bilinçli tokenizer.** Türkçe sondan eklemeli: tek kökten yüzlerce yüzey biçimi. Düz BPE kelimeleri anlamsız parçalara böler.
   - TurkishTokenizer (arXiv 2508.14292): sözlük tabanlı kök+ek ayrıştırma, yedek olarak alt-sözcük; TR-MMLU'da %90,29 "Türkçe token yüzdesi" (iddia).
   - Altinok (arXiv 2602.06942): BPE/WordPiece/Unigram × veri × sözlük boyutu sistematik karşılaştırma; ek kesinliği (suffix precision) ve kök oranı tanılamaları.
   - Morpheus (arXiv 2606.18717): öğrenilmiş biçimbirim sınırları, geri-çevrilebilir.
   - **Bu projede:** kural tabanlı hafif ek ayırıcı (ünlü uyumuna duyarlı) + BPE. Bkz. `tokenizer.py`.
2. **Doğru küçük/büyük harf.** `I/ı` ve `İ/i` — Python `.lower()` "İ" → "i̇" (birleşik nokta) üretir. Önişlemde Türkçe kuralı şart.
3. **Ünlü uyumu / ek ailesi.** Ekler arketip olarak (`lAr`, `DA`, `Hn`) gruplanabilir; gömme parametrelerini paylaştırmak ve aday kontrolü için kullanılabilir. Bu sürümde yalnızca ayırmada kullanıldı.
4. **Dedupe + kalite süzgeci.** Kumru ve BİLGE'nin ortak noktası. MinHash/ tam-satır dedupe, dil tanıma, uzunluk/alfabe oranı süzgeci. Bkz. `veri.py`.

## 3. Mimari / eğitim yöntemleri (açık kaynak, çok yıldızlı depolar)

Kaynaklar: karpathy/nanoGPT, karpathy/nanochat, KellerJordan/modded-nanogpt, Llama/Qwen/Gemma teknik raporları, huggingface/smollm.

| Yöntem | Neden | Bu projede |
|---|---|---|
| RMSNorm (pre-norm) | LayerNorm'dan ucuz, kararlı | evet |
| RoPE | göreli konum, uzunluk genelleme | evet, θ=10000 |
| SwiGLU FFN | GELU'dan iyi; gizli boyut ≈ 8/3·d | evet |
| GQA (grouped-query attention) | KV önbelleği küçük | evet |
| QK-norm | dikkat logit patlamasını önler (modded-nanogpt, nanochat) | evet |
| Bağlı gömme (tied embeddings) | küçük modelde parametre tasarrufu | evet |
| Bias yok | basitlik | evet |
| **Muon** optimizer (2B matrisler) + AdamW (gömme/norm) | modded-nanogpt hız rekorlarının çekirdeği; ~%1,3-2x veri verimi (iddia) | evet, `optim.py` |
| Newton–Schulz ortogonalleştirme katsayıları (3.4445, −4.7750, 2.0315), 5 adım | Muon'un yaygın quintic katsayıları (KellerJordan) | evet |
| WSD / cosine çizelge + warmup | WSD: sürekli eğitim ve kolay devam | WSD varsayılan |
| Gradyan kırpma 1.0, AdamW β=(0.9,0.95), wd 0.1 | Llama/nanoGPT ortak ayarı | evet |
| bfloat16 + torch.compile (opsiyonel) | hız | opsiyonel |
| Sonradan: SFT (LoRA), DPO | talimat takibi | `ileri_adimlar` bölümü |

Başlangıç katsayıları (nanoGPT/nanochat/modded-nanogpt'den türetilmiş; **kendi veride ayarlayın**):
- AdamW lr ≈ 6e-4 (küçük model), gömme lr daha yüksek olabilir; Muon lr ≈ 0.02, momentum 0.95 (0.85→0.95 ısınma), nesterov.
- Muon güncellemesi `max(1, rows/cols)^0.5` ile ölçeklenir.
- Batch ≈ 0.5M token (bütçeye göre aşağı), bağlam 512–1024.

## 4. Ücretsiz altyapı

- Veri: Hugging Face `wikimedia/wikipedia` (20231101.tr), `uonlp/CulturaX` (tr), `HuggingFaceFW/fineweb-2` (tur_Latn), OSCAR. Lisansları kontrol edin.
- Hesap: Google Colab / Kaggle ücretsiz GPU (T4/P100, haftalık kota), CPU ile mini model.
- Hiç bağımlılık: PyTorch (CPU sürümü ücretsiz), standart kütüphane.

## 5. Gerçekçi beklenti

Ücretsiz GPU ile eğitilen 20–120M parametreli bir model akıcı Türkçe cümle üretir ama bilgi/akıl yürütme sınırlıdır. "Türkçe düşünen" iddiası ancak ölçülürse anlam taşır: bkz. test aşaması (TR-MMLU alt kümesi, bits-per-byte, biçimbirim doğruluğu).

## 6. Sonraki adımlar
1. Colab'da ~50M model, Wikipedia-tr + CulturaX-tr alt kümesi ile eğitim.
2. Tokenizer karşılaştırma deneyi: düz BPE vs biçimbirim-BPE (aynı sözlük boyutu), bits-per-byte ile.
3. SFT: açık Türkçe talimat veri kümeleri + LoRA.
4. Değerlendirme: TR-MMLU, kendi biçimbilim testleri.

## Kaynaklar
- https://arxiv.org/html/2508.14292v2 · https://arxiv.org/html/2602.06942v1 · https://arxiv.org/html/2606.18717
- https://arxiv.org/html/2404.17336v1 · https://arxiv.org/html/2501.00593v2 · https://aclanthology.org/2024.findings-acl.600.pdf
- https://medium.com/vngrs/kumru-llm-34d1628cfd93 · https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1
- https://github.com/KellerJordan/modded-nanogpt · https://github.com/karpathy/nanochat
- https://www.alomaliye.com/2026/07/30/yerli-dil-modeli-bilge-kullanima-aciliyor/
