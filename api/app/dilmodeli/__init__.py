"""Sıfırdan Türkçe dil modeli: morfoloji-farkındalıklı tokenizer + modern decoder-only Transformer.

Tamamen açık kaynak ve ücretsiz: API anahtarı yok, dış model yok. Bileşenler ve kaynakları
README.md dosyasında. Model küçüktür; CPU'da mekanizmayı göstermek ve test etmek içindir.
"""

from .morfoloji import ek_ayir, harmoni_ihlali, tr_lower, tr_upper
from .tokenizer import MorfemTokenizer

__all__ = ["ek_ayir", "harmoni_ihlali", "tr_lower", "tr_upper", "MorfemTokenizer"]
