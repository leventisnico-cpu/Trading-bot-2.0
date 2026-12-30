import numpy as np
from run import trades, _r3, usual, r1

def test_fill_next_open_and_flat_at_last():
    o = np.array([[10., 11, 12, 13, 14]])
    w = np.array([[1, 1, -1, -1, -1]])
    t = trades(w, o, np.array([4]))
    assert np.allclose(t, [[0, 1, 13 / 11 - 1], [0, -1, -(14 / 13 - 1)]])

def test_usual_excludes_today():
    x = np.arange(20.)[:, None]
    assert np.isnan(usual(x)[13, 0]) and usual(x)[14, 0] == x[:14].mean()

def test_r3_target():
    c = np.full((1, 200), 100.); c[0, 55:] = 99.4
    z = np.zeros((1, 200)); z[0, 50] = 5; mv = np.full((1, 200), 1.)
    w = _r3(c, z, mv, np.array([199]))
    assert w[0, 49] == 0 and w[0, 50] == -1 and w[0, 54] == -1 and w[0, 55] == 0

def test_no_peeking():
    rng = np.random.default_rng(0)
    c = 100 * np.exp(rng.normal(0, 1e-3, (30, 78)).cumsum(1)); o = np.c_[np.full(30, 100.), c[:, :-1]]
    a = np.array([o, np.maximum(o, c), np.minimum(o, c), c, np.ones_like(c)]); last = np.full(30, 77)
    t = r1(a, last, 5); b = a.copy(); b[:, 25:] *= 1.5
    t2 = r1(b, last, 5)
    assert np.allclose(t[t[:, 0] < 25], t2[t2[:, 0] < 25])
