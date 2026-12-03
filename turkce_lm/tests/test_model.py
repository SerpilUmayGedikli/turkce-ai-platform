import torch
from turkce_lm.model import Ayar, TurkceGPT
from turkce_lm.optim import optimizer_kur, ortogonallestir, wsd


def kucuk():
    return TurkceGPT(Ayar(vocab_size=300, bağlam=32, d_model=64, n_katman=2, n_kafa=4, n_kv_kafa=2))


def test_ileri_ve_kayip():
    m = kucuk()
    x = torch.randint(0, 300, (2, 32))
    logit, kayip = m(x, x)
    assert logit.shape == (2, 32, 300) and kayip.item() > 0


def test_egitim_kaybi_duser():
    torch.manual_seed(0)
    m = kucuk()
    muon, adam = optimizer_kur(m, 0.02, 3e-3)
    x = torch.randint(0, 300, (8, 32))
    k0 = m(x, x)[1].item()
    for _ in range(30):
        _, k = m(x, x); k.backward()
        muon.step(); adam.step(); muon.zero_grad(); adam.zero_grad()
    assert k.item() < k0 * 0.7


def test_ortogonal():
    G = torch.randn(64, 128)
    s = torch.linalg.svdvals(ortogonallestir(G))
    assert 0.3 < s.min() and s.max() < 1.5


def test_uret_ve_wsd():
    m = kucuk()
    out = m.uret(torch.tensor([[1, 2]]), 5)
    assert out.shape[1] == 7
    assert wsd(0, 1000) < wsd(500, 1000) and wsd(999, 1000) < 0.2
