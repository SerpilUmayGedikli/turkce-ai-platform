# Türkçe AI Platformu

> **English summary** — this repository contains two things:
> 1. **CV Uyarlayıcı** (CV Tailoring App): a desktop app that tailors a CV to a job post with an LLM and checks
>    the result for invented claims. Details below.
> 2. **Turkish AI Platform**: experiments for Turkish enterprise use cases: personal-data (KVKK) masking,
>    Turkish Text-to-SQL, hybrid RAG and an LLM gateway. The rest of this README (in Turkish) covers it.
> 3. **Forward Deployed Engineer case study** ([`fde-vakasi/`](fde-vakasi/README.md)): the platform deployed for a
>    fictional logistics company: messy documents in four formats, version and role-based access rules applied
>    before indexing, reranking, cited answers with a local faithfulness check, a held-out validation set, a
>    FastAPI service, Docker, and the customer-facing documents (discovery brief, design, go-live report).
>
> ### CV Uyarlayıcı — LLM-based CV tailoring with a fabrication check
>
> You give it a CV (PDF, DOCX or TXT) and a job post. It measures the match locally, rewrites the CV for that
> post with an LLM, and then checks the new CV against the original, because LLMs like to "improve" a CV by
> adding skills the candidate does not have.
>
> ```
> CV + job post
>   1. Local analysis (no LLM): split the post into requirement sentences, match each one to the closest
>      CV sentence (multilingual embeddings + keyword overlap), extract matched / implied / missing skills
>      from a ~100-skill TR/EN dictionary  ->  match score
>   2. Privacy: name, e-mail, phone and links are masked before anything is sent to a model
>   3. LLM rewrite: reorder, emphasize, use the post's terms; no new facts
>   4. Local check: skills, numbers and companies that are not in the original CV are flagged "check this"
>   5. Re-score (before -> after) and export ATS-friendly DOCX and PDF (PDF auto-fits to one page)
> ```
>
> **Model connections** (all through OpenAI-compatible APIs): Gemini, a local Ollama model, or an LLM gateway
> (LiteLLM / OmniRoute) with a fallback chain. Without any model, an **offline engine** (rules + local ML)
> still tailors the CV, so the app works without an API key or internet.
>
> **Desktop app:** FastAPI backend + plain HTML/CSS/JS interface, shown in its own window with pywebview and
> packaged as a Windows `.exe` with PyInstaller. A "job sites" screen opens job boards in separate windows;
> the user logs in herself, and a button saves the current job post into the app (no scraping, no automated
> applications). Settings and API keys stay on the user's computer.
>
> **Honest limits:** the score thresholds and weights were chosen by hand, not fitted on labeled data, so the
> score is a direction, not a decision. The fabrication check is not complete: in my own tests it missed an
> invented project, so I still compare the output with the original CV line by line.
>
> **Tests:** 36 pytest tests for the CV app (167 in the whole repository).
>
> **How it was built:** I built it with AI coding assistants (mainly Claude Code). I defined the features,
> reviewed and tested the generated code, and used the app for my own job applications.
>
> ```bash
> python -m venv .venv && .venv/Scripts/pip install -r api/requirements.txt pywebview
> python uygulama/masaustu.py            # desktop window   (or: python uygulama/sunucu.py -> http://localhost:8100)
> cd api && python -m app.cv app/cv/ornekler/ornek_cv.txt app/cv/ornekler/ornek_ilan.txt --cikti out   # CLI
> cd api && python -m pytest -q          # tests
> ```
> Code: `api/app/cv/` (matching: `eslestirme.py`, LLM + checks: `yazici.py`, offline engine: `cevrimdisi.py`,
> DOCX/PDF: `cikti.py`, API: `web_api.py`), interface: `uygulama/`.

Açık kaynak bileşenleri birleştiren, çok modelli ve araç kullanan bir **Türkçe agent ekosistemi**.
Hedef sohbet botu değil: kurumsal Türkçe kullanım senaryoları için ölçülebilir bir altyapı
(KVKK uyumlu veri maskeleme, Türkçe Text-to-SQL, Türkçe RAG, model karşılaştırma).

## Mimari

```
            ┌──────────── api (FastAPI) / demo (Gradio) ─────────────┐
 kullanıcı ─▶  KVKK maskeleme → agent döngüsü → araçlar               │
            │    sql_calistir ─▶ SQLite (salt okunur, mağaza verisi)  │
            │    belge_ara    ─▶ hibrit arama (BM25 + embedding,      │
            │                    bellekte, 9 politika belgesi)        │
            └───────────────┬────────────────────────────────────────┘
                            │ OpenAI uyumlu istek (maskeli)
                  ┌─────────▼─────────┐
                  │ LiteLLM Gateway    │  takma adlar + yedekleme (fallback)
                  └──┬──────┬──────┬──┘
               Gemini  Alibaba (Qwen, Kimi)  OpenRouter   Ollama (yerel)
```

| Bileşen | Açık kaynak proje | Görevi |
|---|---|---|
| Gateway | [LiteLLM](https://github.com/BerriAI/litellm) | Birçok sağlayıcıya tek API, fallback |
| Yerel model | [Ollama](https://github.com/ollama/ollama) | Veriyi dışarı çıkarmadan model çalıştırma |
| Embedding | [fastembed](https://github.com/qdrant/fastembed) | CPU'da, PyTorch'suz çok dilli embedding |
| Arayüz | [Gradio](https://github.com/gradio-app/gradio) | Canlı demo |
| API | FastAPI | Agent servisi |

> Veri katmanı bilerek basit tutuldu: mağaza verisi SQLite'ta, 47 belge parçasının vektörleri
> bellekte (numpy). `docker-compose.yml` içindeki Postgres + pgvector henüz kullanılmıyor;
> belge sayısı büyüyüp kalıcı vektör deposu gerektiğinde devreye girecek.

## Ücretsiz API anahtarları

| Sağlayıcı | Nereden | Neden |
|---|---|---|
| Google Gemini | https://aistudio.google.com/apikey | Cömert ücretsiz kota, araç çağırmada iyi → varsayılan |
| Groq | https://console.groq.com/keys | Çok hızlı açık modeller. Gateway'de şu an kapalı: ücretsiz katmandaki modeller değişti, `hizli` takma adı yorum satırında |
| OpenRouter | https://openrouter.ai/keys | Ücretsiz Nemotron/Gemma; kredi ile Qwen, Kimi (Kasım 2026'da ücretsiz Qwen/Kimi yok) |
| Alibaba Model Studio | https://modelstudio.console.alibabacloud.com | Qwen + Kimi tek anahtarla, yeni kullanıcıya model başına ~1M token (Singapur) |

> **İpucu:** Gemini'nin ücretsiz kotası **model başına** ayrı işler. Ana model dolunca
> `gemini-3` / `gemini-lite` takma adları aynı anahtarla çalışmaya devam eder.
>
> Ücretsiz kotalar ve model adları sık değişir. Çalışmazsa `gateway/config.yaml` içindeki model adını
> sağlayıcının güncel listesiyle karşılaştır. Ücretsiz katmanlarda gönderdiğin veriler eğitim için
> kullanılabilir: gerçek kişisel veri gönderme (bu yüzden KVKK Kalkanı projesi var).

## Çalıştırma

**Docker olmadan (Windows):** Sanal ortamı kurar, `.env` dosyasını yükler, gateway'i (4000) ve
API'yi (8000) iki ayrı pencerede açar. Anahtarları `.env` dosyasına `anahtar-ekle.ps1` ile ekle.

```bash
powershell -ExecutionPolicy Bypass -File .\baslat-yerel.ps1
```

**Docker ile:**

```bash
cp .env.example .env          # anahtarlarını .env içine yaz
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:7b   # isteğe bağlı, ~4.7 GB
```

- API dokümantasyonu: http://localhost:8000/docs
- Hızlı deneme:

```bash
curl -X POST localhost:8000/sohbet -H "Content-Type: application/json" -d '{"mesaj": "1250 TL nin %20 KDV si ne kadar, bugün hangi gün?"}'
```

Docker olmadan agent'ı komut satırından denemek (gateway çalışıyor olmalı):

```bash
cd api && pip install -r requirements.txt && python -m app.agent "250 * 1.2 kaç eder?"
```

Testler (API anahtarı gerekmez):

```bash
cd api && python -m pytest -q
```

## KVKK Kalkanı

Kişisel veriler modele **gitmeden önce** maskelenir, cevapta geri yüklenir:

```
Kullanıcı : "TC'm 12345678950, IBAN TR33 0006 1005 1978 6457 8413 26"
Modele    : "TC'm [TCKN_1], IBAN [IBAN_1]"
Araç      : tckn_dogrula("[TCKN_1]")  →  yerelde gerçek değerle çalışır  →  "geçerli"
Kullanıcıya: "12345678950 numarası geçerli."
```

- **Doğrulamalı tespit:** TCKN algoritması, IBAN mod-97, kart Luhn kontrolü. Sipariş/fatura
  numaraları gibi benzer sayılar maskelenmez.
- **Tutarlı etiketler:** Aynı değer, farklı biçimde yazılsa bile (`TR33 0006…` / `TR330006…`) aynı etiketi alır.
- **Uçtan uca koruma:** Soru, konuşma geçmişi ve araç sonuçları maskelenir. Test, gerçek değerin
  modele giden hiçbir mesajda bulunmadığını doğrular (`tests/test_kvkk.py`).

### Sonuçlar ([tam rapor](api/eval/sonuclar/kvkk_rapor.md))

| Veri seti | Saf regex F1 | KVKK Kalkanı F1 |
|---|---|---|
| Elle yazılmış zor örnekler (22) | 0.45 | **0.80** |
| Sentetik, tuzak sayılı (500) | 0.77 | 1.00\* |

\* Sentetik set bizim kurallarımıza yakın üretildiği için iyimserdir; asıl gösterge zor settir.
En büyük kazanç precision'da: saf regex, tuzak sayıların yarısını TCKN/kart sanıyor (TCKN P=0.49),
kalkan hiçbirini (P=1.00).

**Bilinen sınırlar:** Boşluklu TCKN, ön eksiz sabit hat, tireli IBAN, `[at]` ile gizlenmiş e-posta
kaçıyor; algoritmayı tesadüfen geçen takip numaraları maskeleniyor. Ad-soyad ve adres henüz
desteklenmiyor (sonraki adım: Türkçe NER modeli ile karşılaştırma).

```bash
cd api && python -m eval.kvkk_veri_uret && python -m eval.kvkk_degerlendir
```

## Türkçe Text-to-SQL

Agent, Türkçe soruları bir e-ticaret veritabanında SQL'e çevirip çalıştırır:

```
"Geçen ay en çok ciro yapan kategori hangisi?"
  → sql_calistir("SELECT c.ad FROM ... WHERE s.tarih BETWEEN '2026-10-01' AND '2026-10-31' ...")
  → "Spor"
```

- **Güvenlik (modelin yazdığı SQL'e güvenilmez):** salt okunur bağlantı, yalnızca SELECT'e izin veren
  SQLite yetkilendiricisi (DELETE/DROP/ATTACH/PRAGMA reddedilir), tek sorgu, 50 satır ve
  süre sınırı. Hata mesajı modele döner, model sorguyu kendisi düzeltir.
- **Türkçe sorun:** SQLite'ın `LOWER`/`LIKE` fonksiyonları Türkçe harfleri tanımaz:
  `ad LIKE 'ş%'` sorgusu **0** müşteri, Türkçe kurallı `tr_lower(ad) LIKE 'ş%'` sorgusu **26** müşteri bulur.
  Veritabanına Türkçe kurallı `tr_lower()` eklendi. İlk ölçümde Gemini'nin `tr_lower(sehir) = 'isparta'`
  yazdığı görüldü: model "ISPARTA"yı **kafasında İngilizce kuralla** küçültmüştü (doğrusu `ısparta`).
  Çözüm, dönüşümü modele bırakmamak oldu: `tr_katla()` iki tarafı da aynı şekilde normalleştirir
  (I/İ/ı/i farkını yok sayar), model sadece `tr_katla(sehir) = tr_katla('ISPARTA')` yazar.
- **KVKK ile birlikte:** "TC'si 40666836414 olan müşteri nerede?" sorusunda model yalnızca
  `[TCKN_1]` etiketini görür ve SQL'e etiketi yazar; sorgu yerelde gerçek değerle çalışır.
  Sorgu sonucundaki TCKN ve telefon da modele dönmeden önce maskelenir.
- **Ölçüm:** 36 Türkçe soru (kolay/orta/zor, Türkçe karakter, KVKK), altın SQL'ler.
  Execution accuracy: SQL metni değil, sorgunun **sonucu** karşılaştırılır.

### Sonuçlar: Türkçe karakter alt seti (8 soru)

| Ölçüm | Model | Doğruluk | Süre/soru | ISPARTA sorusu |
|---|---|---|---|---|
| v1 (`tr_lower`) | Gemini 3.8 Flash\* | %75 | 121 sn | ✗ `tr_lower(sehir) = 'isparta'` |
| v1.1 (`tr_katla`) | Gemini 3 Flash | **%88** | 4.9 sn | ✓ `tr_katla(sehir) = tr_katla('ISPARTA')` |

\* Cevabı gerçekte `gemini-3.6-flash` verdi: sağlayıcı istenen modeli arka planda değiştirebiliyor,
bu yüzden rapor cevabı **gerçekte veren modeli** de yazar. İki satırdaki modeller farklı olduğu için
artışın tamamı `tr_katla`'ya ait sayılmamalı. Isparta sorusu ise doğrudan bu düzeltmenin etkisini gösterir.
Kalan hata ("Soyadı ışık olan müşterilerin adları") bir Türkçe hatası değil: model aynı adı iki kez
listeledi, altın SQL `DISTINCT` kullanıyor. Altın cevap, sonuçlara bakılarak değiştirilmedi.
36 soruluk tam ölçüm ve model karşılaştırması ücretsiz kotalar nedeniyle parça parça (`--devam`) sürüyor.

```bash
cd api && python -m eval.text2sql_degerlendir --model gemini-3 --bekle 4
cd api && python -m eval.text2sql_degerlendir --model gemini-3 --bekle 4 --devam   # kota yarıda kestiyse
```

Demo veritabanı (`api/data/magaza.db`) ilk kullanımda otomatik üretilir: 320 müşteri, 3200 sipariş,
rastgele ve sahte kişisel verilerle.

## Türkçe Hibrit Belge Arama (RAG)

Agent, mağazanın politika belgelerinde (iade, kargo, iptal, ödeme, garanti, KVKK...) arama yapıp
cevabı kaynağıyla verir (`belge_ara` aracı). Aynı mağazanın veritabanı da bağlı olduğu için agent
"siparişim kargoda mı?" sorusuna SQL ile, "kargodaki siparişi iptal edebilir miyim?" sorusuna
belgeyle cevap verir.

**Türkçe sorun:** Türkçe eklemeli bir dil. "iade", "iadesi", "iadelerde", "iadenizin" aynı kelime ama
kelime eşleşmesine dayalı arama (BM25) bunları farklı sayar. Embedding anlamı yakalar ama
"taksit", "48 saat" gibi kesin terimlerde zayıf kalır.

**Çözüm:** BM25 (kütüphanesiz, `app/rag/bm25.py`) + Türkçe ön işleme (Türkçe kurallı küçük harf,
kesme işaretli ekler, kök/önek) + çok dilli embedding (fastembed, CPU, PyTorch'suz), RRF ile birleştirme.

### Sonuçlar ([tam rapor](api/eval/sonuclar/rag_rapor.md)): 50 soru, 47 parça

| Yöntem | Recall@1 | Recall@5 | MRR | cekim (16) | esanlam (18) |
|---|---|---|---|---|---|
| BM25, düz kelime | 50% | 74% | 0.59 | 69% | 56% |
| BM25 + Snowball kök | 64% | 80% | 0.70 | 94% | 50% |
| BM25 + ilk 5 harf | 74% | 86% | 0.80 | 94% | 67% |
| Embedding (MiniLM çok dilli) | 66% | 86% | 0.75 | 81% | 78% |
| **Hibrit (ilk 5 harf + embedding)** | 72% | **94%** | **0.80** | **100%** | **83%** |

*cekim: aynı kelime farklı ekle ("İadelerde kargo ücretini kim ödüyor?"); esanlam: farklı kelimeyle
("Paramı ne zaman geri alırım?"). İki sütun Recall@5. Belgedeki kelimelerle sorulan 16 soruyu tüm yöntemler buldu.*

**Bulgular:**
- Ek sorunu gerçek: düz BM25, ekli sorularda %69'da kalıyor; kök/önek ile **%94**.
- **Basit olan kazandı:** "ilk 5 harf" kesmesi, Snowball kök bulucusundan daha iyi (%86 / %80).
  Sebebi test olarak kayıtlı: Snowball `iadelerde`→`iade` yapıyor ama `iade`→`ia` yaparak kendi
  kökünü bozuyor.
- Kelime araması eş anlamlılarda çaresiz ("kurye" ≠ "kargo görevlisi"), embedding ise ekli kelimelerde
  ve nadir terimlerde kaçırıyor. İkisi birbirinin açığını kapatıyor: hibrit, iki türde de en iyisi.
- Hâlâ kaçanlar, kelime örtüşmesi hiç olmayan sorular: "Telefonum suya düştü" (belgede: "sıvı teması").

**Dürüstlük notları:** Sorular ve belgeler aynı kişi tarafından yazıldı (gerçek kullanıcı soruları daha
dağınık olur). Sorular sonuçlardan önce yazıldı ve değiştirilmedi. Varsayılan yöntem (`hibrit-on5`) bu
setteki sonuca bakılarak seçildi; bu yüzden %94 iyimser bir tahmin. Ayrı bir doğrulama seti gerekli.

```bash
cd api && python -m eval.rag_degerlendir     # API anahtarı gerekmez, model ilk seferde ~220 MB iner
```

## FDE Vakası: Kurumsal Bilgi Asistanı

Platformun parçalarını (hibrit RAG, KVKK Kalkanı, değiştirilebilir model) hayali bir müşteriye, Pusula
Lojistik'e yerleştiren uçtan uca bir **Forward Deployed Engineer** vakası ([ayrıntılar](fde-vakasi/README.md)).
Kod kadar müşteri belgesi de var: keşif brifi, çözüm tasarımı, canlıya geçiş raporu, ürün ekibine geri bildirim.

```
soru + rol (SSO başlığı)
  1. KVKK     : soru ve kaynaklar modele gitmeden maskelenir
  2. yetki    : her rol yalnızca görebildiği parçalarla kurulmuş dizinde arar (kısıtlı metin modele hiç gitmez)
  3. sürüm    : katalogda arşiv olan ya da hiç olmayan belge dizine girmez (eski izin politikası, taslak not)
  4. arama    : BM25 ilk 5 harf + embedding (RRF) -> ilk 10 aday
  5. sıralama : yeniden sıralama + güven; güven eşiğin altındaysa model çağrılmaz, kullanıcı yönlendirilir
  6. cevap    : OpenAI / Anthropic / Ollama / gateway ya da modelsiz alıntı modu, [n] kaynaklarıyla
  7. denetim  : her cümle kaynağına dayanıyor mu, cevaptaki sayılar kaynakta var mı
```

Belgeler dört biçimde geliyor (wiki Markdown, Word'den kopyalanmış düz metin, gürültülü HTML, destek
sistemi CSV'si) ve aynı konunun eski sürümü yeni sürümle yan yana duruyor.

### Sonuçlar ([tam rapor](api/eval/sonuclar/fde_rapor.md)): doğrulama v3, 39 soru, hiçbir ayara girmedi

| Ölçü | Naif kurulum | İlk sürüm | İkinci sürüm | Üçüncü sürüm |
|---|---|---|---|---|
| Doğru cevap | 67% | 67% | 70% | **77%** |
| Yanlış red | 30% | 30% | 27% | **20%** |
| Yetkisiz / kapsam dışı soruyu yönlendirme | 33% | 67% | 78% | 78% |
| Yetki sızıntısı | 3 | **0** | **0** | **0** |

*Naif kurulum: klasördeki her dosya, herkese açık tek dizin. İlk sürüm: katalog, sürüm ve yetki kuralları.
İkinci: + terim sözlüğü. Üçüncü: + "cevap var mı?" kararında anlam benzerliği. Hibrit arama (BM25 + çok dilli
MiniLM), alıntı modu. Sorular günlük dille, belgeden farklı kelimelerle sorulur.*

**Bulgular:**
- Sızıntıyı ve eski belge sorununu sıfırlayan şey **veri yönetişimi** oldu (katalog, sürüm, yetki), model
  tarafındaki numaralar değil.
- **Elle yazılan terim sözlüğü aşırı uyum yaptı:** hataları görülen v2'de doğru cevabı +14 puan artırdı,
  temiz v3'te yalnızca +3. Bu yüzden her sürüm, kodundan önce yazılıp ayrı commit'lenen yeni bir doğrulama
  setiyle ölçüldü.
- **Anlam benzerliği temiz sette işe yaradı** (+7 puan doğru cevap, −7 puan yanlış red). Ayarlarını betik ayar
  setinde önceden yazılmış kuralla seçti; ölçüm ayrı bir bilgisayarda yapıldı. Kazanç "cevap var mı?"
  kararından geliyor, sıralamadan değil.
- Kalan en tehlikeli hata: "Doğum izni kaç hafta?" sorusu doğum günü izniyle cevaplanıyor. Küçük embedding
  modeli bu zor negatifi ayıramıyor.
- Karar: pilot için hazır, şirket geneli için değil. Pilotun çıktısı, kayda düşen (maskeli) çalışan
  sorularından etiketlenen yeni bir doğrulama seti.

**Dürüstlük notları:** v1 ve v2, sonraki sürümlerde ayar setine dönüştü; sonuçları iyimserdir. Setlerde bir
soru ~3 puan; üçüncü sürümün v3'teki farkı 2 soru. Sorular ve belgeler aynı kişi tarafından yazıldı. Model modu
ve çapraz kodlayıcı ölçülmedi.

```bash
cd api && python -m app.fde "Yarım gün izin kullanabiliyor muyuz?"     # komut satırı
cd api && uvicorn app.fde.servis:app --port 8200                        # ya da: docker compose up -d --build fde
cd api && python -m eval.fde_degerlendir                                # API anahtarı gerekmez
```

## Canlı demo

Üç projeyi tek sayfada gösteren Gradio arayüzü ([ayrıntılar](demo/README.md)): agent sohbeti (modele
giden maskeli metin, araç çağrıları ve SQL yan panelde görünür), KVKK maskeleme, 6 arama yönteminin
karşılaştırması ve güvenli SQL denemesi. Asistan dışındaki sekmeler model anahtarı olmadan çalışır.

```bash
python demo/demo.py        # http://localhost:7860
python demo/hazirla.py     # Hugging Face Spaces paketi → demo/space/
```

## İlana Göre CV Uyarlayıcı

Her iş ilanı için CV'yi yeniden düzenler. Hibrit bir yapısı var: ölçüm kısmı yerel modelle, yazım kısmı LLM ile yapılır.

```
CV (PDF/DOCX/TXT) + ilan
  → 1. Yerel analiz (modelsiz): ilan gereksinim cümlelerine bölünür; her biri CV'deki en yakın
       cümleyle eşleştirilir (çok dilli embedding + Türkçe "ilk 5 harf" kelime örtüşmesi).
       ~100 becerilik TR/EN sözlük ATS bakışıyla eşleşen / dolaylı / eksik becerileri çıkarır → uyum skoru
  → 2. KVKK: ad, e-posta, telefon, bağlantılar modele gitmeden etiketlenir
  → 3. LLM yeniden yazım (gateway): sırala, vurgula, ilanın terimiyle ifade et; UYDURMA YOK
  → 4. Yerel denetim: CV'de olmayan beceri/sayı/şirket "kontrol et" uyarısı olur
  → 5. Yeniden skorlama (önce → sonra) + ATS dostu DOCX ve PDF
```

- **Dolaylı beceri:** CV'de "makine öğrenmesi" yazmıyor ama scikit-learn ile model geliştirilmişse,
  model ilanın terimini açıkça yazabilir. Bu uydurma sayılmaz. PyTorch gibi gerçekten olmayan bir beceri
  ise CV'ye girmez, yalnızca öneri olarak sunulur.
- **Bilinen sınırlar:** Eşikler (0.55 / 0.35) ve skor ağırlıkları elle seçildi, etiketli veriyle
  ayarlanmadı. Skor bir karar değil, yön göstergesidir. Ad tespiti CV'nin ilk satırına dayanır
  (gerekirse arayüzden girilir). Sözlükte olmayan beceriler yalnızca embedding ile yakalanır.

### Masaüstü uygulaması ve site

Aynı arayüz (`uygulama/web/`, HTML/CSS/JS, derleme adımı yok) iki şekilde çalışır. Arka uç her iki
durumda da aynı FastAPI uç noktalarıdır (`app/cv/web_api.py`, `/api/docs`).

| | Nasıl | Ne olur |
|---|---|---|
| **Site** | `python uygulama/sunucu.py` | http://localhost:8100 adresini tarayıcıda açar |
| **Masaüstü** | `python uygulama/masaustu.py` | Sunucu arka planda başlar, arayüz kendi penceresinde (WebView2) açılır |
| **.exe** | `powershell -ExecutionPolicy Bypass -File .\uygulama\paketle.ps1` | `dist\CV Uyarlayici\CV Uyarlayici.exe` (Python gerekmez) |
| **Kurulum** | `powershell -ExecutionPolicy Bypass -File .\uygulama\kur.ps1` | `%LOCALAPPDATA%\Programs\CV Uyarlayici` altına kurar, Masaüstü'ne ve Başlat menüsüne simgeli kısayol koyar (`-Kaldir` ile kaldırır) |

Ekranlar: **CV ve ilan** (dosya bırak / yapıştır) → **Eşleşme** (her gereksinim fosforlu kalemle:
karşılanıyor / kısmen / eksik, CV'deki en yakın cümle, beceri grupları; uyarlamadan sonra önce/sonra
karşılaştırması) → **Uyarlanmış CV** (kâğıt önizleme, şüpheli ifadeler pembe, Word/PDF indirme).
**Ayarlar**'da Gemini anahtarı ya da gateway adresi girilir; `%APPDATA%\CVUyarlayici\ayarlar.json`
dosyasında yalnızca bu bilgisayarda saklanır, API anahtarı geri döndürmez. `.env`'de gateway adresi olup
gateway kapalıysa sistem doğrudan Gemini'ye geçer.

**İş ilanları** ekranı: Kariyer.net, LinkedIn, Indeed, Yenibiris, Secretcv, Eleman.net, Glassdoor,
Techcareer, Coderspace, Youthall, Toptalent, Anbean, Kariyer Kapısı, İŞKUR, Jooble, Wellfound, Remote OK
ve We Work Remotely listelenir; liste dışı site eklenebilir. Tek aramayla seçili siteler açılır.
Masaüstünde her site kendi penceresinde, kalıcı oturumla açılır: kullanıcı bir kez kendisi giriş yapar,
uygulama şifre görmez, siteye kendisi giriş yapmaz ve ilan taramaz (bu siteler bunu kullanım koşullarıyla
yasaklar). Site penceresinin sağ altındaki **＋ CV Uyarlayıcı'ya ekle** düğmesi o anki ilanın metnini
kaydeder (`%APPDATA%\CVUyarlayici\ilanlar.json`); kaydedilen ilanlar CV'ye uyuma göre yerelde sıralanır,
eksik anahtar kelimeler gösterilir ve tek tıkla uyarlanır. Site pencerelerinin uygulamadaki tek yetkisi
`ilan_gonder`'dir (dosya kaydetme, pencere açma yok).

Eski Gradio arayüzü ve komut satırı da çalışmaya devam eder:

```bash
python demo/cv_demo.py                                   # http://localhost:7861
cd api && python -m app.cv app/cv/ornekler/ornek_cv.txt app/cv/ornekler/ornek_ilan.txt --cikti ciktilar
```

## Yol haritası

- [x] **Hafta 1–2:** Gateway, sıfırdan agent döngüsü, araç sistemi, testler
- [ ] **Deney:** "Türkçe vergisi": aynı metnin Türkçede kaç kat fazla token tuttuğu (blog yazısı)
- [x] **Hafta 3–4:** KVKK Kalkanı v1: TCKN, IBAN, telefon, e-posta, kart; precision/recall ölçümü
- [ ] **KVKK v2:** Ad-soyad/adres için Türkçe NER, Presidio ile karşılaştırma, ayrı bir doğrulama seti
- [x] **Hafta 5–6:** Türkçe Text-to-SQL aracı + 36 soruluk test seti v1 (execution accuracy)
- [ ] **Text-to-SQL v2:** 150 soruya genişletme, modelleri (Gemini/Qwen/Kimi/yerel) karşılaştırma
- [x] **Hafta 7–8:** Türkçe hibrit arama (kök/önek + BM25 + embedding, RRF), 50 soruda Recall@5
- [ ] **RAG v2:** Ayrı doğrulama seti, gerçek kullanıcı soruları, reranker, cevap doğruluğu (faithfulness)
- [x] **FDE vakası:** Pusula Lojistik bilgi asistanı: 4 biçimde belge, sürüm ve yetki kuralları, reranker, cevap denetimi, ayrı doğrulama seti, servis + Docker, müşteri belgeleri
- [x] **FDE v2:** Müşteri terim sözlüğü, orta güven uyarısı, ikinci doğrulama seti (v2'de doğru cevap %62 → %76)
- [x] **FDE v3 (kod):** Güvene embedding benzerliği, otomatik ayar seçimi, pilot geri bildirim kaydı, doğrulama v3
- [x] **FDE v3 (ölçüm):** Embedding modeliyle otomatik ayar + v3 raporu (doğru cevap %70 → %77)
- [ ] **FDE v4:** Model modunda ölçüm, çapraz kodlayıcı / daha büyük embedding modeli, pilot sorularından doğrulama seti
- [x] **Canlı demo:** Gradio (SQL + belge + KVKK tek sayfada), Hugging Face Spaces paketi
- [x] **CV uyarlayıcı v1:** Yerel uyum skoru + KVKK'lı LLM yeniden yazım + uydurma denetimi, DOCX/PDF
- [ ] **CV v2:** Etiketli ilan-CV çiftleriyle eşik ayarı, sözlük dışı beceri çıkarımı, ön yazı (cover letter)
- [ ] **Demo yayını:** Space'e yükleme ve linkin README'ye eklenmesi
- [ ] **Hafta 9–10:** Model router: soruya göre ucuz/güçlü model seçimi, maliyet ve doğruluk raporu
- [ ] **Hafta 11–12:** Gözlemlenebilirlik (Langfuse), değerlendirme raporu

## Neden agent döngüsü framework'süz?

`api/app/agent.py` bilerek LangGraph veya LangChain kullanmıyor. Döngüyü anlamak için önce sıfırdan
yazıldı; karmaşık akışlar (planlama, çoklu agent) geldiğinde framework'e geçiş ayrı bir karar olarak alınacak.
