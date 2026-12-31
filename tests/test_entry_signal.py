"""The gap signals may only use what was known at the open."""

import numpy as np
import pandas as pd
import pytest

from research.entry_signal.daily import EARLY, LAST, OPEN, lines
from research.entry_signal.monte_carlo import paths, summary
from research.entry_signal.run import fade, left_over
from research.entry_signal.spy_run import surprise


@pytest.fixture
def nights():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2020-01-01", periods=260)
    spy = pd.Series(rng.normal(0, 0.005, 260), days)
    funds = pd.DataFrame({f: spy + rng.normal(0, 0.004, 260) for f in ("F1", "F2")})
    stocks = pd.DataFrame(
        {f"S{i}": funds["F1"] * 1.2 + rng.normal(0, 0.002, 260) for i in range(4)}
    )
    return stocks, spy, funds


def test_gap_explained_by_industry_is_removed(nights):
    stocks, spy, funds = nights
    assert left_over(stocks, spy, funds)["S0"].std() < 0.5 * (stocks["S0"] - spy).std()


def test_later_days_change_nothing(nights):
    stocks, spy, funds = nights
    full, cut = (
        left_over(stocks, spy, funds),
        left_over(*(x.iloc[:220] for x in nights)),
    )
    pd.testing.assert_frame_equal(full.iloc[:220], cut)
    a, b = surprise(funds["F1"], spy, 150), surprise(funds["F1"][:220], spy[:220], 150)
    pd.testing.assert_series_equal(a.iloc[:220], b)


def test_fade_goes_against_the_gap():
    gap = pd.DataFrame({"S": np.tile([0.01, -0.01], 40)})
    gap.iloc[-1] = 0.05
    assert fade(gap, gap.notna())["S"].iloc[-1] == -1


def test_daily_line_compares_the_same_trades():
    day = pd.DatetimeIndex(["2027-01-04"])
    px = {
        OPEN: pd.DataFrame({"A": 100.0, "B": 50.0, "SPY": 500.0}, day),
        EARLY: pd.DataFrame({"A": 99.0, "B": np.nan, "SPY": 500.0}, day),
        LAST: pd.DataFrame({"A": 98.0, "B": 40.0, "SPY": 500.0}, day),
    }
    row = lines(pd.DataFrame({"A": -1.0, "B": -1.0}, day), px).iloc[0]
    assert row["trades"] == 1
    assert row["bp_open"] == pytest.approx(200)
    assert row["bp_0935"] == pytest.approx(101.01)


def test_monte_carlo_knows_an_edge_from_none():
    r = pd.Series(np.tile([0.01, -0.01], 100))
    none, edge = summary(r), summary(r + 0.002)
    assert none["+10% before -8%"] < edge["+10% before -8%"]
    assert paths(np.array([0.01]), 5, runs=3)[:, -1] == pytest.approx([0.05] * 3)
