"""Komut satırı: python -m app.dilmodeli <komut> ...

  tokenizer  Derlemden morfeme duyarlı (veya düz) BPE tokenizer'ı eğitir.
  egit       Ön eğitim yapar, model dosyasını kaydeder.
  uret       Kayıtlı modelden metin üretir.
  sft        Ek görevlerinde denetimli ince ayar (GRPO'dan önce biçimi öğretir).
  grpo       Doğrulanabilir Türkçe ek görevleriyle GRPO çalıştırır.
  karsilastir  Morfeme duyarlı ve düz BPE'nin token verimliliğini ölçer.

Tüm veri ve model yerelde işlenir; ücretli bir API çağrılmaz.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _metinleri_oku(yollar: list[str]) -> list[str]:
    return [Path(y).read_text(encoding="utf-8") for y in yollar]


def _tokenizer(a):
    from .tokenizer import MorfBPE

    t = MorfBPE(morfolojik=not a.duz).egit(_metinleri_oku(a.girdi), hedef_boyut=a.boyut)
    t.kaydet(a.cikti)
    print(f"tokenizer: {t.boyut} sözcük, birleştirme {len(t.birlestirmeler)}, yol {a.cikti}")


def _egit(a):
    from .egitim import egit, kaydet, veri_hazirla, butce_token, perplexity
    from .model import Ayarlar, TurkceDilModeli
    from .tokenizer import MorfBPE

    tok = MorfBPE.yukle(a.tok)
    metinler = _metinleri_oku(a.metin)
    veri = veri_hazirla(metinler, tok)
    ayar = Ayarlar(sozluk=tok.boyut, baglam=a.baglam, katman=a.katman, boyut=a.boyut,
                   sorgu_basi=a.sorgu_basi, kv_basi=a.kv_basi)
    model = TurkceDilModeli(ayar)
    n = ayar.parametre_tahmini()
    print(f"parametre ~{n:,}  veri {len(veri):,} token  (Chinchilla bütçesi ~{butce_token(n):,})")
    egit(model, veri, adim=a.adim, batch=a.batch, lr_muon=a.lr_muon, lr_adam=a.lr_adam, tohum=a.tohum)
    print(f"derlem perplexity: {perplexity(model, veri):.2f}")
    kaydet(model, a.cikti)
    print(f"kaydedildi: {a.cikti}")


def _uret(a):
    import torch

    from .egitim import yukle
    from .tokenizer import MorfBPE

    tok = MorfBPE.yukle(a.tok)
    model = yukle(a.model)
    ids = torch.tensor([tok.kodla(a.istem)], dtype=torch.long)
    cikti = model.uret(ids, en_fazla_yeni=a.uzunluk, sicaklik=a.sicaklik, top_p=a.top_p,
                       durdur_id=tok.ozel["<|eos|>"])
    print(tok.coz(cikti[0].tolist()))


def _sft(a):
    from .egitim import kaydet, yukle
    from .gorev import EGITIM_KOKLERI_GENIS as EGITIM_KOKLERI, TEST_KOKLERI_GENIS as TEST_KOKLERI, gorev_listesi
    from .hizalama import dogruluk, sft_egit, sft_ornekleri
    from .tokenizer import MorfBPE

    tok = MorfBPE.yukle(a.tok)
    model = yukle(a.model)
    test = gorev_listesi(TEST_KOKLERI)
    print(f"test (görülmemiş kökler) doğruluğu, önce: {dogruluk(model, tok, test):.3f}")
    ornekler = sft_ornekleri(tok, gorev_listesi(EGITIM_KOKLERI), model.ayar.baglam)
    gecmis = sft_egit(model, ornekler, tok, adim=a.adim, batch=a.batch, lr=a.lr)
    print(f"sft: kayıp {gecmis[0]:.3f} -> {gecmis[-1]:.3f}")
    print(f"test (görülmemiş kökler) doğruluğu, sonra: {dogruluk(model, tok, test):.3f}")
    kaydet(model, a.cikti)
    print(f"kaydedildi: {a.cikti}")


def _grpo(a):
    import torch

    from .egitim import yukle
    from .gorev import EGITIM_KOKLERI_GENIS as EGITIM_KOKLERI, TEST_KOKLERI_GENIS as TEST_KOKLERI, gorev_listesi
    from .hizalama import dogruluk, grpo_adimi
    from .tokenizer import MorfBPE

    tok = MorfBPE.yukle(a.tok)
    model = yukle(a.model)
    referans = yukle(a.model)
    referans.eval()
    for p in referans.parameters():
        p.requires_grad_(False)
    gorevler = gorev_listesi(EGITIM_KOKLERI)
    test = gorev_listesi(TEST_KOKLERI)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr)
    for adim in range(a.adim):
        s = grpo_adimi(model, referans, tok, gorevler, opt, G=a.grup)
        print(f"adım {adim + 1}: ortalama ödül {s['ortalama_odul']:.3f}  güncellenen {s['guncellenen_gorev']}")
    from .egitim import kaydet

    print(f"test (görülmemiş kökler) doğruluğu, sonra: {dogruluk(model, tok, test):.3f}")
    kaydet(model, a.cikti)
    print(f"kaydedildi: {a.cikti}")


def _karsilastir(a):
    from .tokenizer import MorfBPE

    metinler = _metinleri_oku(a.girdi)
    for morfolojik in (False, True):
        t = MorfBPE(morfolojik=morfolojik).egit(metinler, hedef_boyut=a.boyut)
        ad = "morfeme duyarlı" if morfolojik else "düz BPE   "
        print(f"{ad}  sözcük {t.boyut}  kelime başına token {t.dogurganlik(metinler):.3f}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dilmodeli")
    alt = p.add_subparsers(dest="komut", required=True)

    t = alt.add_parser("tokenizer")
    t.add_argument("--girdi", nargs="+", required=True)
    t.add_argument("--cikti", default="veri/tokenizer.json")
    t.add_argument("--boyut", type=int, default=4096)
    t.add_argument("--duz", action="store_true", help="morfem sınırı kullanma (karşılaştırma için)")
    t.set_defaults(fn=_tokenizer)

    e = alt.add_parser("egit")
    e.add_argument("--metin", nargs="+", required=True)
    e.add_argument("--tok", default="veri/tokenizer.json")
    e.add_argument("--cikti", default="veri/model.pt")
    e.add_argument("--adim", type=int, default=500)
    e.add_argument("--batch", type=int, default=16)
    e.add_argument("--baglam", type=int, default=256)
    e.add_argument("--katman", type=int, default=4)
    e.add_argument("--boyut", type=int, default=256)
    e.add_argument("--sorgu-basi", type=int, default=8)
    e.add_argument("--kv-basi", type=int, default=2)
    e.add_argument("--lr-muon", type=float, default=0.02)
    e.add_argument("--lr-adam", type=float, default=1e-3)
    e.add_argument("--tohum", type=int, default=0)
    e.set_defaults(fn=_egit)

    u = alt.add_parser("uret")
    u.add_argument("istem")
    u.add_argument("--model", default="veri/model.pt")
    u.add_argument("--tok", default="veri/tokenizer.json")
    u.add_argument("--uzunluk", type=int, default=80)
    u.add_argument("--sicaklik", type=float, default=0.8)
    u.add_argument("--top-p", type=float, default=0.9)
    u.set_defaults(fn=_uret)

    f = alt.add_parser("sft")
    f.add_argument("--model", default="veri/model.pt")
    f.add_argument("--tok", default="veri/tokenizer.json")
    f.add_argument("--cikti", default="veri/model_sft.pt")
    f.add_argument("--adim", type=int, default=300)
    f.add_argument("--batch", type=int, default=16)
    f.add_argument("--lr", type=float, default=3e-3)
    f.set_defaults(fn=_sft)

    g = alt.add_parser("grpo")
    g.add_argument("--model", default="veri/model.pt")
    g.add_argument("--tok", default="veri/tokenizer.json")
    g.add_argument("--cikti", default="veri/model_grpo.pt")
    g.add_argument("--adim", type=int, default=20)
    g.add_argument("--grup", type=int, default=8)
    g.add_argument("--lr", type=float, default=1e-4)
    g.set_defaults(fn=_grpo)

    k = alt.add_parser("karsilastir")
    k.add_argument("--girdi", nargs="+", required=True)
    k.add_argument("--boyut", type=int, default=4096)
    k.set_defaults(fn=_karsilastir)

    a = p.parse_args(argv)
    a.fn(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
