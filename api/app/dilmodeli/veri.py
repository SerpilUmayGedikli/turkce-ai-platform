"""Eğitim verisi: yerel Türkçe metin dosyalarını okur, token akışına çevirir, mini-batch üretir.

Kaynak olarak ücretsiz ve açık metinler (Türkçe Vikipedi dökümleri, kamu metinleri, repodaki
belgeler) kullanılabilir. Bu modül yalnızca yerel dosyalarla çalışır; indirme yapmaz.
"""

from __future__ import annotations

from pathlib import Path

import torch

from .tokenizer import MorfemBPE

METIN_UZANTILARI = {".txt", ".md"}


def metin_dosyalari(kaynak: list[str | Path]) -> list[str]:
    """Verilen dosya ve klasörlerdeki metinleri (özyinelemeli) okur."""
    metinler: list[str] = []
    for yol in map(Path, kaynak):
        dosyalar = [yol] if yol.is_file() else sorted(yol.rglob("*"))
        for d in dosyalar:
            if d.is_file() and d.suffix.lower() in METIN_UZANTILARI:
                metinler.append(d.read_text(encoding="utf-8", errors="replace"))
    if not metinler:
        raise FileNotFoundError(f"Eğitim metni bulunamadı: {kaynak}")
    return metinler


def akis_olustur(tok: MorfemBPE, metinler: list[str]) -> torch.Tensor:
    """Her belgeyi <bos> ... <eos> ile çerçeveleyip tek bir token akışında birleştirir."""
    ids: list[int] = []
    for m in metinler:
        ids.append(tok.bos_id)
        ids.extend(tok.kodla(m))
        ids.append(tok.eos_id)
    return torch.tensor(ids, dtype=torch.long)


def bolunmus(akis: torch.Tensor, val_orani: float = 0.05) -> tuple[torch.Tensor, torch.Tensor]:
    """Akışı sıralı olarak eğitim ve doğrulama parçalarına böler (sızıntıyı önler)."""
    n_val = max(1, int(len(akis) * val_orani))
    return akis[:-n_val], akis[-n_val:]


class BatchUretici:
    """Akıştan rastgele pencereler çeker. x = s[i:i+T], y = s[i+1:i+T+1]."""

    def __init__(self, akis: torch.Tensor, ctx_len: int, batch: int, seed: int = 0) -> None:
        if len(akis) <= ctx_len + 1:
            raise ValueError(f"Akış ({len(akis)} token) bağlam uzunluğundan ({ctx_len}) kısa")
        self.akis = akis
        self.T = ctx_len
        self.B = batch
        self.jen = torch.Generator().manual_seed(seed)

    def al(self) -> tuple[torch.Tensor, torch.Tensor]:
        bas = torch.randint(0, len(self.akis) - self.T - 1, (self.B,), generator=self.jen)
        idx = torch.stack([self.akis[i:i + self.T] for i in bas.tolist()])
        hedef = torch.stack([self.akis[i + 1:i + self.T + 1] for i in bas.tolist()])
        return idx, hedef
