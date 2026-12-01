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
| Değeri kanıtla | Ayrı geliştirme ve doğrulama setleri, naif ve kurumsal kurulum karşılaştırması | `api/eval/fde_*.py`, [rapor](../api/eval/sonuclar/fde_rapor.md) |
| Sağlamlaştır | Model hatasında alıntı moduna düşme, cevap denetimi, KVKK maskeleme, testler | `api/tests/test_fde.py` |
| Yayına al | HTTP servisi, Docker, canlıya geçiş kararı, işletim kılavuzu | [03-canliya-gecis.md](03-canliya-gecis.md) |
| Geri bildirim | Ürün ekibine taşınacak dersler | [04-urun-geri-bildirimi.md](04-urun-geri-bildirimi.md) |

## Kısa sonuç (doğrulama seti, 33 soru)

| Ölçü | Naif kurulum | Kurumsal kurulum |
|---|---|---|
| Doğru cevap | 70% | **81%** |
| Yetkisiz / kapsam dışı soruyu doğru yönlendirme | 50% | **100%** |
| Yetki sızıntısı (gizli bilgi cevapta) | 3 | **0** |
| Eski ya da onaysız belgeden alıntı | 3 | **0** |
| Yanlış red (cevap varken yönlendirme) | 15% | 15% |

"Naif kurulum" klasördeki her dosyayı herkese açık dizine atar: hızlı bir prototipin ilk hâli. Kazancın
neredeyse tamamı **veri yönetişiminden** (katalog, sürüm, yetki) geliyor, model tarafındaki numaralardan
değil: yeniden sıralama MRR'yi yalnızca 0.92'den 0.93'e çıkardı.

**Karar:** pilot (tek depo + İK ekibi) için hazır, şirket geneli için değil. Doğru cevap %85 hedefinin,
yanlış red %10 hedefinin gerisinde. Gerekçe ve sonraki adımlar [canlıya geçiş raporunda](03-canliya-gecis.md).

## Çalıştırma

```bash
cd api
python -m app.fde "Yarım gün izin kullanabiliyor muyuz?"                   # komut satırı
python -m app.fde --rol yonetim "Kıdemli uzman ücret bandı nedir?"
uvicorn app.fde.servis:app --port 8200                                      # http://localhost:8200/docs
python -m eval.fde_degerlendir                                              # rapor (API anahtarı gerekmez)
python -m eval.fde_degerlendir --ayar                                       # geliştirme setinde ayar taraması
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
  asistan.py     uçtan uca akış: KVKK -> yetkili dizin -> arama -> sıralama -> karar -> cevap -> denetim
  saglayici.py   OpenAI / Anthropic / Ollama / LiteLLM gateway / modelsiz
  denetim.py     cevaptaki her cümle kaynağına dayanıyor mu, sayılar kaynakta var mı
  servis.py      FastAPI: /sor, /belgeler, /alim-raporu, /saglik
api/data/fde/pusula/   müşteri belgeleri (11 dosya, 4 biçim) + katalog.json
api/eval/fde_sorular.py, fde_degerlendir.py   soru setleri ve değerlendirme
```
