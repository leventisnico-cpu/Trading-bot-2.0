"""team/: no look-ahead, costs charged, fired agents really gone, prices never rewritten."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "team"))
import store  # noqa: E402
import team  # noqa: E402

START = pd.Timestamp("2025-06-02", tz="UTC")


@pytest.fixture(scope="module")
def bars():
    rng, out = np.random.default_rng(1), {}
    hours = pd.date_range("2025-01-01", "2025-08-01", freq="h", tz="UTC", inclusive="left")
    ny = pd.date_range("2025-01-01 00:30", "2025-08-01", freq="h", tz="UTC").tz_convert("America/New_York")
    ny = ny[(ny.dayofweek < 5) & (ny.hour >= 9) & (ny.hour <= 15)].tz_convert("UTC")
    for m in team.MARKETS:
        idx = hours if m in team.COINS else ny
        c = 100 * np.exp(np.cumsum(rng.normal(0.0001, 0.005, len(idx))))
        o = np.r_[100, c[:-1]] * np.exp(rng.normal(0, 0.001, len(idx)))
        out[m] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * 0.999,
                               "close": c, "volume": rng.uniform(1, 2, len(idx))}, idx)
    return out


@pytest.mark.parametrize("version", [1, 2, 3])
def test_later_prices_never_change_earlier_trades(bars, version):
    seats = dict.fromkeys(team.AGENTS, version)
    full = team.run(bars, seats, START)
    assert len(full["fills"]) > 10
    for cut in (pd.Timestamp("2025-07-01 17:00", tz="UTC"), pd.Timestamp("2025-07-10 03:00", tz="UTC")):
        part = team.run({m: b[b.index < cut] for m, b in bars.items()}, seats, START)
        assert part["fills"] == [f for f in full["fills"] if f[0] < cut]
        for m, order in part["orders"].items():      # an open order is the next fill
            nxt = [f for f in full["fills"] if f[1] == m and f[0] >= cut][0]
            assert nxt[0] == bars[m].index[bars[m].index >= cut][0] and nxt[4] == order[1]


def test_nothing_is_traded_before_the_start(bars):
    got = team.run(bars, team.FULL, START)
    assert got["daily"].index[0] >= START and got["fills"][0][0] >= START


def test_profit_is_holding_times_move_less_cost():
    idx = pd.date_range("2025-01-01", periods=600, freq="h", tz="UTC")
    c = 100 + np.sin(np.arange(600))
    b = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, idx)
    pos, pnl, fills, _ = team.trade("BTC-USD", b, np.ones(600), np.full(600, 3), {**team.FULL, "alerts": 0, "planner": 0}, idx[500])
    assert [f[0] for f in fills] == [idx[500]]
    assert pnl.sum() == pytest.approx(team.CAP * (sum(c[501:] / c[500:-1] - 1) - 0.002))


def test_a_fired_voter_has_no_vote(bars):
    v = team.votes(bars, {**team.FULL, "scanner": 0})
    assert all((x["scanner"] == 0).all() and (x["research"] != 0).any() for x in v.values())


def test_no_new_trade_just_before_a_fed_decision(bars):
    got = team.run(bars, team.FULL, START)
    end = [team.bar_end(m, pd.DatetimeIndex([t])) for t, m, size, *_ in got["fills"] if size > 0]
    decided = pd.DatetimeIndex([f[0] for f in got["fills"] if f[2] > 0 and f[1] in team.COINS])
    assert end and not team.fed_window(decided).any()


def test_unfinished_hours_are_left_out():
    t = pd.DatetimeIndex(["2025-06-02 13:30", "2025-06-02 19:30", "2025-06-02 20:00"], tz="UTC")
    raw = {"timestamp": [int(x.timestamp()) for x in t], "indicators": {"quote": [{k: [1.0] * 3 for k in store.COLUMNS}]}}
    now = pd.Timestamp("2025-06-02 20:05", tz="UTC")
    assert list(store.finished("SPY", raw, now)) and len(store.finished("SPY", raw, now)) == 1
    assert len(store.finished("SPY", raw, now + pd.Timedelta(minutes=5))) == 2
