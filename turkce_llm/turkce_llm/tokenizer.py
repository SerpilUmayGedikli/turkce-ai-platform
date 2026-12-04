"""Biçimbirim-bilinçli BPE belirteçleyici (yalnız `tokenizers` kütüphanesi, ücretsiz).

Fikir: (1) Türkçe'ye doğru küçültme/NFC, (2) kök/ek sınırlarına yumuşak ayraç (·) koy,
(3) byte-level BPE ayraçlarda bölünmeye zorlanır -> BPE ek sınırını aşan token üretmez,
(4) çözümde ayraç silinir (kayıpsız). Ayraç kapatılabilir (morfoloji=False) -> A/B karşılaştırması.
Kaynaklar: Kumru (BPE 50k), arXiv 2508.14292 (morfoloji-öncelikli), 2602.06942 (veri-sözlük-morfoloji).
"""
from __future__ import annotations
import json
import os
from collections import Counter
from typing import Iterable, Iterator

from . import dilbilgisi as dg

OZEL = ["<pad>", "<bos>", "<eos>", "<unk>", "<|kullanici|>", "<|asistan|>", "<|sistem|>", "<|son|>"]


def _kelime_say(metinler: Iterable[str], azami: int = 2_000_000) -> Counter:
    import re
    c: Counter = Counter()
    for i, m in enumerate(metinler):
        c.update(dg.kucuk_harf(w) for w in re.findall(r"[A-Za-zÇĞİıÖŞÜçğöşü]+", m))
        if i >= azami:
            break
    return c


class TurkceTokenizer:
    def __init__(self, tok, sik: set[str] | None = None, morfoloji: bool = True):
        self.tok = tok
        self.sik = sik or set()
        self.morfoloji = morfoloji
        self.ozel_id = {t: tok.token_to_id(t) for t in OZEL}
        self.pad_id, self.bos_id, self.eos_id = (self.ozel_id[t] for t in OZEL[:3])

    # --- eğitim ----------------------------------------------------------------------------------
    @classmethod
    def egit(cls, metinler: Iterator[str], sozluk: int = 32_000, morfoloji: bool = True,
             sik_kelime_sayisi: int = 20_000, yol: str | None = None) -> "TurkceTokenizer":
        from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
        metinler = list(metinler) if not isinstance(metinler, list) else metinler
        sik = {w for w, _ in _kelime_say(metinler).most_common(sik_kelime_sayisi)}
        ham = [dg.normalize(m) for m in metinler]
        if morfoloji:
            ham = [dg.on_bol(m, sik) for m in ham]
        tok = Tokenizer(models.BPE())
        # Ayraç hem bölme noktasıdır hem de baştaki boşluk ile birlikte belirteç sınırı olur.
        tok.pre_tokenizer = pre_tokenizers.Sequence([
            pre_tokenizers.Split(dg.SINIR, behavior="removed"),
            pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=True),
        ])
        tok.decoder = decoders.ByteLevel()
        tr = trainers.BpeTrainer(vocab_size=sozluk, special_tokens=OZEL, min_frequency=2,
                                 initial_alphabet=pre_tokenizers.ByteLevel.alphabet())
        tok.train_from_iterator(ham, tr)
        t = cls(tok, sik, morfoloji)
        if yol:
            t.kaydet(yol)
        return t

    # --- kullanım --------------------------------------------------------------------------------
    def _hazirla(self, metin: str) -> str:
        metin = dg.normalize(metin)
        return dg.on_bol(metin, self.sik) if self.morfoloji else metin

    def kodla(self, metin: str, bos: bool = False, eos: bool = False) -> list[int]:
        # ayraç Split(removed) ile düşer: ek sınırında BPE birleştirmesi yapılmaz
        ids = self.tok.encode(self._hazirla(metin)).ids
        return ([self.bos_id] if bos else []) + ids + ([self.eos_id] if eos else [])

    def coz(self, ids: list[int]) -> str:
        return self.tok.decode(ids, skip_special_tokens=False)

    @property
    def sozluk_boyu(self) -> int:
        return self.tok.get_vocab_size()

    def kaydet(self, klasor: str) -> None:
        os.makedirs(klasor, exist_ok=True)
        self.tok.save(os.path.join(klasor, "tokenizer.json"))
        with open(os.path.join(klasor, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"morfoloji": self.morfoloji, "sik": sorted(self.sik)}, f, ensure_ascii=False)

    @classmethod
    def yukle(cls, klasor: str) -> "TurkceTokenizer":
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(os.path.join(klasor, "tokenizer.json"))
        with open(os.path.join(klasor, "meta.json"), encoding="utf-8") as f:
            m = json.load(f)
        return cls(tok, set(m["sik"]), m["morfoloji"])

    # --- ölçüm -----------------------------------------------------------------------------------
    def verimlilik(self, metinler: list[str]) -> dict:
        """fertility = token/sözcük (düşük iyi); sözcük başına ek-sınırı uyumu."""
        import re
        n_tok = n_kel = n_tek = 0
        for m in metinler:
            for w in re.findall(r"[A-Za-zÇĞİıÖŞÜçğöşü]+", m):
                k = len(self.kodla(w)); n_tok += k; n_kel += 1; n_tek += (k == 1)
        return {"fertility": n_tok / max(n_kel, 1), "tek_token_orani": n_tek / max(n_kel, 1), "kelime": n_kel}
