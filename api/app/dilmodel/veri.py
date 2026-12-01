"""Ham Türkçe metni eğitime hazırlar: Unicode normalizasyonu, kısa/İngilizce satırları ayıklama, tekilleştirme.

Veri kaynakları (ücretsiz, açık lisanslı): TurMix (AdaMLLab, arXiv:2512.18834, 168B token, beş açık
Türkçe kaynağın birleşimi), VNGRS / Kumru eğitim verisi üzerine yazılan rapor ve Hugging Face'teki
Türkçe korpuslar. Lisans ve içerik taraması her kaynak için ayrıca yapılmalıdır; bu modül indirme yapmaz.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable, Iterator
from pathlib import Path

from .turkce import dil_puani

MIN_KELIME = 4
MIN_TR_PUAN = 0.5


def satir_temizle(satir: str) -> str | None:
    s = unicodedata.normalize("NFC", satir)
    s = re.sub(r"\s+", " ", s).strip()
    if len(re.findall(r"\w+", s)) < MIN_KELIME:
        return None
    if dil_puani(s) < MIN_TR_PUAN:
        return None
    return s


def metinleri_oku(kaynaklar: Iterable[str | Path]) -> Iterator[str]:
    """Dosya yollarındaki satırları temizler ve tam kopyaları (özet karmasına göre) atar."""
    gorulen: set[bytes] = set()
    for yol in kaynaklar:
        with open(yol, encoding="utf-8", errors="ignore") as f:
            for satir in f:
                temiz = satir_temizle(satir)
                if temiz is None:
                    continue
                karma = hashlib.sha1(temiz.encode("utf-8")).digest()
                if karma in gorulen:
                    continue
                gorulen.add(karma)
                yield temiz
