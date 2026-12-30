import numpy as np
from second_run import signals
from test_copy_run import fake


def test_no_peeking():
    a, last = fake(60)
    a[:4, 1::3] *= 1.004  # some gaps
    a[:4, 2::5] *= 0.995
    b = a.copy()
    b[:, 40, 40:] *= 1.3
    b[:, 41:] *= 1.5
    s, u = signals(a, last), signals(b, last)
    for k in s:
        assert (s[k][:40] == u[k][:40]).all() and (s[k][40, :40] == u[k][40, :40]).all(), k
        assert (s[k] > 0).any() and (s[k] < 0).any(), k


def test_f1_against_gap_and_f3_f4_directions():
    a, last = fake(60)
    a[:4, 30] *= 1.01
    s = signals(a, last)
    assert (s["F1"][30] == -1).all() and s["F2"][30, 0] == -1
    c, o = a[3], a[0][:, :1]
    first = (s["F4"][:, 1:] != 0) & (s["F4"][:, :-1] == 0)
    d, k = np.nonzero(first)
    assert (np.sign(c - o)[d, k + 1] == -s["F4"][d, k + 1]).all()
