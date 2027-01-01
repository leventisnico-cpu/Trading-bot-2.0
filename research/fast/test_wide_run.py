import numpy as np
import pandas as pd
from wide_run import signals


def test_no_signal_changes_when_later_bars_change():
    r = np.random.default_rng(2)
    D, n, d0 = 330, 78, 320
    c = 100 * np.exp(r.normal(-1e-5, 0.0012, D * n).cumsum()).reshape(D, n)
    o = np.r_[100, c.ravel()[:-1]].reshape(D, n) * (1 + r.normal(0, 2e-4, (D, n)))
    k = np.repeat(r.normal(1, 0.01, D).cumprod(), n).reshape(D, n)
    o, c = o * k, c * k
    o[1:, 0] = c[:-1, -1] * r.normal(1, 0.012, D - 1)
    a = np.stack([o, np.maximum(o, c) * 1.0004, np.minimum(o, c) * 0.9996, c, r.uniform(1, 9, (D, n))])
    last, idx = np.full(D, n - 1), pd.bdate_range("2010-01-04", periods=D)
    base, _ = signals(a, last, idx)
    assert len(base) == 35
    fired = {k for k, w in base.items() if w.any()}
    assert len(fired) >= 34, set(base) - fired
    for k0 in (0, 5, 30, 60, 71):
        b = a.copy()
        b[:, d0, k0 + 1:] *= np.linspace(1.01, 1.2, n - k0 - 1)
        b[:, d0 + 1:] *= 0.7
        new, _ = signals(b, last, idx)
        for k in base:
            assert (base[k][:d0] == new[k][:d0]).all() and (base[k][d0, : k0 + 1] == new[k][d0, : k0 + 1]).all(), (k, k0)
    assert all((base[k] <= 0).all() for k in base if k[0] == "K")
