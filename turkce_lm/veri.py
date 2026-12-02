"""Ücretsiz Türkçe derlemlerden veri hazırlama: akış, temizlik, tekilleştirme, ikili (.bin) token dosyası.

Önerilen ücretsiz kaynaklar (HF datasets, akış modunda; indirmeden):
  - HuggingFaceFW/fineweb-2 (name='tur_Latn')      ~ çok büyük, süzülmüş web (ODC-By)
  - uonlp/CulturaX (name='tr')                      temizlenmiş mC4+OSCAR
  - HPLT/HPLT2.0_cleaned (name='tur_Latn')
  - wikimedia/wikipedia (name='20231101.tr')        küçük ama yüksek kalite
  - vngrs-ai/vngrs-web-corpus                       Kumru'nun ön-eğitim derlemi (Türkçe)
Lisans/şartları kullanmadan önce kendiniz doğrulayın.
"""
from __future__ import annotations
import hashlib, json, os, re, unicodedata
import numpy as np

TR_HARF = set("çğıöşüÇĞİÖŞÜ")
_BOSLUK = re.compile(r"[ \t ]+")


def normalle(m: str) -> str:
    """NFC, kontrol karakteri ve çoklu boşluk temizliği. Türkçe harfleri BOZMAZ (İ/ı ayrı kalır)."""
    m = unicodedata.normalize("NFC", m).replace("\r\n", "\n").replace("\r", "\n")
    m = "".join(c for c in m if c == "\n" or c == "\t" or unicodedata.category(c)[0] != "C")
    m = _BOSLUK.sub(" ", m)
    return re.sub(r"\n{3,}", "\n\n", m).strip()


def kalite_filtresi(m: str, min_kar=200, max_kar=200_000) -> bool:
    """Gopher/C4/FineWeb tarzı sezgiler + Türkçe dil işareti."""
    n = len(m)
    if not (min_kar <= n <= max_kar):
        return False
    harf = sum(c.isalpha() for c in m)
    if harf / n < 0.6:                       # sembol/sayı çöplüğü
        return False
    sozc = m.split()
    if not 20 <= len(sozc) <= 40_000:
        return False
    if len(set(sozc)) / len(sozc) < 0.2:      # aşırı tekrar
        return False
    satirlar = [s for s in m.split("\n") if s.strip()]
    if satirlar and len(set(satirlar)) / len(satirlar) < 0.6:
        return False
    # Türkçe sinyali: ç/ğ/ı/ö/ş/ü oranı (Türkçede ~%8-12 harf) + yaygın işlev sözcükleri
    tr_oran = sum(c in TR_HARF for c in m) / max(harf, 1)
    yaygin = sum(w.lower() in {"ve", "bir", "bu", "için", "ile", "da", "de", "çok", "olarak", "gibi"} for w in sozc) / len(sozc)
    return tr_oran > 0.02 and yaygin > 0.03


class Tekillestirici:
    """Kesin (SHA1) + yaklaşık (5'li sözcük şingle MinHash-lite: min 16 hash) tekilleştirme."""
    def __init__(self, esik_ortak=10):
        self.tam, self.imza, self.esik = set(), {}, esik_ortak

    def tekrar_mi(self, m: str) -> bool:
        h = hashlib.sha1(m.encode()).digest()[:12]
        if h in self.tam:
            return True
        self.tam.add(h)
        w = m.lower().split()
        sing = {" ".join(w[i:i + 5]) for i in range(0, max(len(w) - 4, 1), 3)}
        sig = sorted(int.from_bytes(hashlib.blake2b(s.encode(), digest_size=6).digest(), "big") for s in sing)[:16]
        for s in sig:
            if s in self.imza:
                kars = self.imza[s]
                if len(set(sig) & kars) >= self.esik:
                    return True
        k = frozenset(sig)
        for s in sig:
            self.imza[s] = k
        return False


def hf_akis(ad: str, ad2: str | None = None, bolum="train", alan="text"):
    from datasets import load_dataset  # pip install datasets
    for ornek in load_dataset(ad, ad2, split=bolum, streaming=True):
        yield ornek[alan]


def yerel_akis(yollar):
    for y in yollar:
        with open(y, encoding="utf8") as f:
            yield from (b for b in f.read().split("\n\n"))


def hazirla(akis, tokenizer, cikti_dizin, azami_token=None, dogrulama_orani=0.005):
    """akis -> temizle -> tekilleştir -> token -> uint16 .bin (egitim/dogrulama)."""
    os.makedirs(cikti_dizin, exist_ok=True)
    assert tokenizer.vocab_boyutu < 65_536
    tek, toplam, sayim = Tekillestirici(), 0, {"gorulen": 0, "kalan": 0}
    f_e = open(os.path.join(cikti_dizin, "egitim.bin"), "wb")
    f_d = open(os.path.join(cikti_dizin, "dogrulama.bin"), "wb")
    for m in akis:
        sayim["gorulen"] += 1
        m = normalle(m)
        if not kalite_filtresi(m) or tek.tekrar_mi(m):
            continue
        sayim["kalan"] += 1
        ids = tokenizer.kodla(m, bos=True, eos=True)
        dosya = f_d if int(hashlib.md5(m[:64].encode()).hexdigest(), 16) % 1000 < dogrulama_orani * 1000 else f_e
        np.asarray(ids, dtype=np.uint16).tofile(dosya)
        toplam += len(ids)
        if azami_token and toplam >= azami_token:
            break
    f_e.close(); f_d.close()
    sayim["token"] = toplam
    json.dump(sayim, open(os.path.join(cikti_dizin, "ozet.json"), "w"))
    return sayim


class IkiliVeri:
    def __init__(self, yol, ctx, aygit):
        self.d, self.ctx, self.aygit = np.memmap(yol, dtype=np.uint16, mode="r"), ctx, aygit

    def parti(self, b):
        import torch
        ix = np.random.randint(0, len(self.d) - self.ctx - 1, b)
        x = torch.from_numpy(np.stack([self.d[i:i + self.ctx] for i in ix]).astype(np.int64))
        y = torch.from_numpy(np.stack([self.d[i + 1:i + 1 + self.ctx] for i in ix]).astype(np.int64))
        return x.to(self.aygit), y.to(self.aygit)
