"""Türkçe düşünebilen, morfoloji-farkında küçük dil modeli (sıfırdan, ücretsiz araçlarla).

Modüller:
  morfoloji   Ünlü uyumu, ünsüz benzeşmesi, kök-ek ayırma
  tokenizer   Morfem sınırlarını koruyan BPE (byte-fallback'li)
  model       RMSNorm, RoPE, GQA, QK-norm, SwiGLU, softcap, KV önbellek
  optim       Muon (Newton-Schulz) + AdamW, kosinüs ısınma/inme
  veri        Yerel metinlerden akış ve batch üretimi
  egit        Eğitim döngüsü ve kontrol noktası
  uret        Örnekleme ve üretim

Ayrıntılı araştırma ve kaynaklar: ARASTIRMA.md
"""
