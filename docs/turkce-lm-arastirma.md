# Türkçe düşünen, morfolojiyi bilen dil modeli: araştırma notları ve tasarım

Bu belge üç şeyi kaydeder: (1) yapay zekâ geliştirmede yeni yöntemler, (2) GitHub'da öne çıkan
ilgili projeler ve Türkiye'deki Türkçe model çalışmaları, (3) bu araştırmadan çıkan ve
`api/app/turkce_lm/` altında yazılan ücretsiz, açık kaynak Türkçe model kodu.

> **Dürüstlük notu.** Yıldız sayıları ve bazı makale sonuçları arama özetlerinden alındı; GitHub'daki
> ve makalelerin tam metnindeki güncel değerler doğrulanmadı. "Tüm repoları" ifadesi kapsamlı bir
> sayım anlamına gelmez: aşağıdaki liste en çok atıf alan ve bu konuyla ilgili olanlardan oluşur.
> Eğitim derlemi yalnızca ~15 KB olduğu için model kalitesi hakkında bir iddiada bulunulmuyor;
> yalnızca mimari ve tokenizer ölçümleri raporlanıyor.

---

## 1. Yeni yöntemler (2025–2026)

| Yöntem | Ne yapar | Bu projede |
|---|---|---|
| **Muon** optimizer | 2B matris güncellemesini Newton–Schulz ile ortogonalize eder; AdamW'ye alternatif olarak büyük açık modellerde yaygınlaşıyor | ✅ `optim.py` (gizli matrisler), gömme/normalizasyon AdamW |
| **WSD** öğrenme oranı | Isınma → sabit → doğrusal düşüş; cosine'den farkı sürekli eğitime devam edebilmesi | ✅ `optim.wsd_carpani` |
| **RMSNorm + RoPE + SwiGLU + QK-norm** | Modern decoder standardı (LLaMA/Qwen ailesi) | ✅ `model.py` |
| **GQA** (gruplu sorgu dikkati) | Anahtar/değer başlık sayısını düşürüp KV önbelleğini küçültür | ✅ `model.Dikkat` |
| **GRPO** | Değer modeli olmadan, grup içi göreli avantajla pekiştirmeli öğrenme; doğrulanabilir ödül | ✅ `pekistirme.py` |
| **GSPO / CISPO / RiskPO** | GRPO'nun varyantları (dizi düzeyinde oran, kararlılık, risk duyarlılığı) | ❌ kaynak olarak not edildi; MoE/uzun ajan görevleri için |
| **MoE** (uzman karışımı) | Her tokeni az sayıda uzmana yönlendirir: parametre sayısı büyür, hesap sabit kalır | ❌ küçük ölçekte faydası düşük; `model.py` başlığında gerekçesi var |
| **MoE için spekülatif çözümleme** | Taslak modelle birkaç tokeni öner, ana modelle doğrula | ❌ çıkarım optimizasyonu; yayın takibi için not |
| **Morfem-duyarlı tokenizasyon** | Token sınırlarını morfem sınırlarıyla hizalar (Türkçe için kritik) | ✅ `tokenizer.py`, `morfoloji.py` |
| **MinHash/LSH yakın-kopya ayıklama**, Türkçe kalite filtresi | Veri temizliği; ezber ve değerlendirme sızıntısını azaltır | ✅ `veri.py` |
| **Kısıtlı çözümleme (constrained decoding)** | Üretim sırasında kurallara uymayan tokenların olasılığını düşürür | ✅ ünlü uyumu cezası (`uretim.py`), heuristik |
| **SFT + yükleme maskesi** | Kaybı yalnız yanıt tokenlarında hesaplar | ✅ `egitim.sohbet_ornegi` |
| **z-loss** | Softmax normalizasyon sabitini sınırlar, eğitim kararlılığı | ✅ `model.forward` (`ozel_z_kaybi`) |

Not: "Muon" ve "GRPO" değerleri (aşağıda §3) ilgili yayın ve açık kaynak uygulamalarda yaygın kullanılan
varsayılanlardır; repo kodlarından tek tek teyit edilmedi.

## 2. GitHub: öne çıkan ilgili projeler

Yıldız sayıları arama özetlerinden ve listeleme sitelerinden alındı; tarih farkları olabilir.

| Proje | Yaklaşık yıldız | Ne öğretir / kullanır | Bu projeye etkisi |
|---|---|---|---|
| `rasbt/LLMs-from-scratch` (Sebastian Raschka) | ~108 bin (Kasım 2026 görüntüsü) | Sıfırdan GPT: tokenizer, dikkat, eğitim döngüsü, ince ayar | Eğitim döngüsü ve değerlendirme mantığı için referans |
| `langchain-ai/langchain` | ~143 bin | Agent ve araç çağırma ekosistemi | Proje zaten agent katmanı için kullanıyor; model eğitimi değil |
| `browser-use/browser-use` | ~107 bin | Tarayıcı ajanı | Agent katmanı; eğitim değil |
| `crewAIInc/crewAI` | ~56 bin | Çoklu ajan | Agent katmanı |
| `langchain-ai/langgraph` | ~38 bin | Durumlu ajan grafları | Agent katmanı |
| `ggml-org/llama.cpp` | Çıkarım alanında en hızlı büyüyen | GGUF, nicemleme (quantization), CPU çıkarımı | Model dışa aktarma hedefi; eklenmedi |
| `ollama/ollama` | Yerel model sunumu | Yerel çalıştırma | Projede zaten var (gateway) |
| `FareedKhan-dev/train-llm-from-scratch`, `fangpin/llm-from-scratch` (~13,5 bin), `mechramc/Under-the-hood` (~10,6 bin) | değişken | Eğitim öğretici repoları | Pipeline doğrulaması için karşılaştırma |

Agent çerçeveleri (LangChain, LangGraph, CrewAI, browser-use) model eğitimi yapmaz; bu nedenle
bu çalışmanın yöntem kaynağı değildir. Bu projede ajan katmanı zaten mevcut.

## 3. Yöntemlerin katsayıları (uygulanan değerler)

| Bileşen | Değer | Kaynak / gerekçe |
|---|---|---|
| Muon Newton–Schulz katsayıları | (3,4445; −4,7750; 2,0315), 5 adım | Muon'un yayımlanmış yaklaşımı |
| Muon momentum / öğrenme oranı | 0,95 / 0,02 | Muon varsayılanları |
| AdamW (gömme, normalizasyon) | β = (0,9; 0,95), lr 3e-3, ağırlık azalması 0,1 | Küçük model için yaygın değerler |
| WSD | ısınma %5 (en az 100 adım), sabit, son %20 doğrusal düşüş, taban 0,05 | WSD'nin yaygın oranları |
| z-loss | 1e-4 | Küçük ölçekli yaygın değer |
| Gradyan kırpma | 1,0 | Yaygın varsayılan |
| GQA | 8 sorgu / 4 anahtar başlığı (küçük model) | 2:1 grup oranı |
| GRPO kırpma ε | 0,2 | PPO/GRPO yaygın değeri |
| GRPO KL ağırlığı β | 0,04 | DeepSeekMath'te kullanılan değer |
| GRPO grup boyutu G | 4 (varsayılan) | Küçük bütçe için |
| Top-p / sıcaklık | 0,9 / 0,8 | Yaygın varsayılanlar |

## 4. Morfoloji ve Türkçe tokenizasyon çalışmaları

- **TurkishTokenizer** (arXiv 2508.14292): morfem sınırı ve neredeyse kayıpsız yeniden oluşturma
  birlikte. Bildirilen Türkçe token oranı %90,29 (TR-MMLU).
- **Morpheus** (arXiv 2606.18717, Şakar): morfem sınırı öğrenen, geri döndürülebilir tokenizer.
  Tek yazarlı v1 ön baskı; bildirilen sonuçlar özetlerden alındı.
- **Optimal Turkish Subword Strategies at Scale** (arXiv 2602.06942, Altınok): WordPiece, morfoloji
  düzeyi ve karakter tokenizer'larını eşit parametre bütçesinde karşılaştırır. Özet bulgusu:
  morfolojiyle hizalı alt sözcükler en iyi; kelime düzeyi zayıf.
- **Toraman ve ark.** (arXiv 2306.03978): Türkçe verisetleriyle büyük dil modeli eğitimi ve ince ayarı.
- **Mecellem** (arXiv 2601.16018): hukuk alanında Türkçe modeller; morfolojik bütünlük vurgusu.

Bu çalışmaların ortak sonucu: Türkçede standart BPE, kelime köklerini ve eklerini sık sık böler;
morfem-duyarlı bölme bu sorunu azaltır. Burada bu fikir, BPE birleştirmelerini morfem sınırında
durduran bir yapıyla uygulandı.

## 5. Türkiye'deki çalışmalar: EVREN ve yerli modeller

- **EVREN (Savunma Sanayii Başkanlığı).** Kaynaklara göre platform bugün 11 açık ağırlıklı
  büyük dil modeline tek API üzerinden erişim sağlıyor; hesaplama altyapısında Nvidia H200 GPU'lar
  bulunuyor; giriş e-Devlet ile yapılıyor. Platform veri etiketleme, model eğitimi ve çıkarım
  hizmetlerini bir arada sunuyor. **Yerli bir Türkçe LLM'in yayımlandığını doğrulayan bir kaynak
  bulunamadı**; haberler yerli dil, görüntü ve ses modellerinin "planlandığını" söylüyor.
  Çıkarım: EVREN'in gösterdiği yol, önce **altyapı ve model kapısı (gateway)**, sonra yerli model.
  Bu proje de aynı sırayı izler: gateway zaten var, model katmanı şimdi eklendi.
- **Kumru-2B** (VNGRS / Turna AI, Ekim 2025): sıfırdan eğitilmiş, açık kaynak Türkçe model; kaynaklara
  göre ~500 GB temizlenmiş Türkçe web verisi, ~300 milyar token ön eğitim, ~1 milyon örnekle SFT.
- **Turkcell-LLM-7b-v1**: Mistral tabanlı, Türkçe veriyle genişletilmiş (~5 milyar token), Apache-2.0.
- **Trendyol-LLM**: 7B–70B iki dilli (TR/EN) modeller.
- **Turkish-LLM** (topluluk): 1,5B–32B arası ince ayarlı Türkçe modeller (Qwen2.5 ve Turkcell tabanlı).

Ders: Ölçekli Türkçe modeller ya büyük Türkçe derlemle sıfırdan eğitiliyor (Kumru) ya da güçlü bir
açık modelin üzerine sürekli ön eğitim/ince ayarla kuruluyor. Ücretsiz, tek makinede çalışan bu
proje ikisiyle de yarışmaz; amacı **Türkçe morfolojiyi model mimarisine ve kayıp/ödül fonksiyonuna
yerleştiren, ölçülebilir bir referans uygulama** sunmaktır.

## 6. Bu projede yazılan kod

```
api/app/turkce_lm/
  morfoloji.py    ünlü uyumu, ünsüz benzeşmesi/yumuşaması, sözlük destekli ek ayrıştırma, uyum ihlali
  tokenizer.py    morfem sınırına saygılı byte-BPE (kayıpsız), kaydet/yükle, özel tokenlar
  veri.py         Unicode temizliği, Türkçe kalite filtresi, MinHash/LSH yakın-kopya ayıklama
  model.py        RMSNorm, RoPE, SwiGLU, QK-norm, GQA, bağlı gömme, z-loss, KV önbelleği
  optim.py        Muon (Newton–Schulz) + AdamW karışımı, WSD programı
  egitim.py       ön eğitim, SFT (yükleme maskeli), checkpoint kaydet/yükle
  uretim.py       sıcaklık, top-p, tekrar cezası, ünlü uyumu kısıtı, KV önbelleği ile üretim
  pekistirme.py   GRPO (grup avantajı, kırpma, referans KL), morfoloji ödülü
  degerlendirme.py bit/bayt, morfem sınırı geri çağırma/kesinlik, token verimliliği, uyum ihlali
  __main__.py     komut satırı: tokenizer, egit, sft, grpo, uret, olc
```

Komutlar (tümü ücretsiz, CPU'da çalışır):

```bash
cd api
python -m app.turkce_lm tokenizer --veri data/belgeler --cikti runs/tok --boyut 4000
python -m app.turkce_lm egit --veri data/belgeler --tokenizer runs/tok --cikti runs/m1 --adim 2000
python -m app.turkce_lm sft  --model runs/m1 --veri sft.jsonl --cikti runs/m1-sft
python -m app.turkce_lm grpo --model runs/m1-sft --istemler istemler.txt --cikti runs/m1-grpo
python -m app.turkce_lm uret --model runs/m1-grpo --istem "Kargom ne zaman gelir?"
python -m app.turkce_lm olc  --model runs/m1 --veri data/belgeler
```

Gereksinim: `torch` (ücretsiz). `morfoloji` ve `tokenizer` yalnızca standart kütüphane kullanır.

### Sohbet biçimi

```
<|bos|><|kullanici|>{soru}<|asistan|>[<|dusunce|>{Türkçe akıl yürütme}]{yanıt}<|son|>
```

Kayıp yalnızca `<|asistan|>`'dan sonraki tokenlarda hesaplanır. Türkçe düşünme bölümü isteğe bağlıdır.

## 7. Morfoloji tokenizer'ının ölçümü (kısa derlem: 9 belge, 15 KB)

Aynı veri üzerinde iki tokenizer karşılaştırıldı (`degerlendirme.sinir_hizasi`):

| Tokenizer | Birleştirme | Morfem sınırı geri çağırma | Sınır kesinliği | Sözcük başına token | Token başına bayt |
|---|---|---|---|---|---|
| Düz BPE | 1132 | 0,394 | 0,302 | 3,28 | 2,62 |
| Morfem-duyarlı BPE | 844 | **1,000** | **0,532** | 4,28 | 2,01 |

Okuma:
- Geri çağırma 1,0 bu tasarımın doğal sonucudur (sınırlar hiçbir zaman birleştirilmez); asıl bilgi
  kesinlik ve token verimliliğindedir.
- Bedel: sözcük başına token sayısı artar (~%30: 3,28 → 4,28). Büyük derlemde bu fark, morfemlerin tam token
  olduğu yaygın kökler ve eklerle azalması beklenir; bu iddia henüz ölçülmedi.
- **Derlem küçük**: 836 birleştirmede sayım tükeniyor, boyut 1500 ile 4000 aynı sonucu veriyor.
  Anlamlı bir karşılaştırma için en az birkaç yüz MB Türkçe metin gerekir (ör. Türkçe Vikipedi veya
  açık web derlemleri). Bu makinede ağ erişimi kısıtlı olduğu için indirilmedi.

Ünlü uyumu ihlali tespiti, temiz derlemde 2.167 ek adayı sözcükten 3 ihlal işaretledi (%0,14).
Yanlış pozitif örneği: **"saatleri"** — "saat" ile "ler" arasındaki çoğul, Arapça kökenli sözcüklerde
uyumu bozan bilinen bir istisnadır. Yabancı kökler ve istisnalar bu yüzden hata üretebilir.

Duman testi (ön eğitim 30 adım, SFT 20 adım, GRPO 3 adım, üretim): tüm komutlar hatasız
çalıştı ve kayıt/yükleme yapıldı. 30 adımlık modelin çıktısı anlamlı değildir; amaç yalnızca
akışın çalıştığını doğrulamaktı.

## 8. Sınırlar ve sonraki adımlar

1. **Veri**: büyük Türkçe derlem (ücretsiz açık kaynak) ile morfoloji ve düz BPE'yi yeniden
   karşılaştırmak; bit/bayt ölçümü ile birlikte raporlamak.
2. **Morfoloji**: sözlük kapsamı (kökler, istisnalar, yabancı kökler), fiil çekimi (olumsuz
   "-mı/-mi" biçimleri, aorist ünlüsü) ve ses olaylarının genişletilmesi. Altın etiketli küçük bir
   test kümesiyle ayrıştırıcının kesinliği ölçülmeli.
3. **Eğitim**: GRPO için ödül yalnızca ünlü uyumu ve uzunluğa bakıyor; anlam ödülü (ör. yanıtın
   bağlamla tutarlılığı) eklenmeli. Ödül hilelenebilir: model uyum için kısa yanıt üretebilir.
4. **Mimari**: MoE ve GSPO bu ölçekte denenmedi; daha büyük bütçede değerlendirilebilir.
5. **Testler**: birim testleri (kayıpsız tokenizasyon, uyum kuralları, GRPO maskesi) sonraki adımda
   yazılacak.
