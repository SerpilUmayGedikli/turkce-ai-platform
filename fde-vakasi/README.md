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

## Kısa sonuç (doğrulama v3, 39 soru, hiçbir ayara girmemiş)

| Ölçü | Naif kurulum | İlk sürüm | İkinci sürüm |
|---|---|---|---|
| Doğru cevap | 70% | 67% | 70% |
| Yanlış red (cevap varken yönlendirme) | 30% | 33% | 27% |
| Yetkisiz / kapsam dışı soruyu doğru yönlendirme | 33% | 56% | 67% |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | **0** | **0** |
| Eski ya da onaysız belgeden alıntı | 0 | **0** | **0** |
| Yanlış cevaplardan "kontrol gerekli" işaretlenen | 0/6 | 0/4 | 2/4 |

- **Naif kurulum:** klasördeki her dosya, herkese açık tek dizin. Hızlı bir prototipin ilk hâli.
- **İlk sürüm:** katalog, sürüm ve yetki kuralları ile yeniden sıralama. Sızıntıyı sıfırlayan bu kurallar.
- **İkinci sürüm:** müşteri terim sözlüğü ve orta güven uyarısı. v2'de doğru cevabı %62'den %76'ya
  çıkarmıştı; sözlük yazılırken görülmemiş v3'te kazanç yalnızca 3 puan. **Kazancın çoğu aşırı uyumdu.**
- **Üçüncü sürüm** (anlam benzerliği, otomatik ayar, pilot geri bildirim kaydı) kodlandı ve testli, ama
  embedding modeli bu ortamda indirilemediği için ölçülmedi. Ölçüm protokolü canlıya geçiş raporunda.

**Karar:** pilot (tek depo + İK ekibi) için hazır, şirket geneli için değil. Hiçbir sürüm doğru cevap %85,
yanlış red %10 ve doğru yönlendirme %90 hedeflerine ulaşmadı. Pilotun asıl çıktısı gerçek çalışan
sorularından bir doğrulama seti olmalı. Gerekçe: [canlıya geçiş raporu](03-canliya-gecis.md).

## Çalıştırma

```bash
cd api
python -m app.fde "Yarım gün izin kullanabiliyor muyuz?"                   # komut satırı
python -m app.fde --rol yonetim "Kıdemli uzman ücret bandı nedir?"
uvicorn app.fde.servis:app --port 8200                                      # http://localhost:8200/docs
python -m eval.fde_degerlendir                                              # rapor (API anahtarı gerekmez)
python -m eval.fde_degerlendir --ayar                                       # ayar setinde ağırlık/eşik taraması
python -m eval.fde_degerlendir --ayar --yaz                                 # embedding varsa üçüncü sürüm ayarları
python -m eval.fde_pilot ozet                                               # pilot göstergeleri
python -m eval.fde_pilot adaylar                                            # etiketlenecek pilot soruları -> CSV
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
  pilot.py       maskeli cevap ve oy kaydı, pilot özeti, etiketlenecek aday sorular
  servis.py      FastAPI: /sor, /geri-bildirim, /belgeler, /alim-raporu, /pilot-ozet, /saglik
api/data/fde/pusula/   müşteri belgeleri (11 dosya, 4 biçim) + katalog.json + terimler.json (+ ayarlar.json)
api/eval/fde_sorular.py, fde_degerlendir.py, fde_pilot.py   soru setleri, değerlendirme, pilot verisi
```
