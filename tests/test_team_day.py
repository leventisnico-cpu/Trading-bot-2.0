"""team/day.py: no look-ahead, shorts pay the right way, nothing held overnight, limits kept."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "team"))
import day  # noqa: E402
import day_live  # noqa: E402

START = pd.Timestamp("2025-06-25", tz="UTC")
MIN = pd.Timedelta(minutes=1)


@pytest.fixture(scope="module")
def prices():
    rng, one, five = np.random.default_rng(3), {}, {}
    every = pd.date_range("2025-06-01", "2025-07-08", freq="min", tz="UTC", inclusive="left")
    for m in day.MARKETS:
        idx = every
        if m == "SPY":
            minute = day.clock(m, every)[1]
            idx = every[(minute >= 570) & (minute < 960) & (every.dayofweek < 5)]
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0006, len(idx))))
        o = np.r_[100, c[:-1]]
        b = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0002, "low": np.minimum(o, c) * 0.9998, "close": c, "volume": 1.0}, idx)
        one[m] = b
        five[m] = b.resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    return five, one


@pytest.fixture(scope="module")
def full(prices):
    return day.run(*prices, day.FULL, START, 100_000.0)


def test_both_directions_are_traded(full):
    assert len(full["trades"]) > 10 and {x["side"] for x in full["trades"]} == {1, -1}


@pytest.mark.parametrize("cut", ["2025-07-01 15:10", "2025-07-02 03:20", "2025-07-03 13:35"])
def test_later_prices_never_change_earlier_trades(prices, full, cut):
    cut = pd.Timestamp(cut, tz="UTC")
    five, one = ({m: b[b.index < cut] for m, b in x.items()} for x in prices)
    got = day.run(five, one, day.FULL, START, 100_000.0)
    assert got["trades"] == [x for x in full["trades"] if x["closed"] < cut]
    for m, p in got["plan"].items():
        cols = ["score", "want", *day.VOTERS]
        pd.testing.assert_frame_equal(p[cols], full["plan"][m].loc[p.index, cols])


def test_no_trade_lives_past_its_day_or_starts_outside_hours(full):
    for x in full["trades"]:
        t = pd.DatetimeIndex([x["opened"], x["closed"]])
        assert day.clock(x["market"], t)[0].nunique() == 1
        assert day.windows(x["market"], t[:1])[0][0]


def flat(price, n=600):
    idx = pd.date_range("2025-06-02 01:00", periods=n, freq="min", tz="UTC")
    p = np.broadcast_to(price, n).astype(float)
    return pd.DataFrame({"open": p, "high": p, "low": p, "close": p}, idx)


def orders(b, want):
    d = pd.DataFrame({"score": 0.0, "want": 0.0, "hour": 0.01, "open_ok": 1.0, "must_close": 0.0, "news": 0.0, "count": 4.0}, b.index[::5])
    for i, w in want.items():
        d.iloc[i:, :2] = w
    return {"BTC-USD": d}


def test_a_short_earns_when_the_price_falls_and_pays_both_costs():
    p = np.r_[np.full(300, 100.0), np.full(300, 99.0)]
    b = flat(p)
    got = day.trade(orders(b, {10: -1.0, 80: 0.0}), {"BTC-USD": b}, b.index[0], 100_000.0, day.FULL)
    x, = got["trades"]
    assert x["side"] == -1 and x["qty"] == 250 and x["opened"] == b.index[50]     # 0.25% risk at a 1% stop is 25% of the account
    assert x["pnl"] == pytest.approx(250 * 1.0 - 0.0005 * 250 * (100 + 99))
    assert got["equity"] == pytest.approx(100_000 + x["pnl"])


def test_a_stop_costs_a_quarter_percent_and_a_gap_costs_more():
    for after, exit_price in ((None, 101.0), (103.0, 103.0)):
        b = flat(100.0)
        if after:
            b.iloc[100:] = after
        else:
            b.iloc[100, b.columns.get_loc("high")] = 101.5
        got = day.trade(orders(b, {10: -1.0}), {"BTC-USD": b}, b.index[0], 100_000.0, day.FULL)
        x = got["trades"][0]
        assert x["exit"] == pytest.approx(exit_price) and x["gross"] == pytest.approx(-250 * (exit_price - 100))
        assert all(y["opened"] >= x["closed"] + day.REST for y in got["trades"][1:])


def test_no_new_trade_after_a_one_percent_day():
    b = flat(np.r_[np.full(100, 100.0), np.full(500, 106.0)])                     # one gap through the stop: -1.5%
    got = day.trade(orders(b, {10: -1.0}), {"BTC-USD": b}, b.index[0], 100_000.0, day.FULL)
    assert len(got["trades"]) == 1 and not got["held"]
    assert any("1% loss" in x[3] for x in got["notes"])


def test_a_hold_stops_new_trades_only(prices, full):
    x = [t for t in full["trades"] if t["market"] == "BTC-USD"][3]
    hold = {"BTC-USD": [(x["opened"], x["opened"] + 4 * MIN)]}
    got = day.run(*prices, day.FULL, START, 100_000.0, hold)
    assert x["opened"] not in [t["opened"] for t in got["trades"] if t["market"] == "BTC-USD"]


def test_feed_is_built_from_the_records(full):
    lines = day_live.feed(full, START)
    assert sum(x["kind"] == "order" for x in lines) == len(full["trades"]) + len(full["held"])
    assert sum(x["kind"] == "fill" for x in lines) == len(full["trades"])
    assert all(len(x["text"]) < 200 for x in lines) and lines == sorted(lines, key=lambda x: x["ts"])


def test_a_short_stock_day_ends_early():
    t = pd.DatetimeIndex(["2026-12-24 12:30", "2026-12-24 12:55", "2026-12-23 12:55"]).tz_localize("America/New_York").tz_convert("UTC")
    assert day.windows("SPY", t)[0].tolist() == [False, False, True] and day.windows("SPY", t)[1].tolist() == [False, True, False]


def test_a_dropped_market_is_closed_and_never_traded_again(prices, full):
    x = [t for t in full["trades"] if t["market"] == "BTC-USD" and t["closed"] - t["opened"] > 3 * MIN][2]
    end = x["opened"] + 2 * MIN
    got = day.run(*prices, day.FULL, START, 100_000.0, ends={"BTC-USD": end})
    last = [t for t in got["trades"] if t["market"] == "BTC-USD"][-1]
    assert last["opened"] == x["opened"] and last["closed"] == end and "no longer" in last["why_out"]
    assert "BTC-USD" not in got["held"] and any(t["market"] == "SPY" and t["opened"] > end for t in got["trades"])
