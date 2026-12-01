# Sıfırdan Türkçe Dil Modeli (`app.dilmodeli`)

Tamamen açık kaynak, ücretsiz ve yerelde çalışan bir Türkçe dil modeli iskeleti:
**morfoloji-farkındalıklı tokenizer + modern decoder-only Transformer + Muon optimizer**.
API anahtarı, dış model ya da ücretli servis yok.

> **Dürüst sınır:** Bu, bir *mimari ve eğitim hattı*dır. Repodaki ~48 KB Türkçe metinle
> eğitildi; model Türkçe kalıplar üretir ama bilgi ve akıl yürütme yoktur (ezber belirgin).
> Gerçek bir Türkçe model için milyarlarca token ve GPU gerekir. Aşağıdaki "Eğitim" bölümü
> bunun nasıl ölçekleneceğini anlatır.

## Kullanım (api/ klasöründen)

```bash
python -m app.dilmodeli egit ../README.md data/belgeler eval/sonuclar --cikti out/tr_lm --adim 1500
python -m app.dilmodeli uret --model out/tr_lm --istem "Kargo " --en-fazla 60
python -m app.dilmodeli degerlendir --model out/tr_lm ../README.md data/belgeler
python -m pytest -q tests/test_dilmodeli.py      # 21 test, torch yoksa torch testleri atlanır
```

Gereksinimler: `torch`, `numpy`. CPU'da 1500 adım yaklaşık 2 dakika sürer (4 çekirdek).

## Mimari ve yöntemler

| Bileşen | Dosya | Yöntem | Katsayı / ayar | Kaynak |
|---|---|---|---|---|
| Morfoloji | `morfoloji.py` | Kural tabanlı ek ayırma + kalınlık-incelik (ünlü uyumu) kontrolü. Ek listesi, kökte en az 2 harf | Tek harfli ekler yok | Türkçe eklemeli yapı; sözlüksüz sezgisel |
| Tokenizer | `tokenizer.py` | Morfem-farkındalıklı BPE: birleştirme yalnızca tek morfem içinde; kelime-başı/büyük harf bayrakları; bayt geri dönüşü (`<0xNN>`) | Hedef sözlük 1000 | Morfoloji-farkındalıklı BPE fikri (MorphBPE, TurkishTokenizer araştırmaları) |
| Normalizasyon | `RMSNorm` | Ön-normalizasyon, LayerNorm yerine | eps=1e-6 | modded-nanogpt / nanochat |
| Konum | `rope_uygula` | RoPE döndürmeli konum kodlaması | taban 10000 | RoPE (Su ve ark.) |
| Dikkat | `Dikkat` | QK-norm (sorgu/anahtar RMSNorm) + nedensel SDPA | baş boyutu çift | modded-nanogpt |
| MLP | `Mlp` | ReLU² | 4× genişlik | modded-nanogpt |
| Çıkış | `TurkceDilModeli.forward` | Logit softcap: `15·tanh(logit/15)`; bağlı gömme/çıkış; artık çıkışlar sıfırdan | softcap=15 | modded-nanogpt |
| Optimizer | `optim.py` | **Muon** (Nesterov momentum + Newton-Schulz ortogonalleştirme) blok 2B ağırlıklarında; AdamW gömme/normlarda | NS (a,b,c)=(3.4445, −4.7750, 2.0315), 5 adım, momentum 0.95, lr_muon 0.02, lr_adam 3e-3, β=(0.9,0.95) | modded-nanogpt; Kimi "Muon is Scalable" (arXiv:2502.16982) |
| Öğrenme oranı | `ogrenme_carpani` | %2 ısınma, sabit, son %45'te doğrusal düşüş, taban 0.1 | cooldown 0.45, floor 0.1 | modded-nanogpt (cooldown 0.45, floor 0.1) |
| Kararlılık | `egit` | Gradyan kırpma | norm 1.0 | Standart |

## Araştırma özeti (Aralık 2026 itibarıyla kaynaklar)

**Yeni ve etkili yöntemler (GitHub'da yıldız alan açık projeler):**
- **nanochat** (karpathy/nanochat, ~61k yıldız): "100 dolarlık ChatGPT". Tokenizer → pretraining → SFT → RL hattı; tek `--depth` parametresi genişlik, baş sayısı, öğrenme oranı ve ağırlık azalmasını otomatik belirler; AdamW + Muon; bf16 otomatik. Toplu iş boyutu 1M token'a çıkarıldı (5 Şubat 2026). Kaynak: https://github.com/karpathy/nanochat
- **modded-nanogpt** (KellerJordan/modded-nanogpt, ~6.1k yıldız): GPT-2 hız rekoru deposu. Kullanılan teknikler: RoPE, QK-norm, ReLU², Muon (Polar Express/NorMuon varyantları), FP8 (LM head, MLP, QKV), logit softcap (30→15), sıfır başlatılmış projeksiyonlar, değer gömmeleri, sliding-window dikkat, çok-token tahmini, "cautious" ağırlık azalması, EMA ağırlık ortalaması, LR soğutma oranı 0.45, taban 0.1. Kaynak: https://github.com/KellerJordan/modded-nanogpt
- **LLMs-from-scratch** (rasbt, ~100k+ yıldız): PyTorch'ta adım adım GPT eğitimi; eğitim eğitimi için referans. Kaynak: https://sebastianraschka.com/blog/2026/llms-from-scratch-reaches-100000-github-stars.html
- **Muon ve Newton-Schulz**: Kimi ekibi (arXiv:2502.16982) Muon'un büyük ölçekte AdamW'nin yerini alabildiğini gösterdi. Newton-Schulz yaklaşık olduğundan küçük tekil değerleri tam ortogonalleştiremez (MIT, arXiv:2606.04058). Daha ucuz 5 adımlı kübik varyant (arXiv:2606.00371). Bu projede 5 adım, modded-nanogpt katsayıları kullanılır.
- **Küçük modellerde RL** (GRPO): "Reinforcement Learning for Reasoning in Small LLMs" (arXiv:2503.16219): 1.5B modelle GRPO; kararsızlık ve uzunluk sorunları raporlanıyor. Bu projede henüz RL aşaması yok.

**Türkiye'de geliştirilen modeller ve kaynaklar:**
- **EVREN** (Savunma Sanayii Başkanlığı, evren.ssyz.org.tr): e-Devlet girişli, OpenAI uyumlu API; haberlere göre 11 açık ağırlıklı model ve ~7.500 aktif kullanıcı. Haberlerde model listesi tutarsız; resmi katalog doğrulanmalı. Kaynaklar: [TRT World](https://www.trtworld.com/article/4f2fc73f6b10), [Daily Sabah](https://www.dailysabah.com/business/defense/turkiye-launches-defense-focused-ai-platform-evren/amp). EVREN'in iç mimarisi açıklanmamış; bu yüzden "nasıl geliştirmişler" sorusunda yalnızca kamuya açık bilgi var.
- **Kumru** (VNGRS): Kumru-2B açık kaynak (Apache 2.0), 7.4B sürümü kumru.ai üzerinden denenebiliyor (tek kaynak).
- **TURNA** (Boğaziçi, boun-tabi-LMG; ACL Findings 2024, arXiv:2401.14373): 1.1B encoder-decoder, UL2 çerçevesi, 43B token; yalnızca akademik kullanım lisansı.
- **Turkcell-LLM-7b-v1**: Mistral tabanlı, 5B token Türkçe veriyle genişletilmiş.
- **Turkish-LLM** (ogulcanaydogan/Turkish-LLM, Apache 2.0): Qwen2.5-14B-Instruct üzerinde SFT + DPO (LoRA rank 32, α 64, lr 2e-5, DPO β=0.1). MMLU_TR 59.47→59.77, XNLI_TR 41.53→43.33 (ölçüm kaynak sayfasında). Kaynak: https://github.com/ogulcanaydogan/Turkish-LLM
- **Türkçe tokenizer çalışmaları**: TurkishTokenizer (arXiv:2508.14292, TR-MMLU'da %90.29 Türkçe token oranı — arama özetinden, makale tam okunamadı), "Optimal Turkish Subword Strategies" (arXiv:2602.06942), Morpheus (arXiv:2606.18717). Bu çalışmalar, Türkçe için morfolojik sınır bilgisinin tokenizer'da önemli olduğunu gösteriyor; bu projedeki morfem-sınırlı BPE bu fikre dayanır.

> **Erişim notu:** Bu oturumda arxiv.org ve HuggingFace'e erişim yoktu; makale ayrıntıları arama özetlerinden alındı. Sayılar doğrulanmadan kullanılmamalı.

## Eğitim: bu küçük demodan gerçek modele

1. **Veri:** Bu oturumda yalnızca repodaki ~48 KB metin vardı. Ölçek için Türkçe Wikipedia, CulturaX-tr gibi açık korpuslar gerekir (HuggingFace'e erişim olan bir ortamda).
2. **Model boyutu:** Şu an 4 katman, 128 genişlik (~0.8M parametre). Chinchilla oranına göre (yaklaşık 20 token/parametre) bu boyut için yüz milyonlarca token gerekir.
3. **Doğrulama:** Mevcut eğitimde eğitim kaybı ~0.09, doğrulama kaybı ~5.3: küçük veride ezber. Üretilen metin akıcı görünse de içerik ezberdir.
4. **Sonraki adımlar:** Dropout/ağırlık azalması, daha büyük korpus, FP8/bf16 (GPU), RL aşaması (GRPO) ve Türkçe SFT talimat verisi (Turkish-LLM'deki 144K örnek gibi).

## Ölçümler

`degerlendir` komutu üç şey ölçer:
- **Perplexity / bit-per-karakter:** dil modelinin doğrulama kaybı.
- **Fertility (token/kelime):** tokenizer verimliliği.
- **Morfoloji skoru:** ünlü uyumuna aykırı kelime oranı; üretilen metin eğitim metniyle karşılaştırılır. Kural tabanlı bir yaklaşık ölçüttür.
