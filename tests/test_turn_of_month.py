"""Checks on research/turn_of_month/backtest.py with made-up prices."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location(
    "turn_of_month_backtest", Path(__file__).parents[1] / "research" / "turn_of_month" / "backtest.py"
)
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)

DAYS = pd.bdate_range("2004-01-01", "2005-03-16")


def test_holds_last_day_and_first_three():
    hold = bt.turn_days(DAYS)
    june = hold.loc["2004-06"]
    assert list(june[june].index.day) == [1, 2, 3, 30]
    assert not hold.iloc[-1]  # the data stops mid-month


def test_size_is_set_before_entry_and_kept():
    close = pd.Series(100 * np.exp(np.random.default_rng(2).normal(0, 0.01, len(DAYS)).cumsum()), index=DAYS)
    hold = bt.turn_days(DAYS)
    w = bt.weights(close, hold)
    spell = w.loc["2004-06-30":"2004-07-05"]
    assert spell.iloc[:4].nunique() == 1 and spell.iloc[0] > 0
    later = close.copy()
    later.loc["2004-06-30":] *= 1.5
    assert bt.weights(later, hold).loc["2004-06-30"] == w.loc["2004-06-30"]
    assert (w[~hold] == 0).all()
