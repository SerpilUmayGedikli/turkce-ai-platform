# turkce_lm — ücretsiz, biçimbirim-bilinçli Türkçe dil modeli

Araştırma ve gerekçeler: [ARASTIRMA.md](ARASTIRMA.md). Her şey ücretsiz: PyTorch (CPU/Colab/Kaggle), Hugging Face açık veri.

| Dosya | İş |
|---|---|
| `turkce.py` | İ/ı büyük-küçük harf, ünlü uyumu, ek arketipleri (lAr, DA, Hn…) |
| `tokenizer.py` | kök+ek ayırıcı + bayt-BPE (birleştirme ek sınırını geçmez, `<unk>` yok, kayıpsız) |
| `model.py` | RMSNorm, RoPE, GQA, QK-norm, SwiGLU, bağlı gömme |
| `optim.py` | Muon (Newton–Schulz 3.4445/−4.7750/2.0315) + AdamW, WSD çizelge |
| `veri.py`, `hazirla.py` | indirme, temizleme, dedupe, token `.bin` |
| `egit.py`, `uret.py` | eğitim (bits-per-byte raporlar), üretim |

```bash
pip install torch numpy datasets
python -m turkce_lm.hazirla --kaynak wiki --cikti veri --vocab 16000        # veya yerel:<klasör>
python -m turkce_lm.egit --veri veri --cikti ckpt --boyut kucuk --adim 5000 # GPU önerilir
python -m turkce_lm.uret --ckpt ckpt/son.pt --veri veri --istem "Türkiye'nin başkenti"
python -m turkce_lm.hazirla --kaynak wiki --cikti veri_duz --duz_bpe        # karşılaştırma tokenizer'ı
python -m pytest -q turkce_lm/tests
```

Durum: uçtan uca duman testi (9 belge, 4,6M parametre, 10 adım) çalıştı; birim testler geçti. Gerçek ölçekli eğitim ve
kalite ölçümü (TR-MMLU, düz BPE ile bits-per-byte karşılaştırması) **henüz yapılmadı** — test aşaması.
Hiperparametreler yayımlanmış değerlerden alınmış başlangıç noktalarıdır, bu veri için ayarlanmamıştır.
Bilinen sınırlar: kök sözlüğü korpus sıklığından gelir (ünsüz yumuşaması ve kaynaşma yok), `uret` KV önbelleği kullanmaz (yavaş).
