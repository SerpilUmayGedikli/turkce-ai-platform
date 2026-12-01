# 02 · Çözüm Tasarımı

```mermaid
flowchart LR
    D["Müşteri dışa aktarımı<br/>md · txt · html · csv"] --> K{"katalog.json"}
    K -- "arşiv / katalog dışı" --> X["Dizine alınmaz<br/>(alım raporunda listelenir)"]
    K -- "yürürlükte" --> P["Parçalar<br/>+ sürüm, erişim, sahip"]
    P --> R1["Dizin: çalışan"]
    P --> R2["Dizin: İK"]
    P --> R3["Dizin: yönetim"]
    S["Soru + rol (SSO)"] --> M["KVKK maskeleme"]
    M --> T["Terim sözlüğü<br/>laptop = dizüstü bilgisayar"]
    T --> A["Rolün dizininde arama<br/>BM25 ilk 5 harf + embedding"]
    R1 & R2 & R3 -.-> A
    A --> Y["Yeniden sıralama<br/>+ güven"]
    Y -- "güven < 0.35" --> N["Yönlendirme<br/>(model çağrılmaz)"]
    Y -- "güven ≥ 0.35" --> L["Model ya da alıntı modu<br/>3 numaralı kaynak"]
    L --> C["Denetim<br/>kaynak · örtüşme · sayı<br/>güven < 0.45: kontrol gerekli"]
    C --> O["Cevap + kaynaklar + uyarılar + iz"]
```

## Kararlar ve gerekçeleri

**1. Sürüm ve yetki dizine almadan önce uygulanır, aramadan sonra değil.**
Aramadan sonra filtrelemek kolay görünür ama kısıtlı metin bir kez modele giderse (bağlamda, günlükte,
sağlayıcının sunucusunda) geri alınamaz. Her rol yalnızca görebildiği parçalarla kurulmuş ayrı bir dizinde
arama yapar. Bedeli: rol sayısı kadar dizin (burada 3; 46 parçada önemsiz, binlerce rolde grup bazlı
filtreli tek dizin gerekir).

**2. Yürürlükteki sürümün kaynağı katalog, dosya adı ya da tarih değil.**
"En yeni tarihli dosya kazanır" kuralı onaysız taslak notu (Ekim 2025, "yemek kartı 300 TL") güncel
sayardı. Katalogda olmayan dosya dizine girmez; bu, belge sahibine "listede yoksa asistan bilmez" diye net
bir sorumluluk verir.

**3. "Cevap yok" mesajı yetki ve kapsam dışı için aynı.**
"Bu bilgi var ama göremezsin" demek de bilgi sızdırır (zam bütçesinin hazırlandığını söyler). Aynı
nedenle kısıtlı belgelerin adlarını da listeleyen `/alim-raporu` yalnızca yönetim rolüne açıktır.

**4. Güven eşiğinin altında model çağrılmaz.**
Hem maliyet hem güvenlik: modele "kaynakta yoksa söyle" demek yeterli değil, alakasız kaynak verilince
modeller yine de cevap üretmeye meyillidir. Eşik (0.35) geliştirme setinde seçildi.

**5. Modelsiz alıntı modu birinci sınıf bir yol.**
Anahtar yoksa ya da model sağlayıcısı düşerse servis durmaz; en ilgili bölümü kaynağıyla birlikte verir
ve bunu cevapta açıkça belirtir. Değerlendirme de bu modda deterministik ve ücretsiz çalışır.

**6. Fine-tuning yok.**
Bilgi her çeyrek değişiyor (izin, yemek kartı, ücret bantları). Modele gömülen bilgi eskir ve kaynak
gösterilemez; RAG'de belge değişince cevap da değişir. Model yalnızca bilgiyi cümleye dökmek için var.

**7. Model sağlayıcısı değiştirilebilir.**
Hukuk ekibinin kararı henüz belli değil (bkz. 01, açık sorular). Kod değişmeden `.env` ile OpenAI,
Anthropic, yerel Ollama ya da mevcut LiteLLM gateway seçilir. Modele giden soru ve kaynaklar önce KVKK
Kalkanı'ndan geçer.

**8. Rol başlıktan gelir.**
Servis rolü istek gövdesinden değil `X-Rol` başlığından okur: gerçek kurulumda önündeki SSO vekil sunucusu
bu başlığı yazar. Demoda kimlik doğrulaması yoktur.

**9. Eş anlam için önce müşteri sözlüğü, sonra embedding.** (ikinci sürüm)
İlk sürümün hatalarının hepsi eş anlamlı sorulardı. Embedding bunu çözer ama müşteri ortamında model
indirilemeyebilir ve şirket jargonunu ("ring" = personel servisi) hiçbir genel model bilmez. Destek
biletlerinden derlenen bir sözlük (`terimler.json`, 70 grup) hem aramayı genişletir hem güven hesabında
"laptop" kavramını "dizüstü bilgisayar" geçen bölümde kapsanmış sayar. Bedeli bakım: her yeni ifade elle
eklenir, ve Türkçe ek farkını ("yüklüyorum" / "yüklenmelidir") çözmez.

**10. Emin olunmayan cevap reddedilmez, işaretlenir.** (ikinci sürüm)
Güven 0.35 ile 0.45 arasındaysa cevap verilir ama "kontrol gerekli" uyarısı eklenir. Sert bir eşik ya çok
reddeder ya da yanlış cevap verir; aradaki bant kullanıcıya kaynağa bakmasını söyler. Doğrulama v2'de yanlış
cevapların 2/3'ünü, doğru cevapların %9'unu işaretledi.

**11. Güven kelime örtüşmesine ek olarak anlamı da ölçer; ayarları betik seçer.** (üçüncü sürüm)
"Kıdem tazminatı nasıl hesaplanır?" sorusu, belgede "kıdem" geçtiği için kelime örtüşmesiyle yüksek güven
aldı. Güven artık kelime kapsaması ile embedding kosinüs benzerliğinin karışımı; embedding yoksa yalnızca
kapsama (ikinci sürümle aynı davranış). Karışım oranı, anlam ağırlığı ve eşikler `ayarlar.json`'da, müşteri
başına tutulur ve `eval/fde_degerlendir.py --ayar --yaz` tarafından ayar setinde önceden yazılmış bir kuralla
seçilir. Elle seçmemek, doğrulama setine bakarak ayar yapma riskini kaldırır.

**12. Pilotun çıktısı bir veri seti.** (üçüncü sürüm)
İkinci sürümün sözlüğü görülen hatalara bakarak yazıldı ve yeni sorulara az genellendi (v3: +3 puan). Gerçek
soruları toplamak için her cevap maskeli olarak kayda düşer ve kayıt numarası alır; kullanıcı oyu
`/geri-bildirim` ile eklenir; cevaplanamayan ve olumsuz oy alan sorular etiketlenip bir sonraki doğrulama seti
olur. Kayıtta gerçek kişisel veri yoktur (soru ve açıklama KVKK Kalkanı'ndan geçer).

## Yeniden kullanılan parçalar

| Platform parçası | Bu vakada |
|---|---|
| `app/rag` (BM25 ilk 5 harf, embedding, RRF) | İlk aşama arama, değiştirilmeden |
| `app/kvkk` (KVKK Kalkanı) | Soru ve kaynaklar modele gitmeden maskelenir |
| `eval/rag_degerlendir` ölçüleri | Recall ve MRR hesabı |
| CV uyarlayıcının uydurma denetimi fikri | Cevap denetimi (`denetim.py`) |

## Ölçülmeyenler (açıkça)

- **Embedding ile hibrit arama:** geliştirme ortamında model indirilemedi; rapordaki sayılar BM25 ile.
  `python -m eval.fde_degerlendir` embedding varsa onu kullanır.
- **Çapraz kodlayıcı (`FDE_CAPRAZ=1`):** kodu ve testi var, doğruluğu ölçülmedi.
- **Model modu:** rapordaki cevaplar alıntı modunda. `--saglayici openai` vb. ile ayrı rapor üretilir.
- **Üçüncü sürüm (anlam benzerliği):** kodu ve sahte embedding'le testleri var; gerçek modelle ölçülmedi.
  Ölçüm protokolü: [03-canliya-gecis.md](03-canliya-gecis.md).
