import numpy as np
import pandas as pd
from index_run import s1, usual


def test_usual_skips_missing_slots():
    x = np.arange(20.0)[:, None].repeat(2, 1)
    x[15, 1] = np.nan
    u = usual(x)
    assert u[14, 0] == x[:14, 0].mean() and u[16, 1] == np.mean([*range(1, 15)]) and np.isnan(u[13, 0])


def test_later_prices_do_not_change_earlier_days():
    rng = np.random.default_rng(1)
    c = 100 * np.exp(rng.normal(0, 3e-3, (60, 13)).cumsum(1))
    o = np.c_[np.full(60, 100.0), c[:, :-1]]
    a, days, last = np.array([o, np.maximum(o, c), np.minimum(o, c), c, np.ones_like(c)]), list(pd.bdate_range("2020-01-01", periods=60)), np.full(60, 12)
    b = a.copy()
    b[:, 40:] *= 1.2
    x, y = s1(a, days, last)[0], s1(b, days, last)[0]
    assert np.allclose(x.g[:25], y.g[:25]) and (x.g[:25] != 0).any()
