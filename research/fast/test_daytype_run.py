import numpy as np
import pandas as pd
from daytype_run import frame


def test_kinds_of_day_use_nothing_after_the_open():
    r = np.random.default_rng(1)
    n = 400
    c = 100 * np.exp(r.normal(0, 0.01, n).cumsum())
    o = np.r_[100, c[:-1]] * (1 + r.normal(0, 0.004, n))
    h, l = np.maximum(o, c) * 1.003, np.minimum(o, c) * 0.997
    idx = pd.bdate_range("2010-01-04", periods=n)
    k = 350
    a = frame(o, h, l, c, idx)
    h2, l2, c2, o2 = h.copy(), l.copy(), c.copy(), o.copy()
    h2[k:] *= 3; l2[k:] /= 3; c2[k:] *= 2; o2[k + 1:] *= 5
    pd.testing.assert_frame_equal(a[: k + 1], frame(o2, h2, l2, c2, idx)[: k + 1])
    assert a.D1.iloc[-1] in (0, 1) and a.D3.dtype == bool


def test_fed_jobs_and_prices_are_news_days():
    idx = pd.to_datetime(["2010-01-27", "2010-02-05", "2010-02-19", "2010-02-12"])
    one = np.ones(4)
    assert frame(one, one, one, one, idx).D3.tolist() == [False, False, False, True]
