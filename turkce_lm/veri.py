"""Ücretsiz veri hattı: indirme (Hugging Face, isteğe bağlı), temizleme, dedupe, token .bin."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np

from . import turkce as tr

HF_KAYNAKLARI = {
    "wiki": ("wikimedia/wikipedia", "20231101.tr", "text"),
    "culturax": ("uonlp/CulturaX", "tr", "text"),
    "fineweb2": ("HuggingFaceFW/fineweb-2", "tur_Latn", "text"),
}
_TR_HARF = set("abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ")


def kalite_uygun_mu(belge: str, min_uzun=200, min_tr_oran=0.6) -> bool:
    if len(belge) < min_uzun:
        return False
    harf = [c for c in belge if c.isalpha()]
    if not harf:
        return False
    # Latin dışı harf oranı yüksekse (başka dil) ele
    if sum(c in _TR_HARF for c in harf) / len(harf) < 0.97:
        return False
    # Türkçe'ye özgü bir ünlü/ünsüz ya da sık sözcük görülmeli (İngilizceyi eler)
    sik = re.findall(r"\b(ve|bir|bu|için|ile|de|da|çok|olarak|gibi)\b", belge.lower())
    return len(sik) / max(1, len(belge.split())) >= 0.02


def temizle(belgeler, dedupe=True):
    """Belge akışını normalleştirir, kalite süzer, satır-düzeyi ve belge-düzeyi tekrarları eler."""
    görülen: set[bytes] = set()
    for b in belgeler:
        b = tr.normallestir(b).strip()
        b = re.sub(r"[ \t]+", " ", b)
        b = re.sub(r"\n{3,}", "\n\n", b)
        if not kalite_uygun_mu(b):
            continue
        if dedupe:
            h = hashlib.blake2b(tr.kucult(re.sub(r"\W+", "", b)).encode(), digest_size=12).digest()
            if h in görülen:
                continue
            görülen.add(h)
            satirlar = []
            for s in b.split("\n"):
                if len(s) > 60:
                    hs = hashlib.blake2b(s.encode(), digest_size=8).digest()
                    if hs in görülen:
                        continue
                    görülen.add(hs)
                satirlar.append(s)
            b = "\n".join(satirlar)
        yield b


def hf_belgeler(kaynak: str, maks_belge: int | None = None):
    """Akışlı indirme; `pip install datasets` gerekir (ücretsiz)."""
    from datasets import load_dataset  # type: ignore
    ad, config, alan = HF_KAYNAKLARI[kaynak]
    ds = load_dataset(ad, config, split="train", streaming=True)
    for i, ex in enumerate(ds):
        if maks_belge and i >= maks_belge:
            break
        yield ex[alan]


def yerel_belgeler(yol: str | Path):
    for p in sorted(Path(yol).rglob("*")) if Path(yol).is_dir() else [Path(yol)]:
        if p.suffix.lower() in {".txt", ".md"}:
            yield p.read_text(encoding="utf-8", errors="ignore")


def bin_yaz(belgeler, tok, cikti_dir: str | Path, dogrulama_orani=0.01, seed=0):
    """Belgeleri tokenlayıp train.bin / val.bin (uint16 veya uint32) yazar."""
    from .tokenizer import EOS
    cikti = Path(cikti_dir)
    cikti.mkdir(parents=True, exist_ok=True)
    dt = np.uint16 if tok.vocab_size < 65536 else np.uint32
    rng = np.random.default_rng(seed)
    tr_f, va_f = open(cikti / "train.bin", "wb"), open(cikti / "val.bin", "wb")
    n_tr = n_va = 0
    for i, b in enumerate(belgeler):
        ids = np.asarray(tok.encode(b, eos=True), dtype=dt)
        # küçük veride de doğrulama kümesi boş kalmasın: ilk belge her zaman doğrulamaya
        if i == 0 or rng.random() < dogrulama_orani:
            va_f.write(ids.tobytes()); n_va += len(ids)
        else:
            tr_f.write(ids.tobytes()); n_tr += len(ids)
    tr_f.close(); va_f.close()
    (cikti / "bilgi.txt").write_text(f"dtype={np.dtype(dt).name}\nvocab={tok.vocab_size}\ntrain={n_tr}\nval={n_va}\n")
    return n_tr, n_va
