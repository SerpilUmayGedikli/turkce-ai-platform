"""Türkçe düşünen dil modeli: morfoloji, morfem farkında tokenizer, dönüştürücü, eğitim ve GRPO.

Modüller:
  turkce.py       Türkçe büyük/küçük harf (I/İ) ve dil tespiti
  morfoloji.py    Ünlü uyumu, ünsüz benzeşmesi, kök-ek ayrıştırma (kayıpsız)
  tokenizer.py    Morfem farkında BPE (Hugging Face tokenizers)
  model.py        RMSNorm, RoPE, GQA, SwiGLU, bağlı embedding
  optimizasyon.py Muon + AdamW, kosinüs öğrenme oranı
  egitim.py       Ön eğitim, SFT, kaydetme/yükleme, Chinchilla bütçesi
  pekistirme.py   GRPO ve Türkçe ödül fonksiyonu
  uretim.py       Sıcaklık, top-p, tekrar cezası
  veri.py         Metin temizleme ve tekilleştirme

Tasarım notları ve kaynaklar: TASARIM.md
Komut satırı: python -m app.dilmodel --help
"""
