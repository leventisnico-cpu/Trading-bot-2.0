"""Checks on the practice futures book with made-up prices."""

import importlib.util
import io
import json
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_paper import book
from quant_paper.markets import MARKETS, next_month

DAYS = pd.bdate_range("2025-06-02", "2027-06-30")


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(5)
    out = {}
    for m in MARKETS.values():
        path = 100 + rng.normal(0.01, 0.5, len(DAYS)).cumsum()
        out[m.front] = pd.Series(path, index=DAYS)
        contract = m.held(date(2026, 11, 1))
        for step in range(30):
            out[m.symbol(contract)] = pd.Series(path + 0.1 * step, index=DAYS)
            contract = next_month(contract)
    return out


def until(prices, day):
    return {s: p[p.index <= pd.Timestamp(day)] for s, p in prices.items()}


def test_contract_calendar():
    bond, oil, gold = MARKETS["US10"], MARKETS["CRUDE"], MARKETS["GOLD"]
    assert bond.held(date(2027, 2, 21)) == 202703 and bond.held(date(2027, 2, 22)) == 202706
    assert oil.held(date(2027, 2, 3)) == 202703 and oil.held(date(2027, 2, 4)) == 202706
    assert gold.held(date(2026, 12, 28)) == 202702 and gold.later(202702) == 202802
    assert MARKETS["EUR"].later(202612) == 202703
    assert oil.symbol(202706) == "CLM27.NYM"


def test_decision_ignores_later_prices(prices):
    day = pd.Timestamp("2026-12-24")
    size, _ = book.decide(prices, day)
    pd.testing.assert_series_equal(size, book.decide(until(prices, day), day)[0])
    assert (size != 0).any()


def test_sizing_matches_the_research_code():
    path = Path(__file__).parents[1] / "research" / "quant_futures" / "backtest.py"
    spec = importlib.util.spec_from_file_location("quant_futures_backtest", path)
    research = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(research)
    change = pd.DataFrame(np.random.default_rng(3).normal(0, 500, (400, 3)), index=DAYS[:400], columns=list("ABC"))
    held = research.contracts(change, whole=False)
    month_end = change.index[change.index < pd.Timestamp("2026-10-01")][-1]
    seen = change.loc[:month_end]
    ours = book.scaled(research.trend_signal(seen).iloc[-1], seen)
    after = held.index.get_loc(month_end) + 2
    pd.testing.assert_series_equal(ours, held.iloc[after], check_names=False)


def test_one_long_run_equals_many_short_ones(prices, tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    book.run(tmp_path / "a", until(prices, "2027-06-15"))
    for day in ("2026-12-28", "2027-01-05", "2027-01-05", "2027-03-31", "2027-06-15"):
        book.run(tmp_path / "b", until(prices, day))
    for name in ("days.csv", "trades.csv", "state.json"):
        assert (tmp_path / "a" / name).read_text() == (tmp_path / "b" / name).read_text()


def test_profit_equals_cash_from_trades(prices, tmp_path):
    book.run(tmp_path, until(prices, "2027-06-15"))
    state = json.loads((tmp_path / "state.json").read_text())
    trades = pd.read_csv(tmp_path / "trades.csv")
    assert trades["day"].min() == "2026-12-28"
    cash = 0.0
    for t in trades.itertuples():
        m = MARKETS[t.market]
        cash -= t.n * t.price * m.point + abs(t.n) * m.cost
    value = sum(p["n"] * p["mark"] * MARKETS[k].point for k, p in state["positions"].items())
    assert state["profit"] == pytest.approx(cash + value)
    for k, p in state["positions"].items():
        assert p["contract"] == MARKETS[k].held(date(2027, 6, 15))


def test_missing_close_waits_for_the_next_one(prices):
    m = MARKETS["GOLD"]
    symbol = m.symbol(m.held(date(2026, 12, 28)))
    short = dict(prices)
    short[symbol] = prices[symbol].drop(pd.Timestamp("2026-12-28"))
    state = book.new_state()
    state["last_day"] = "2026-12-24"
    state["targets"] = {"GOLD": 3}
    book.step(state, short, pd.Timestamp("2026-12-28"), pd.Timestamp("2026-12-25"))
    assert "GOLD" not in state["positions"] and state["targets"] == {"GOLD": 3}
    book.step(state, short, pd.Timestamp("2026-12-29"), pd.Timestamp("2026-12-28"))
    assert state["positions"]["GOLD"]["n"] == 3 and not state["targets"]


def test_a_deep_fall_closes_the_book(prices):
    state = book.new_state()
    state |= {"last_day": "2026-12-28", "peak": 0.0, "profit": -210_000.0}
    m = MARKETS["GOLD"]
    contract = m.held(date(2026, 12, 29))
    state["positions"] = {"GOLD": {"n": 1, "contract": contract, "mark": float(prices[m.symbol(contract)].loc["2026-12-28"])}}
    book.step(state, prices, pd.Timestamp("2026-12-29"), pd.Timestamp("2026-12-28"))
    assert state["stopped"]
    book.step(state, prices, pd.Timestamp("2026-12-30"), pd.Timestamp("2026-12-29"))
    assert state["positions"] == {}


def test_a_day_is_not_finished_during_its_own_evening_session(monkeypatch):
    stamps = [datetime(2026, 12, 24, 5, tzinfo=UTC), datetime(2026, 12, 28, 5, tzinfo=UTC)]
    chart = {
        "timestamp": [int(s.timestamp()) for s in stamps],
        "indicators": {"quote": [{"close": [1.0, 2.0]}]},
    }
    reply = json.dumps({"chart": {"result": [chart]}}).encode()
    monkeypatch.setattr(book.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(reply))

    evening = book.fetch("X", datetime(2026, 12, 28, 23, 30, tzinfo=UTC))  # 18:30 New York
    next_day = book.fetch("X", datetime(2026, 12, 29, 5, 30, tzinfo=UTC))  # 00:30 New York

    assert list(evening) == [1.0]
    assert list(next_day) == [1.0, 2.0]
