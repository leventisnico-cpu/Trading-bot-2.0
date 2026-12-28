"""Checks on research/quant/backtest.py with made-up prices."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location(
    "quant_backtest", Path(__file__).parents[1] / "research" / "quant" / "backtest.py"
)
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)


def prices(n=700, seed=1):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2003-01-01", periods=n)
    return pd.DataFrame({s: 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))) for s in ("EUR", "SPY", "GLD")}, index=days)


def test_trend_weights_do_not_use_later_prices():
    px = prices()
    cut = 600
    changed = px.copy()
    changed.iloc[cut:] *= np.linspace(1, 3, len(px) - cut)[:, None]
    a, b = bt.trend_weights(px), bt.trend_weights(changed)
    # Weights through cut + 1 were decided on closes before `cut`.
    pd.testing.assert_frame_equal(a.iloc[: cut + 1], b.iloc[: cut + 1])
    assert not a.iloc[cut + 1 :].equals(b.iloc[cut + 1 :])


def test_trend_book_is_near_its_target_and_cap():
    w = bt.trend_weights(prices())
    assert w.abs().sum(axis=1).max() <= bt.MAX_GROSS + 1e-9
    assert w.abs().sum(axis=1).max() > 0


def bar(days, close, low, high):
    return pd.DataFrame({"open": close, "high": high, "low": low, "close": close}, index=days, dtype=float)


def test_dip_holds_only_the_day_after_a_weak_close():
    days = pd.bdate_range("2004-01-01", periods=80)
    close = np.where(np.arange(80) % 2, 101.0, 100.0)
    low, high = close - 1, close + 1
    low[70] = close[70]  # closes on its low
    r = bt.dip_returns({"SPY": bar(days, close, low, high)}, days)["SPY"]
    assert set(np.flatnonzero(r.to_numpy())) == {71, 72}  # profit day, then the sale cost
    assert r.iloc[71] > 0 > r.iloc[72]


def test_funded_simulation_outcomes():
    days = pd.bdate_range("2005-01-03", periods=1200)
    up = bt.funded(pd.Series(0.001, index=days))
    assert up["pass %"] == 100 and up["survive 12m %"] == 100
    down = bt.funded(pd.Series(-0.001, index=days))
    assert down["breach %"] == 100
    crash = pd.Series(0.0, index=days)
    crash.iloc[5] = -0.06
    assert bt.funded(crash)["breach %"] > 0
