"""Second opinion on our backtests from Goldman Sachs' open-source gs-quant.

pip install gs-quant==2.5.1 ; python3 research/gs_check/check.py crypto|credit

Signals are worked out again with gs_quant.timeseries, and trades, cash and daily values are kept by
gs_quant's PredefinedAssetEngine instead of our simulate(). No Goldman login: prices are ours.
Shared by both sides, so not checked: the prices themselves and, for credit, the targets.
"""

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from gs_quant import timeseries as ts
from gs_quant.backtests.core import ValuationFixingType
from gs_quant.backtests.data_sources import DataManager
from gs_quant.backtests.order import OrderAtMarket, OrderCost
from gs_quant.backtests.predefined_asset_engine import PredefinedAssetEngine
from gs_quant.backtests.strategy import Strategy
from gs_quant.backtests.triggers import OrdersGeneratorTrigger
from gs_quant.data import DataFrequency
from gs_quant.instrument import Cash, Security

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "new_markets"))
import run as ours  # noqa: E402

OPEN = dt.time(9, 30)


class Rebalance(OrdersGeneratorTrigger):
    """At each open, move to yesterday's target when more than a fifth away from it."""

    def __init__(self, assets, targets, opens, cost, start_value):
        super().__init__()
        self.assets, self.cost, self.start_value = assets, cost, start_value
        self.targets, self.opens = targets.shift(1), opens

    def get_trigger_times(self):
        return [OPEN]

    def generate_orders(self, state, backtest=None):
        day = pd.Timestamp(state.date())
        if not backtest.holdings:
            backtest.holdings[backtest.cash_asset] = self.start_value
        price = {n: self.opens.at[day, n] for n in self.assets}
        units = {n: backtest.holdings.get(a, 0.0) for n, a in self.assets.items()}
        cash = sum(v for k, v in backtest.holdings.items() if isinstance(k, Cash))
        equity = cash + sum(units[n] * price[n] for n in units if units[n])
        orders = []
        for n, a in self.assets.items():
            want, have = np.nan_to_num(self.targets.at[day, n]), units[n] * np.nan_to_num(price[n]) / equity
            if abs(want - have) > 0.2 * have or (want == 0 and have > 0):
                notional = (want - have) * equity
                orders.append(OrderAtMarket(a, notional / price[n], state, state, "rebalance"))
                orders.append(OrderCost("USD", -abs(notional) * self.cost, "cost", state))
        return orders


def asset(name):
    a = Security(ticker=name)
    a.name = name.replace("_", "-")   # the engine looks prices up by name, and cuts it at an underscore
    return a


def goldman(px, targets, cost, start_value=100_000.0):
    """Daily returns from Goldman's engine for the same prices and targets."""
    opens, closes = px.xs("open", axis=1, level=1), px.xs("close", axis=1, level=1).ffill()
    data, assets = DataManager(), {}
    for n in closes:
        assets[n] = asset(n)
        data.add_data_source(pd.Series(opens[n].values, opens.index + pd.Timedelta(hours=9, minutes=30)).dropna(),
                             DataFrequency.REAL_TIME, assets[n], ValuationFixingType.PRICE)
        daily = closes[n].dropna()
        data.add_data_source(pd.Series(daily.values, daily.index.date), DataFrequency.DAILY, assets[n],
                             ValuationFixingType.PRICE)
    trigger = Rebalance(assets, targets, opens, cost, start_value)
    days = [d.date() for d in px.index]
    result = PredefinedAssetEngine(data_mgr=data).run_backtest(
        Strategy(None, trigger), days[0], days[-1], states=days)
    level = result.performance
    level.index = pd.to_datetime(level.index)
    return level.pct_change().fillna(0.0)


def crypto_signal(close):
    signs = [(ts.returns(close.dropna(), n) > 0).astype(float).reindex(close.index).fillna(0) for n in (21, 63, 252)]
    up = sum(signs) / 3
    vol = ts.std(ts.returns(close.dropna(), 1), 60).reindex(close.index) * 365 ** 0.5
    seen = ts.returns(close.dropna(), 1).expanding().count().reindex(close.index)
    return up * (0.04 / vol).clip(upper=0.5).where(seen >= 252)


def crypto():
    px, signal, base = ours.crypto("2026-12-28")
    mine, _ = ours.simulate(px, signal * base, 0.002)
    close = px.xs("close", axis=1, level=1)
    again = pd.DataFrame({n: crypto_signal(close[n]) for n in close})
    return mine, goldman(px, again, 0.002), 365, list(ours.PERIODS["B"].values())


def credit():
    """Trial 40, first period only. Its later periods stay sealed."""
    spec = importlib.util.spec_from_file_location("lessons", Path(__file__).resolve().parents[1] / "lessons" / "run.py")
    lessons = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lessons)
    px, goal, _ = lessons.credit(lessons.PERIODS["first"][1])
    mine, _ = ours.simulate(px, goal, lessons.COST)
    return mine, goldman(px, goal, lessons.COST), 252, [lessons.PERIODS["first"]]


def describe(r, per_year):
    level = 100 * (1 + r).cumprod()
    return {"sharpe": r.mean() / r.std() * per_year ** 0.5,
            "yearly_pct": 100 * ((level.iloc[-1] / 100) ** (per_year / len(r)) - 1),
            "worst_fall_pct": -100 * ts.max_drawdown(level).iloc[-1]}


def main(which):
    mine, theirs, per_year, periods = {"crypto": crypto, "credit": credit}[which]()
    for start, end in periods:
        a, b = mine[start:end], theirs[start:end]
        print(which, start, end, "biggest daily gap %.4f%%" % (100 * (a - b).abs().max()))
        print("   ours   ", {k: round(float(v), 2) for k, v in describe(a, per_year).items()})
        print("   goldman", {k: round(float(v), 2) for k, v in describe(b, per_year).items()})


if __name__ == "__main__":
    main(sys.argv[1])
