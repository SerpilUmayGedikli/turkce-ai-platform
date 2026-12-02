"""Morfem-farkında BPE tokenizer.

Hat: metin -> (morfem sınırı işaretleme) -> BPE (sınırdan geçen birleşme yok) -> ids.
Sınır işareti ön-tokenizerda silinir; ByteLevel kodlama kayıpsızdır, decode orijinal metni verir.
Literatür notu (docs/ARASTIRMA.md): ~32-50k sözcük hazinesi, Türkçe ağırlıklı derlem ve
kök/ek sınırına saygı, saf BPE'ye göre daha az token ve daha yüksek morfolojik hizalanma sağlar.
"""
from __future__ import annotations
import json, os
from tokenizers import Tokenizer, models, trainers, pre_tokenizers, decoders, Regex
from .morfoloji import MorfolojikBolucu, SINIR

OZEL = ["<|pad|>", "<|bos|>", "<|eos|>", "<|kullanici|>", "<|asistan|>", "<|sistem|>", "<|son|>", "<|bilinmeyen|>"]

# Sözcük / sayı (tek tek rakam) / noktalama; baştaki boşluk sözcüğe yapışır (GPT tarzı)
_REGEX = r" ?[A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]+| ?\p{N}| ?[^\sA-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû\p{N}]+|\s+"


def _ham_tokenizer(vocab_boyutu: int | None = None):
    tok = Tokenizer(models.BPE(unk_token=None, byte_fallback=False))
    tok.pre_tokenizer = pre_tokenizers.Sequence([
        pre_tokenizers.Split(Regex(SINIR), behavior="removed"),  # morfem sınırı: birleşme engeli
        pre_tokenizers.Split(Regex(_REGEX), behavior="isolated"),
        pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=False),
    ])
    tok.decoder = decoders.ByteLevel()
    return tok


class TurkceTokenizer:
    def __init__(self, tok: Tokenizer, bolucu: MorfolojikBolucu | None):
        self.tok, self.bolucu = tok, bolucu
        self.pad_id, self.bos_id, self.eos_id = (tok.token_to_id(x) for x in OZEL[:3])
        self.kullanici_id, self.asistan_id, self.sistem_id, self.son_id = (tok.token_to_id(x) for x in OZEL[3:7])

    @property
    def vocab_boyutu(self) -> int:
        return self.tok.get_vocab_size()

    def _hazirla(self, metin: str) -> str:
        return self.bolucu.parcala(metin) if self.bolucu else metin

    def kodla(self, metin: str, bos: bool = False, eos: bool = False) -> list[int]:
        ids = self.tok.encode(self._hazirla(metin), add_special_tokens=False).ids
        return ([self.bos_id] if bos else []) + ids + ([self.eos_id] if eos else [])

    def coz(self, ids: list[int]) -> str:
        return self.tok.decode(ids, skip_special_tokens=False)

    def sohbet_kodla(self, mesajlar: list[dict], asistan_basla: bool = True):
        """mesajlar: [{'rol': 'sistem|kullanici|asistan', 'icerik': str}] -> (ids, maske)
        maske=1 yalnız asistan yanıtı + <|son|> üzerinde (SFT kaybı için)."""
        ids, maske = [self.bos_id], [0]
        etiket = {"sistem": self.sistem_id, "kullanici": self.kullanici_id, "asistan": self.asistan_id}
        for m in mesajlar:
            ek = self.kodla(m["icerik"])
            ids += [etiket[m["rol"]]] + ek + [self.son_id]
            hedef = 1 if m["rol"] == "asistan" else 0
            maske += [0] + [hedef] * len(ek) + [hedef]
        if asistan_basla:
            ids.append(self.asistan_id); maske.append(0)
        return ids, maske

    def kaydet(self, dizin: str):
        os.makedirs(dizin, exist_ok=True)
        self.tok.save(os.path.join(dizin, "tokenizer.json"))
        with open(os.path.join(dizin, "bolucu.json"), "w", encoding="utf8") as f:
            json.dump({"var": self.bolucu is not None,
                       "sayac": dict(self.bolucu.sayac.most_common(200_000)) if self.bolucu else {}}, f, ensure_ascii=False)

    @classmethod
    def yukle(cls, dizin: str) -> "TurkceTokenizer":
        tok = Tokenizer.from_file(os.path.join(dizin, "tokenizer.json"))
        tok.pre_tokenizer = _ham_tokenizer().pre_tokenizer  # özel ön-tokenizer serileşse de güvenli tarafta kal
        b = None
        with open(os.path.join(dizin, "bolucu.json"), encoding="utf8") as f:
            d = json.load(f)
        if d["var"]:
            b = MorfolojikBolucu(); b.sayac.update(d["sayac"])
        return cls(tok, b)


def egit(metinler, vocab_boyutu: int = 32_000, morfolojik: bool = True, cikti: str | None = None) -> TurkceTokenizer:
    """metinler: yeniden gezilebilir (liste) str koleksiyonu. Morfolojik modda iki geçiş yapar."""
    metinler = list(metinler)
    bolucu = MorfolojikBolucu().fit(metinler) if morfolojik else None
    tok = _ham_tokenizer()
    trainer = trainers.BpeTrainer(vocab_size=vocab_boyutu, special_tokens=OZEL, min_frequency=2,
                                  initial_alphabet=pre_tokenizers.ByteLevel.alphabet(), show_progress=False)
    tok.train_from_iterator((bolucu.parcala(t) if bolucu else t for t in metinler), trainer=trainer)
    t = TurkceTokenizer(tok, bolucu)
    if cikti:
        t.kaydet(cikti)
    return t
