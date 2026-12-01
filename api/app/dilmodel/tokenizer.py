"""Morfem farkında Türkçe tokenizer.

Fikir: önce kelime morfemlere ayrılır (ev | ler | in | den), sonra her morfem içinde BPE
çalışır. Böylece BPE, kelime sınırlarını ve ekleri rastgele parçalara bölemez. Bu, TurkishTokenizer
makalesinin (arXiv:2508.14292) temel yaklaşımıdır; burada BPE için Hugging Face `tokenizers`
kullanılır (Apache-2.0, ücretsiz).

Kayıpsızlık: morfemler yan yana yazıldığında kelime tam olarak geri gelir. Büyük harf bilgisi
ayrı işaretçilerle taşınır:
  ⇧  ilk harfi büyük kelime     (İstanbul -> ⇧ ▁istanbul)
  ⇪  tamamı büyük kelime         (TBMM -> ⇪ ▁tbm ...)
  ▁  kelimenin önünde boşluk var (boşluk, kelime başını gösterir)
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from tokenizers import Tokenizer, models, pre_tokenizers, trainers

from .morfoloji import analiz_et
from .turkce import buyuk_harf, buyuk_ilk

OZEL_TOKENLER = [
    "<pad>",
    "<unk>",
    "<bos>",
    "<eos>",
    "<kullanıcı>",
    "<asistan>",
    "<düşünce>",
    "</düşünce>",
    "<cevap>",
    "</cevap>",
]
BOSLUK = "▁"
BUYUK = "⇧"
TAMAMI_BUYUK = "⇪"
_ISARETLER = (BUYUK, TAMAMI_BUYUK)
_PARCA = re.compile(r"(\s*)(\w+|[^\w\s])")


class TurkceTokenizer:
    def __init__(self, tok: Tokenizer) -> None:
        self._tok = tok
        self._ozel = frozenset(OZEL_TOKENLER)

    @property
    def boyut(self) -> int:
        return self._tok.get_vocab_size()

    def kimlik(self, belirtec: str) -> int | None:
        return self._tok.token_to_id(belirtec)

    def metni_hazirla(self, metin: str) -> str:
        """Metni, BPE'nin eğitildiği/okuduğu morfem dizgisine çevirir."""
        parcalar: list[str] = []
        for m in _PARCA.finditer(metin):
            bosluk = bool(m.group(1))
            birim = m.group(2)
            on = BOSLUK if bosluk else ""
            if birim.isalpha():
                if len(birim) > 1 and birim.isupper():
                    parcalar.append(TAMAMI_BUYUK)
                elif birim[0].isupper():
                    parcalar.append(BUYUK)
                morf = analiz_et(birim).morfemler
                parcalar.append(on + morf[0])
                parcalar.extend(morf[1:])
            elif birim.isdigit() or birim.isalnum():
                parcalar.append(on + birim)
            else:
                parcalar.append(birim)  # noktalama: boşluk taşımaz
        return " ".join(parcalar)

    def kodla(self, metin: str) -> list[int]:
        return self._tok.encode(self.metni_hazirla(metin)).ids

    def coz(self, kimlikler: Iterable[int]) -> str:
        """Kimlikleri metne çevirir. Özel belirteçler atlanır, büyük harf işaretleri uygulanır."""
        cikti: list[str] = []
        bekleyen: str | None = None
        buyuk_mod = False
        for kimlik in kimlikler:
            b = self._tok.id_to_token(int(kimlik))
            if b is None or b in self._ozel:
                continue
            if b in _ISARETLER:
                bekleyen = b
                continue
            bosluk = b.startswith(BOSLUK)
            if bosluk:
                b = b[1:]
                cikti.append(" ")
                buyuk_mod = False
            if bekleyen == BUYUK:
                b = buyuk_ilk(b)
                bekleyen = None
            elif bekleyen == TAMAMI_BUYUK:
                b = buyuk_harf(b)
                bekleyen = None
                buyuk_mod = True
            elif buyuk_mod and b.isalpha():
                b = buyuk_harf(b)
            else:
                buyuk_mod = False
            cikti.append(b)
        return "".join(cikti).strip()

    def kaydet(self, yol: str | Path) -> None:
        self._tok.save(str(yol))

    @classmethod
    def yukle(cls, yol: str | Path) -> TurkceTokenizer:
        return cls(Tokenizer.from_file(str(yol)))


def egit(metinler: Iterable[str], sozluk_boyutu: int = 8000) -> TurkceTokenizer:
    """Morfem dizgileri üzerinde BPE eğitir. Girdi düz metin satırlarıdır."""
    tok = Tokenizer(models.BPE(unk_token="<unk>"))
    # Her morfem ayrı bir ön-belirteç olur; BPE birleşmeleri morfem sınırını aşamaz.
    tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    sarici = TurkceTokenizer(tok)
    egitici = trainers.BpeTrainer(
        vocab_size=sozluk_boyutu,
        special_tokens=OZEL_TOKENLER,
        initial_alphabet=[BOSLUK, BUYUK, TAMAMI_BUYUK],
        show_progress=False,
    )
    tok.train_from_iterator((sarici.metni_hazirla(m) for m in metinler), trainer=egitici)
    return sarici
