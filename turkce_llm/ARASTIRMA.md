# Türkçe LLM Araştırması — yöntemler, repolar, katsayılar, yerli çalışmalar

> Durum: 2026-12-04. Web araması + bilgi birikimi. **Doğrulanmamış** bilgiler "(?)" ile işaretli.
> GitHub yıldız sayıları canlı çekilmedi (ortam kısıtı); "çok yıldızlı" ifadesi genel bilgidir.

## 1. Türkçe'nin yarattığı mühendislik sorunları
| Özellik | Sorun | Bu projedeki karşılık |
|---|---|---|
| Çekimli/bitişken yapı (ev-ler-imiz-den) | Sözcük başına çok token ("Türkçe vergisi") | Biçimbirim-bilinçli BPE (`tokenizer.py`) |
| İ/ı, I/i büyük-küçük harf | `lower()` hatalı (İ→i̇) | `dilbilgisi.kucuk_harf` |
| Ünlü uyumu, ünsüz benzeşmesi | Ek seçimi hataları | Üretim ve **ünlü uyumu minimal-çift testi** (`degerlendir.py`) |
| Kesme işaretli özel ad (Ankara'dan) | Ek ayrı token olmalı | `on_bol` kesmeden böler |
| Az veri (İngilizceye göre) | Aşırı eğitim/ezber | Kalite süzgeci + tekilleştirme, 4+ epoch'a kadar tekrar ucuz (Muennighoff 2023) |

## 2. Güncel yöntemler (mimari → veri → eğitim → hizalama)
- **Mimari:** Llama-3 reçetesi: RMSNorm (pre-norm), RoPE (θ=500k), GQA, SwiGLU (d_ff≈8/3·d), bias yok, bağlı gömme (küçükte). Kumru = Mistral-v0.3 ≈ Llama-3 mimarisi.
- **Tokenizer:** BPE 32–50k. Kumru 50 176. Morfoloji-öncelikli hibrit (arXiv 2508.14292): TR-MMLU'da %90,3 "Turkish Token %", %85,8 saf token. "Optimal Turkish Subword Strategies at Scale" (2602.06942): veri–sözlük–morfoloji etkileşimi; sözlük boyu ve veri miktarı morfolojiden önce gelir. Morpheus (2606.18717): ters çevrilebilirlik ↔ morfolojik hizalama ödünleşimi → bu projede ayraç silinerek **kayıpsız çözüm** sağlanır.
- **Veri:** FineWeb-2 (tur_Latn), Wikipedia-tr, CulturaX; Gopher/FineWeb kalite kuralları, MinHash/özet tekilleştirme; sentetik veri (Cosmopedia / FineWeb-Edu mantığı: LLM sınıflandırıcıyla "eğitici" puanı, ≥3 tut).
- **Eğitim:** AdamW (β2=0.95), bf16, z-loss, cosine veya **WSD** (SmolLM, MiniCPM), gradyan kırpma 1.0.
- **Devam ön-eğitimi (CPT):** güçlü açık modele Türkçe veri + tokenizer genişletme. Turkcell-LLM-7b-v1 (Mistral-7B tabanlı, 5 milyar token Türkçe, DoRA sonra LoRA, tokenizer genişletildi, Apache-2.0); BİLGE-gemma3-27B-it benzer (CPT).
- **İnce ayar:** SFT + LoRA (r=16, α=32, lr 2e-4), sonra DPO/ORPO (β≈0.1, lr 5e-7–5e-6). Maske: yalnız asistan token'ı.
- **Değerlendirme:** TR-MMLU, Cetvel (arXiv 2508.16431), TabiBERT-benchmark (2512.23065), kendi ünlü-uyumu sınaması.
- **Damıtma:** Çevrimdışı yanıt-tabanlı bilgi damıtma (arXiv 2601.16219) — alan uzmanlığı için ucuz yol.

## 3. Çok yıldızlı repolar ve katsayıları
| Repo | Ne için | Katsayılar |
|---|---|---|
| karpathy/nanoGPT | en sade GPT-2 | lr 6e-4 → 6e-5 (cosine), β=(0.9, 0.95), wd 0.1, warmup 2000, clip 1.0, batch ≈0.5M token |
| jzhang38/TinyLlama | 1.1B, 3T token | lr 4e-4 (min 4e-5), batch 2M token, wd 0.1, clip 1.0, 22 katman, d=2048, GQA 4 kv-head, 32k sözlük |
| Lightning-AI/litgpt | 20+ model, LoRA/QLoRA | LoRA r=8-16, α=2r, lr 3e-4(FT), warmup 100 adım |
| huggingface/smollm / nanotron | SmolLM2 135M-1.7B | lr 3e-3→küçük, **WSD**, 11T token, kalite-karışım (FineWeb-Edu) |
| huggingface/trl, axolotl, unsloth | SFT/DPO/LoRA | DPO β 0.1; LoRA r 16/α 32; lr 2e-4 |
| meta-llama/llama3 (makale) | referans | lr 3e-4 (8B) → 1.5e-4 (70B), cosine, warmup 8000, batch 4M→16M token, wd 0.1, β2=0.95, RoPE θ=500k |
| EleutherAI/gpt-neox, Mistral | referans | Pythia: lr 6e-4(160M)…1.2e-4(6.9B) → boyutla azalan LR |
| allenai/OLMo | tam açık | lr 4e-4 (1B), wd 0.1, β2=0.95, z-loss 1e-5, QK-norm (isteğe) |
| deepseek-ai (V2/V3) | MoE, MLA | AdamW β2=0.95, wd 0.1; multi-token prediction |

Kural özeti: parametre arttıkça tepe LR azalır (6e-4 @125M → 3e-4 @1B ölçeği ≈ 1/√ort. oranında), β2 0.95, wd 0.1, batch büyüdükçe warmup uzar. Chinchilla ≈20 token/param; küçük modelde 100–300 token/param (SmolLM, Llama-3) ağırlık-başına en iyi sonuç.

## 4. Türkiye'de yapılanlar
| Proje | Özet |
|---|---|
| **TÜBİTAK BİLGEM — BİLGE** | Ekim 2024'te "Türkçe Büyük Temel Dil Modeli" olarak başladı; Bilge-1B-base ve 9B-base **sıfırdan**, Bilge-gemma3-27B-it **CPT**. Tokenizer'dan eğitim altyapısına yerli. Kamu verisi planlı; 11 Aralık (?) erişim. |
| **VNGRS Kumru** (2B açık, 7.4B) | Mistral-v0.3/Llama-3 mimarisi; BPE 50 176; 500 GB temiz veri ≈300B token; 45 gün H100/H200; 8k bağlam; SFT 1M örnek. Teknik rapor yok. |
| **Trendyol-LLM** | Mistral/Llama/Qwen3 tabanı, TR/EN, LoRA ile CPT+SFT (7B–70B). |
| **Turkcell-LLM-7b-v1** | Mistral-7B + genişletilmiş tokenizer, 5B token, DoRA→LoRA. |
| **HAVELSAN MAIN** | 9B, açık kaynaktan özgün mimari (?). |
| **TURNA** (boun-tabi) | 1.1B T5 kodlayıcı-çözücü, unigram sözlük, ~OSCAR/OPUS/Wiki. |
| **BERTurk, TabiBERT, Mecellem** | Kodlayıcı modeller; Mecellem hukuk alanında sıfırdan+CPT. |
| **"Evren"** | Aramalarda doğrulanabilir bir model bulunamadı (?). Turkcell/TÜBİTAK adı kastediliyorsa yukarıdakilerle örtüşür; kaynak verirseniz eklerim. |

**Çıkarım:** Yerli projelerin ortak dersleri: (1) kendi tokenizer, (2) 300B+ token temiz veri, (3) açık mimari (Llama/Mistral) + yerli veri, (4) güçlü açık modele CPT en ucuz yol. Bu depo sıfırdan eğitim ve LoRA/CPT'ye uygun çatıyı verir; **bedava donanımda (Colab/Kaggle T4-P100) gerçekçi hedef 25–125M parametre**. Kendi başına "Türkçe düşünen" 7B+ model için GPU-ay gerekir — ücretsiz yol: Bilge/Kumru-2B gibi açık ağırlıklara `lora.py` ile ince ayar.

## 5. Kaynaklar
- TURNA: arXiv 2401.14373 · Kumru: HF vngrs-ai/Kumru-2B, medium.com/vngrs/kumru-llm · Turkcell-LLM-7b-v1: HF TURKCELL
- Morfoloji-öncelikli tokenizer: arXiv 2508.14292 · Subword stratejileri: 2602.06942 · Morpheus: 2606.18717
- Cetvel: 2508.16431 · TabiBERT: 2512.23065 · Mecellem: 2601.16018 · Damıtma: 2601.16219 · TinyLlama: 2401.02385
- BİLGE: bilge.gov.tr, euronews (2026-12-02) · "Turkish tax": huggingface.co/blog/serkanpeker/turkish-tax
