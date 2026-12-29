"""research/new_markets: the simulator cannot see ahead, charges costs and drifts correctly."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "new_markets", Path(__file__).parent.parent / "research" / "new_markets" / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def market(opens, closes):
    idx = pd.date_range("2020-01-01", periods=len(opens))
    return pd.concat({"X": pd.DataFrame({"open": opens, "close": closes}, idx, dtype=float)}, axis=1)


def target(px, values):
    return pd.DataFrame({"X": values}, px.index, dtype=float)


def test_a_signal_misses_the_jump_that_caused_it():
    px = market([100, 100, 150, 150], [100, 150, 150, 165])
    r, _ = run.simulate(px, target(px, [0, 1, 1, 1]), 0)       # decided at the close of the jump
    assert r.tolist() == pytest.approx([0, 0, 0, 0.10])


def test_leaving_still_takes_the_overnight_gap():
    px = market([100, 100, 80], [100, 100, 40])
    r, _ = run.simulate(px, target(px, [1, 0, 0]), 0)
    assert r.iloc[-1] == pytest.approx(-0.20)


def test_costs_are_charged_on_what_is_traded():
    px = market([100] * 3, [100] * 3)
    r, _ = run.simulate(px, target(px, [0.5, 0, 0]), 0.01)
    assert r.tolist() == pytest.approx([0, -0.005, -0.005], abs=5e-5)


def test_small_drift_is_left_alone():
    px = market([100, 100, 110], [100, 110, 110])
    _, w = run.simulate(px, target(px, [0.5] * 3), 0.01)
    assert w.X.iloc[-1] == pytest.approx(0.55 / 1.05)


def test_judge_finds_no_edge_in_a_copy_of_the_market():
    rng = np.random.default_rng(1)
    m = pd.Series(rng.normal(0.001, 0.01, 2000), pd.date_range("2010-01-01", periods=2000))
    assert abs(run.judge(0.5 * m + rng.normal(0, 0.001, 2000), m, 252)["alpha_t"]) < 2.5


@pytest.fixture
def book(monkeypatch):
    import sys
    monkeypatch.syspath_prepend(str(Path(run.__file__).parent))
    import book as module
    yield module
    for name in ("book", "run"):
        sys.modules.pop(name, None)


def fresh(equities):
    return [{"day": "2026-12-%d" % (30 + i), "equity": e, "always_long_equity": e, "btc_pct": 2, "eth_pct": 2,
             "fall_from_peak_pct": round(100 * (1 - e / 100_000), 2)} for i, e in enumerate(equities)]


def test_practice_account_resumes_and_refuses_changed_history(book, tmp_path):
    book.update(tmp_path, fresh([100_000]))
    assert "2 days" in book.update(tmp_path, fresh([100_000, 99_900]))
    assert "2 days" in book.update(tmp_path, fresh([100_000, 99_900]))
    assert "STOPPED" in book.update(tmp_path, fresh([98_000, 99_900]))
    assert len((tmp_path / "days.csv").read_text().splitlines()) == 3


def test_practice_account_stops_at_ten_percent(book, tmp_path):
    book.update(tmp_path, fresh([89_000, 95_000]))
    assert len((tmp_path / "days.csv").read_text().splitlines()) == 2
    assert "limit is 10%" in book.update(tmp_path, fresh([89_000, 95_000]))


def test_practice_account_starts_in_cash(book):
    idx = pd.date_range("2026-12-27", periods=5)
    one = pd.DataFrame({"open": 100.0, "close": [100, 100, 100, 110, 110]}, idx)
    px = pd.concat({"BTC-USD": one, "ETH-USD": one}, axis=1)
    half = pd.DataFrame(0.5, idx, ["BTC-USD", "ETH-USD"])
    out = book.rows(px, half, half)
    assert [r["day"] for r in out] == ["2026-12-30", "2026-12-31"]
    assert out[0]["equity"] == pytest.approx(100_000 * 0.9990 * 1.05, rel=1e-4)
