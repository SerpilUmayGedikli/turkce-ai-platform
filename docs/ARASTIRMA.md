# Türkçe düşünen, filolojik özellikli ücretsiz YZ — araştırma notları

**Kaynak güvenilirliği.** Bu oturumda arxiv.org ve GitHub'a doğrudan erişim yoktu; bilgiler web arama özetlerinden
geldi. `[D]` = arama sonucunda doğrulandı, `[H]` = eğitim bilgimden/literatürden hatırlanan (kullanmadan önce kaynağından
teyit edin). **GitHub yıldız sayıları doğrulanamadı**; "çok yıldızlı" repolar yalnızca bilinen popülerliğe göre listelendi.

## 1. Türkçenin YZ için zorlukları (filolojik özellikler)
| Özellik | Sorun | Bu projedeki karşılığı |
|---|---|---|
| Sondan eklemeli yapı (`evlerimizden`) | Tek sözcük = çok sayıda biçim, seyrek veri, İngilizce BPE'de token şişmesi | `morfoloji.py` + morfem-farkında BPE |
| Ünlü uyumu (büyük/küçük) | Model ek biçimini kökten doğru seçmeli | `degerlendirme.uyum_testi` (minimal çiftler) |
| Ünsüz benzeşmesi/yumuşaması (`kitap→kitabı`, `-da/-ta`) | Kök biçim değişir | Ek üretici `_uret`, BPE kök varyantlarını öğrenir |
| `İ/ı`, `I/i` | `lower()` yanlış (`İ→i̇`), `I→i` yanlış | `tr_kucuk/tr_buyuk`; NFC normalizasyonu harfleri bozmaz |
| Serbest sözcük sırası, düşen özne | Dikkat uzun menzilli bağımlılık | RoPE + 1024+ bağlam |
| Kesme işareti (`İstanbul'da`) | Özel ad + ek sınırı | Bölücü kesmeyi sınır sayar |

## 2. Türkçe tokenizer/morfoloji literatürü
- **TurkishTokenizer (arXiv 2508.14292)** [D]: sözlük tabanlı morfolojik bölütleme + BPE yedek; TR-MMLU'da %TR (Türkçe token yüzdesi) 90.29 raporlanmış (yazarların kendi ölçümü).
- **Altınok, "Optimal Turkish Subword Strategies at Scale" (arXiv 2602.06942)** [D]: BPE/WordPiece/Unigram × derlem × sözcük hazinesi boyutu × morfoloji etkileşimi; morfolojik tanılama aracı. (Ayrıntı sayılarına erişemedim.)
- **MAFEX / Tokenization-Morphology Misalignment (SIGTURK 2026, 1.19)** [D]: Zemberek ile token–morfem hizalama matrisi.
- **Başar & Bisazza (SIGTURK 2026)** [D]: morfolojik hizalama ile sözdizimi başarımı kabaca ilişkili.
- **Morpheus (arXiv 2606.18717)** [D]: Türkçe için nöral morfoloji-farkında tokenizer + sözcük gömmesi.
- **TR-MMLU (arXiv 2508.13044)** [D]: ~6.200 soruluk Türkçe anlama/akıl yürütme ölçütü.
- **Cetvel** [D, Kumru kartı]: 26 görevli Türkçe NLP ölçütü.
- Morfessor/Zemberek/TRMorph/Zeyrek [H]: klasik gözetimsiz/kural tabanlı çözümleyiciler (Zemberek-NLP Java; Zeyrek Python, Apache/MIT tipi lisanslar).

## 3. Türkiye'de ve Türkçede yapılanlar
- **TÜBİTAK BİLGEM "BİLGE"** [D]: Sanayi ve Teknoloji Bakanlığı himayesinde yerli Türkçe büyük dil modeli ailesi; haberlerde boyutlar tutarsız (1,9B–27B/37B), "1 trilyon kelime" ham veri iddiası, TÜBİTAK'ın ARF yüksek başarımlı kümesinde eğitim; Türkçe LLM sektörel uyarlama çağrısı (proje başına ≤50 M TL). Mimari/veri ayrıntısı **kamuya açık değil**. "Evren" adlı bir proje bulamadım; BİLGE'yi kastediyorsanız yukarıdaki durum geçerli.
- **VNGRS Kumru** [D]: 7.4B (açık: Kumru-2B, Apache-2.0), **sıfırdan** Türkçe; 500 GB temizlenmiş/tekilleştirilmiş derlem, ~300B token; SFT ~1M örnek; **BPE 50.176 sözcük** + düzenli-ifade ön-tokenizer; bağlam 8192; kendi iddiasına göre diğer açık modeller %38–98 daha çok token harcıyor.
- **Turkcell-LLM-7b-v1** [D]: Mistral tabanlı, Türkçe için sözcük hazinesi genişletme (≈48.4k) + 5B token sürekli ön-eğitim.
- **Trendyol LLM** [D kısmen]: TR/EN 7B–70B; ayrıntı bulunamadı. **Teknofest Türkçe LLM yarışması** var [D].
- **ogulcanaydogan/Turkish-LLM** [D]: Qwen2.5-14B / Turkcell-7B üstüne SFT+DPO boru hattı (LowResource-LLM-Forge).
- Ders: Türkiye'deki başarılı yollar iki türlü: (a) **sıfırdan Türkçe-ağırlıklı küçük/orta model + Türkçe tokenizer** (Kumru), (b) **güçlü açık modele sürekli ön-eğitim + SFT/DPO** (Turkcell, Turkish-LLM). Sıfır bütçede gerçekçi olan (b)'dir; bu repo (a)'nın küçük ölçekli, öğretici ve tam kontrollü halini verir.

## 4. Çok yıldızlı repolar ve kullandıkları tarif
| Repo | Öne çıkan yöntem / katsayı | Kaynak |
|---|---|---|
| karpathy/nanoGPT, build-nanogpt | GPT-2 124M: tepe LR **6e-4** (bir çalışmada 5e-4), AdamW b=(0.9,0.95), wd 0.1, cosine, clip 1.0, ~0.5M token batch | [H]; 5e-4 [D] |
| huggingface/smollm (SmolLM3) | AdamW b=(0.9,0.95), **wd 0.1, clip 1.0, LR 2e-4**, küresel batch **2.36M token**, seq 4096, **WSD**: 2000 warmup + son %10 doğrusal sönüm, 11.2T token, 3 aşamalı veri karışımı | [D] |
| jzhang38/TinyLlama | Llama-2 mimarisi, GQA, SiLU/SwiGLU, FlashAttn, FSDP, SlimPajama+StarCoder 1B/3T token | [D] özet; LR/batch ayrıntısı [H]: LR 4e-4, batch 2M token |
| allenai/OLMo | Tamamen açık veri+kod; batch 1024×2048 token ölçeği | [D] kısmen |
| meta-llama / Qwen3 / Gemma | RMSNorm, RoPE, GQA, SwiGLU, QK-norm (Qwen3/Gemma) | [H] |
| Moonshot "Muon is Scalable", modded-nanoGPT | Muon optimizer ~2x veri verimliliği iddiası (≥10B ölçekte teyit istenir) | [H]; playbook'ta soru olarak geçiyor [D] |
| huggingface/datatrove, FineWeb/FineWeb-2 | Gopher/C4 tarzı kalite filtreleri, MinHash tekilleştirme, 1000+ dilde `tur_Latn` | [H] |
| hiyouga/LLaMA-Factory, unslothai/unsloth, axolotl, huggingface/trl | LoRA/QLoRA, SFT, DPO; LoRA r=16, alpha=32, LR 1e-4–2e-4 | [H] |
| SmolTulu / Power Scheduler / WSqD | Yüksek LR/batch oranı küçük modelde SFT'de işe yarar; batch/token'dan bağımsız LR çizelgesi | [D] başlıklar |

## 5. Bu projede seçilen katsayılar ve gerekçe
| Bileşen | Seçim | Neden |
|---|---|---|
| Mimari | RMSNorm pre-norm, RoPE (θ=10⁴), GQA (kv=bas/3), SwiGLU (ffn≈8/3·d), QK-norm, bağlı gömme | Llama/SmolLM/Qwen3 ortak tarifi; küçük modelde bağlı gömme parametre kazandırır |
| Ölçekler | tiny≈5M (CPU duman), **kucuk≈110M** (Colab T4/Kaggle), orta≈350M | Ücretsiz GPU bütçesi |
| Tokenizer | morfem-farkında BPE, 32k (iyi veriyle 48–50k denenebilir), rakamlar tek tek, byte-level | Kumru 50k, Turkcell 48k; 32k küçük model için gömme maliyetini sınırlar |
| Optimizer | AdamW β=(0.9,0.95), eps 1e-8, wd 0.1 (yalnız matrisler), clip 1.0 | SmolLM3/nanoGPT |
| LR | tiny 1e-3, kucuk 6e-4, orta 3e-4 | GPT-3 ölçek tablosu; büyüdükçe düşer |
| Çizelge | WSD (200 warmup, son %10 doğrusal → 0) | SmolLM3; durdur-uzat esnekliği (ücretsiz oturum kesintileri için ideal) |
| Token bütçesi | ≈20 token/parametre (Chinchilla [H]) → 110M için ≈2.2B token; küçük modelde 5–10× fazlası da fayda sağlar | |
| Batch | ~0.25–0.5M token/adım (parti×birikim×ctx) | nanoGPT/TinyLlama ölçeği |
| Duyarlık | bf16 varsa, yoksa fp16+GradScaler | T4 bf16 desteklemez |
| SFT | yalnız asistan kayıp maskesi, LR ≈ ön-eğitimin 1/10'u (6e-5), 3 epoch | |

## 6. "Türkçe filolojik düşünme" için ek öneriler (uygulanacak sıradaki adımlar)
1. **Derlem**: `fineweb-2/tur_Latn` + Vikipedi + akademik (dergipark) açık metinler; ≥10B token için `datatrove` ile ölçekle.
2. **Gelişmiş bölücü**: Zeyrek/Zemberek çıktısıyla altın etiketli bölütleme; `tokenizer_olc` ile `morfem_siniri_hizalama` ölçümü (şu anki sözlük-MDL bölücü sezgiseldir).
3. **Sürekli ön-eğitim yolu**: Elde GPU yoksa Qwen/Gemma/SmolLM tabanına Türkçe sözcük hazinesi genişletme + LoRA (Turkcell yöntemi).
4. **Değerlendirme**: Cetvel + TR-MMLU + bu repodaki ünlü uyumu minimal çiftleri; hizalama sonrası DPO.
5. **Dürüstlük**: 110M model akıcı Türkçe üretir ama "düşünme"/bilgi sınırlıdır; bu repo yöntemi ve altyapıyı sağlar, GPT-sınıfı yetenek vaat etmez.
