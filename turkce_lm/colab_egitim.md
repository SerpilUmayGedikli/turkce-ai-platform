# Ücretsiz eğitim (Colab T4 / Kaggle 2xT4 — kredi kartı gerekmez)

```bash
!git clone <bu-repo> && cd turkce-ai-platform && pip -q install -r turkce_lm/requirements.txt
# 1) Tokenizer için ~200-500 MB Türkçe metin örneği (HF akışı; ör. Vikipedi + fineweb-2 örneği) -> /content/ornek.txt
# 2) Tokenizer (morfolojik) — 32k
!python -m turkce_lm tokenizer --metin /content/ornek.txt --vocab 32000 --cikti /content/tk
# 3) Veri: akıştan temizle + tekilleştir + token (örn. 1B token)
!python -m turkce_lm veri --tokenizer /content/tk --hf HuggingFaceFW/fineweb-2:tur_Latn --azami-token 1000000000 --cikti /content/veri
# 4) Ön-eğitim — oturum kesilirse AYNI komutu tekrar çalıştırın (son.pt'den devam eder); Drive'a yazın
!python -m turkce_lm egit --veri /content/veri --tokenizer /content/tk --cikti /content/drive/MyDrive/lm \
     --boyut kucuk --adim 20000 --parti 8 --birikim 32 --sure-dk 330 --derle
# 5) Deneme
!python -m turkce_lm sohbet --model /content/drive/MyDrive/lm --tokenizer /content/tk --istem "Türkiye'nin başkenti"
```
T4'te 110M için ~15-25k token/sn beklenir (tahmin); 1B token ≈ 12-18 saat → birkaç oturum.
