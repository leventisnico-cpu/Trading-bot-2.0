"""Checks on research/quant_futures/backtest.py with made-up prices."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location(
    "quant_futures_backtest", Path(__file__).parents[1] / "research" / "quant_futures" / "backtest.py"
)
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)


def changes(n=700):
    days = pd.bdate_range("2003-01-01", periods=n)
    return pd.DataFrame(np.random.default_rng(3).normal(0, 500, (n, 3)), index=days, columns=["A", "B", "C"])


def test_positions_do_not_use_later_prices():
    a = changes()
    b = a.copy()
    b.iloc[600:] += 2000
    pd.testing.assert_frame_equal(bt.contracts(a).iloc[:601], bt.contracts(b).iloc[:601])
    assert not bt.contracts(a).equals(bt.contracts(b))


def test_contracts_are_whole_and_book_is_near_target_risk():
    c = changes()
    n = bt.contracts(c)
    assert (n == n.round()).all().all()
    vol = (bt.contracts(c, whole=False) * c).sum(axis=1).iloc[320:].std() * np.sqrt(252) / bt.CAPITAL
    assert 0.07 < vol < 0.13


def test_profit_charges_trades_and_rolls():
    c = changes()
    none = pd.DataFrame(False, index=c.index, columns=c.columns)
    one = none.copy()
    one.iloc[500] = True
    cost = pd.DataFrame(5.0, index=c.index, columns=c.columns)
    n = bt.contracts(c)
    free = bt.profit(c, none, cost * 0)
    pd.testing.assert_frame_equal(free, n * c)
    rolled = (bt.profit(c, none, cost) - bt.profit(c, one, cost)).sum()
    pd.testing.assert_series_equal(rolled, n.iloc[500].abs() * 10, check_names=False)
    paid = (free - bt.profit(c, none, cost)).sum()
    pd.testing.assert_series_equal(paid, n.diff().abs().sum() * 5)


def test_carry_is_positive_when_the_later_contract_is_cheaper():
    days = pd.bdate_range("2003-01-01", periods=400)
    price = 100 + np.random.default_rng(1).normal(0, 1, 400).cumsum()
    raw = pd.DataFrame({"PRICE": price, "PRICE_CONTRACT": 20050300, "CARRY": price - 1, "CARRY_CONTRACT": 20050600}, index=days)
    assert bt.carry(raw).iloc[-1] > 0
    # The same slope read off an earlier, dearer contract has the same sign.
    earlier = raw.assign(CARRY=price + 1, CARRY_CONTRACT=20041200)
    assert np.isclose(bt.carry(earlier).iloc[-1], bt.carry(raw).iloc[-1])
