import numpy as np
from copy_run import breakout, daily, signals

def fake(n=40, seed=0):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(rng.normal(0, 1e-3, (n, 78)).cumsum(1)); o = np.c_[np.full(n, 100.), c[:, :-1]]
    return np.array([o, np.maximum(o, c), np.minimum(o, c), c, np.ones_like(c)]), np.full(n, 77)

def test_breakout_one_trade_and_stop():
    a, last = fake(1); a[0][:] = 100; a[3][:] = 100; a[3][0, 5:9] = 102; a[3][0, 9:12] = 99; a[3][0, 12:] = 103
    w = breakout(a, last, np.array([1.]), np.array([0.]), np.array([True]))
    assert w[0, 4] == 0 and (w[0, 5:9] == 1).all() and (w[0, 9:] == 0).all()

def test_no_peeking():
    a, last = fake(); b = a.copy()
    b[:, 25, 40:] *= 1.3; b[:, 26:] *= 1.5
    assert np.allclose(daily(a, last)[1][15:26], daily(b, last)[1][15:26])
    s, u = signals(a, last), signals(b, last)
    for k in s:
        assert (s[k][:25] == u[k][:25]).all() and (s[k][25, :40] == u[k][25, :40]).all(), k
    assert all((s[k] != 0).any() for k in s)
