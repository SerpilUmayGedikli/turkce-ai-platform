# FDE Vakası: Pusula Lojistik Bilgi Asistanı

Bu klasör, platformdaki parçaların (hibrit RAG, KVKK Kalkanı, değiştirilebilir model) **bir müşteriye
yerleştirilmesini** baştan sona gösteren bir Forward Deployed Engineer vakasıdır. Müşteri hayalidir;
belgeler, sayılar ve kişiler uydurmadır.

Bir FDE'nin işi model eğitmek değil, **dağınık bir müşteri ortamında çalışan, ölçülmüş ve güvenli bir
sistemi teslim etmek** ve öğrendiklerini ürün ekibine geri taşımaktır. Bu yüzden vaka kod kadar belge de
içerir:

| Aşama | Teslim edilen | Dosya |
|---|---|---|
| Keşif | Sorun, paydaşlar, veri envanteri, ölçülebilir başarı kriterleri | [01-kesif-brifi.md](01-kesif-brifi.md) |
| Prototip | Okuma, yetki, sürüm, arama, sıralama, cevap, denetim | [02-cozum-tasarimi.md](02-cozum-tasarimi.md), `api/app/fde/` |
| Değeri kanıtla | Ayar setleri ve iki ayrı doğrulama seti, naif / ilk sürüm / ikinci sürüm karşılaştırması | `api/eval/fde_*.py`, [rapor](../api/eval/sonuclar/fde_rapor.md) |
| Sağlamlaştır | Model hatasında alıntı moduna düşme, cevap denetimi, KVKK maskeleme, testler | `api/tests/test_fde.py` |
| Yayına al | HTTP servisi, Docker, canlıya geçiş kararı, işletim kılavuzu | [03-canliya-gecis.md](03-canliya-gecis.md) |
| Geri bildirim | Ürün ekibine taşınacak dersler | [04-urun-geri-bildirimi.md](04-urun-geri-bildirimi.md) |

## Kısa sonuç (doğrulama v2, 36 soru, günlük dille sorulmuş)

| Ölçü | Naif kurulum | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap | 59% | 62% | **76%** |
| Yanlış red (cevap varken yönlendirme) | 28% | 28% | **21%** |
| Yetkisiz / kapsam dışı soruyu doğru yönlendirme | 57% | 71% | 71% |
| Yetki sızıntısı (gizli bilgi cevapta) | 2 | **0** | **0** |
| Eski ya da onaysız belgeden alıntı | 3 | **0** | **0** |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/7 | 0/5 | **2/3** |

- **Naif kurulum:** klasördeki her dosyayı herkese açık tek bir dizine atar; hızlı bir prototipin ilk hâli.
- **İlk sürüm:** belge kataloğu, sürüm ve yetki kuralları ile yeniden sıralama. Sızıntıyı ve eski belge
  sorununu sıfırlayan bu kurallardı, model tarafındaki numaralar değil.
- **İkinci sürüm:** müşteri terim sözlüğü ve orta güven uyarısı eklendi. Eş anlamlı soruların bir kısmı
  kurtarıldı.

İlk sürümün kendi doğrulama setinde (v1, belgeye daha yakın ifadeler) sonuç %81 doğru cevap, %100 doğru
yönlendirmeydi; v2 daha zor ve daha gerçekçi. v2'deki ikinci sürüm sonucu iyimserdir: terim sözlüğü
yazılırken v2 hataları görülmüştü.

**Karar:** pilot (tek depo + İK ekibi) için hazır, şirket geneli için değil. Doğru cevap %85, yanlış red %10
ve doğru yönlendirme %90 hedeflerinin gerisinde. Kelime tabanlı yöntemin tavanına yaklaşıldı; sıradaki adım
embedding ile anlam benzerliği. Gerekçe: [canlıya geçiş raporu](03-canliya-gecis.md).

## Çalıştırma

```bash
cd api
python -m app.fde "Yarım gün izin kullanabiliyor muyuz?"                   # komut satırı
python -m app.fde --rol yonetim "Kıdemli uzman ücret bandı nedir?"
uvicorn app.fde.servis:app --port 8200                                      # http://localhost:8200/docs
python -m eval.fde_degerlendir                                              # rapor (API anahtarı gerekmez)
python -m eval.fde_degerlendir --ayar                                       # ayar setinde ağırlık/eşik taraması
python -m pytest tests/test_fde.py -q
```

Docker ile: `docker compose up -d --build fde`. Model seçimi `.env` içindeki `LLM_SAGLAYICI` ile yapılır
(`openai`, `anthropic`, `ollama`, `gateway`, `cevrimdisi`). Anahtar yoksa asistan **alıntı modunda**
çalışır: en ilgili bölümü kaynağıyla birlikte aynen verir.

## Kod haritası

```
api/app/fde/
  katalog.py     md/txt/html/csv okuma, katalog, sürüm ve yetki kuralları, alım raporu
  siralayici.py  yeniden sıralama (modelsiz "kapsama" ya da çapraz kodlayıcı) ve cevap güveni
  terimler.py    müşteri terim sözlüğü: sorgu genişletme ve kavram bazlı kapsama
  asistan.py     uçtan uca akış: KVKK -> yetkili dizin -> arama -> sıralama -> karar -> cevap -> denetim
  saglayici.py   OpenAI / Anthropic / Ollama / LiteLLM gateway / modelsiz
  denetim.py     cevaptaki her cümle kaynağına dayanıyor mu, sayılar kaynakta var mı
  servis.py      FastAPI: /sor, /belgeler, /alim-raporu, /saglik
api/data/fde/pusula/   müşteri belgeleri (11 dosya, 4 biçim) + katalog.json + terimler.json
api/eval/fde_sorular.py, fde_degerlendir.py   soru setleri ve değerlendirme
```
