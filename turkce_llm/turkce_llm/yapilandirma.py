"""Model boyutları ve eğitim katsayıları.

Katsayıların kaynağı (ARASTIRMA.md): nanoGPT/GPT-3 (6e-4, β=0.9/0.95, wd 0.1, warmup, cosine -> %10),
TinyLlama (4e-4, 2M token/batch, clip 1.0), Llama-2/3 (büyüdükçe LR düşer), SmolLM (WSD/trapezoid),
Chinchilla (~20 token/parametre; küçük modelde 100+ token/param 'aşırı eğitim' tercih edilir).
"""
from __future__ import annotations
from dataclasses import dataclass, asdict


@dataclass
class ModelCfg:
    sozluk: int = 32_000
    katman: int = 12
    bas: int = 12
    kv_bas: int = 4            # GQA (Llama-3, Mistral): KV önbelleği 3x küçülür
    d_model: int = 768
    d_ff: int = 2048           # SwiGLU: ~8/3 * d_model, 64'ün katı
    maks_uzunluk: int = 2048
    rope_theta: float = 500_000.0   # Llama-3
    norm_eps: float = 1e-5
    dropout: float = 0.0       # ön-eğitimde 0 (Llama, TinyLlama); küçük veride 0.1 denenebilir
    bagla: bool = True         # giriş/çıkış gömme paylaşımı (SmolLM, Gemma): küçük modelde parametre kazancı

    def parametre_sayisi(self) -> int:
        hd = self.d_model // self.bas
        att = self.d_model * (self.bas * hd) + 2 * self.d_model * (self.kv_bas * hd) + (self.bas * hd) * self.d_model
        mlp = 3 * self.d_model * self.d_ff
        emb = self.sozluk * self.d_model * (1 if self.bagla else 2)
        return emb + self.katman * (att + mlp + 2 * self.d_model) + self.d_model

    def sozluk_hali(self):
        return asdict(self)


MODELLER = {
    #            katman bas kv  d_model d_ff
    "mini":  dict(katman=6,  bas=8,  kv_bas=4, d_model=384,  d_ff=1024, maks_uzunluk=512),    # ~22M (CPU/Colab test)
    "kucuk": dict(katman=12, bas=12, kv_bas=4, d_model=768,  d_ff=2048, maks_uzunluk=1024),   # ~100M
    "orta":  dict(katman=24, bas=16, kv_bas=4, d_model=1024, d_ff=2816, maks_uzunluk=2048),   # ~300M
    "1b":    dict(katman=22, bas=32, kv_bas=8, d_model=2048, d_ff=5632, maks_uzunluk=2048),   # ~1.06B (TinyLlama biçimi)
}


@dataclass
class EgitimCfg:
    lr: float = 6e-4
    min_lr_orani: float = 0.1      # cosine/WSD sonunda tepe LR'nin %10'u
    beta1: float = 0.9
    beta2: float = 0.95            # 0.999 değil: büyük-batch kararlılığı (GPT-3, Llama, TinyLlama)
    eps: float = 1e-8
    weight_decay: float = 0.1
    grad_clip: float = 1.0
    warmup_adim: int = 2000
    toplam_adim: int = 20_000
    cizelge: str = "cosine"        # "cosine" | "wsd" (warmup-stable-decay, SmolLM/MiniCPM; devam eğitimi kolay)
    wsd_decay_orani: float = 0.1
    batch_token: int = 524_288     # ~0.5M token (nanoGPT); 1B için 1-2M
    mikro_batch: int = 8
    seq: int = 1024
    dtype: str = "bfloat16"
    z_loss: float = 1e-4           # PaLM/Chinchilla: logit patlamasını bastırır
    ema: float = 0.0
    kayit_aralik: int = 1000
    degerlendirme_aralik: int = 500
    tohum: int = 1337


# model boyutuna göre önerilen tepe LR / batch (TinyLlama, Llama-2 tablosu, SmolLM)
ONERI = {
    "mini":  dict(lr=1e-3, batch_token=131_072, warmup_adim=500),
    "kucuk": dict(lr=6e-4, batch_token=524_288, warmup_adim=2000),
    "orta":  dict(lr=3e-4, batch_token=524_288, warmup_adim=2000),
    "1b":    dict(lr=4e-4, batch_token=2_097_152, warmup_adim=2000),
}
