"""team/day.py: no look-ahead, shorts pay the right way, nothing held overnight, limits kept."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "team"))
import big  # noqa: E402
import breakaway  # noqa: E402
import day  # noqa: E402
import day_live  # noqa: E402
import playbook  # noqa: E402
import tjr  # noqa: E402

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
    d = pd.DataFrame({"score": 0.0, "want": 0.0, "hour": 0.01, "open_ok": 1.0, "must_close": 0.0, "news": 0.0, "count": 4.0, "share": 0.25, "unit": 0.01}, b.index[::5])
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


def test_a_live_check_writes_true_records(prices, tmp_path, monkeypatch, capsys):
    five, one = prices
    json_ = day_live.json
    begin = {"from": str(START), "equity": 100_000.0, "peak": 100_000.0, "earlier_trades": [], "earlier_round_trips": [], "earlier_days": []}
    (tmp_path / "day_start.json").write_text(json_.dumps(begin))
    monkeypatch.setattr(day_live.store, "refresh", lambda *_: None)
    for now in ("2025-07-02 15:03", "2025-07-02 21:03", "2025-07-05 12:03"):      # open, after the close, weekend
        now = pd.Timestamp(now, tz="UTC")
        monkeypatch.setattr(day_live, "refresh", lambda *_, now=now: {"5m": {"SPY": five["SPY"][five["SPY"].index + day.BAR <= now]}, "1m": {"SPY": one["SPY"][one["SPY"].index < now]}})
        day_live.main(tmp_path, now)
        assert "STOPPED" not in capsys.readouterr().out
        live = json_.loads((tmp_path / "live.json").read_text())
        assert set(live["markets"]["SPY"]["agents"]) == set(day.AGENTS)
    lines = [json_.loads(x) for x in (tmp_path / "feed.jsonl").read_text().splitlines()]
    assert (tmp_path / "daytrades.csv").read_text().splitlines()[1:]
    trips = (tmp_path / "big" / "daytrades.csv").read_text().splitlines()[1:]
    assert trips and sum(x["kind"] == "fill" for x in lines) == len(trips) == sum(x["kind"] == "order" for x in lines)
    assert all(len(x["text"]) < 200 for x in lines)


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


def test_the_breakaway_never_sees_later_prices(prices):
    five, one = prices
    got = breakaway.run(five, one, START, 100_000.0)
    assert {x["side"] for x in got["trades"]} == {1, -1}
    for x in got["trades"]:
        t = pd.DatetimeIndex([x["opened"], x["closed"]])
        assert t[0].minute in (0, 30) and day.clock("SPY", t)[0].nunique() == 1 and x["qty"] * x["entry"] <= 50_500
    cut = pd.Timestamp("2025-07-02 17:10", tz="UTC")
    part = breakaway.run(*({m: b[b.index < cut] for m, b in x.items()} for x in prices), START, 100_000.0)
    assert part["trades"] == [x for x in got["trades"] if x["closed"] < cut]


def test_the_levels_told_beforehand_are_the_ones_used_at_the_look(prices):
    b = prices[0]["SPY"]
    for now in ("2025-07-02 14:05", "2025-07-02 19:07"):
        now = pd.Timestamp(now, tz="UTC")
        minute, top, bottom = breakaway.next_levels(b[b.index + day.BAR <= now], now)
        row = breakaway.plan(b)["SPY"].loc[pd.Timestamp("2025-07-02", tz="America/New_York").tz_convert("UTC") + minute * MIN]
        assert (row["top"], row["bottom"]) == (pytest.approx(top), pytest.approx(bottom))


def test_no_trades_on_quiet_days(prices, monkeypatch):
    five, one = prices
    assert breakaway.run(five, one, START, 100_000.0)["trades"]
    monkeypatch.setattr(playbook, "by_day", lambda t, *_: dict.fromkeys(t["date"].unique(), "quiet"))
    assert not breakaway.run(five, one, START, 100_000.0)["trades"]


def test_the_day_is_named_from_what_is_known_at_the_open(prices):
    b = prices[0]["SPY"]
    full = playbook.by_day(breakaway.table(b))
    for d in list(full)[16:20]:
        end = d.tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=35)
        assert playbook.by_day(breakaway.table(b[b.index < end]))[d] == full[d] != "unknown"
    ask = lambda d, unit, gap: playbook.name(d, unit, gap, {"2027-01-08"})
    assert [ask("2027-01-27", 0.02, 0), ask("2027-01-08", 0.02, 0), ask("2026-12-24", 0.02, 0), ask("2027-01-11", 0.012, 0.01), ask("2027-01-11", 0.008, -0.004),
            ask("2027-01-11", 0.005, 0.002), ask("2027-01-11", 0.008, 0.001)] == ["news", "news", "short", "wild", "gap", "quiet", "ordinary"]


def test_the_idea_on_trial_shorts_only_weak_afternoons(prices):
    b = prices[0]["SPY"].copy()
    fell = pd.Timestamp("2025-07-01 11:00", tz="America/New_York")
    b.loc[b.index >= fell, ["open", "high", "low", "close"]] *= 0.9                # one crash, then its level stays
    got = breakaway.afternoon_short(b, START)
    assert "2025-07-01" in [x["day"] for x in got] and len(got) < 4
    x = next(x for x in got if x["day"] == "2025-07-01")
    entry, leave = (b["open"].loc[fell.normalize() + pd.Timedelta(minutes=m)] for m in (840, 955))
    assert x["after_costs_pct"] == pytest.approx(100 * (1 - leave / entry - 0.02 / entry), abs=0.001)


def test_big_size_gap_and_go_and_attempts(prices, monkeypatch):
    five, one = ({"SPY": x["SPY"].copy()} for x in prices)
    gap = pd.Timestamp("2025-07-01 09:30", tz="America/New_York")
    for x in (five, one):                                                  # opens 6% up and climbs, then falls through the open at 10:45
        b, cols = x["SPY"], ["open", "high", "low", "close"]
        b.loc[b.index >= gap, cols] *= 1.06
        b.loc[(b.index >= gap + 5 * MIN) & (b.index < gap + 75 * MIN), cols] *= 1.01
        b.loc[b.index >= gap + 75 * MIN, cols] *= 0.985
    attempts, _ = big.run(five, one, START)
    trades = [x for a in attempts for x in a["trades"]]
    x = next(x for x in trades if x["why_in"].startswith("gap") and x["opened"] == gap + 30 * MIN)
    assert x["side"] == 1 and x["closed"] == gap + 80 * MIN and "open" in x["why_out"]
    assert sum(day.clock("SPY", pd.DatetimeIndex([y["opened"]]))[0][0] == pd.Timestamp("2025-07-01") for y in trades) == 1
    assert all(1.7 < y["qty"] * y["entry"] / 100_000 < 2.4 for y in trades)
    monkeypatch.setattr(big, "LIMITS", (0.03, 1.0, 1.0, 0.004))
    attempts, _ = big.run(five, one, START)
    assert len(attempts) > 1 and all(a["stopped"] for a in attempts[:-1])
    for a, b in zip(attempts, attempts[1:]):
        assert a["trades"][-1]["closed"] < b["start"] and all(y["opened"] >= b["start"] for y in b["trades"])


def test_big_size_is_out_by_eleven(prices):
    attempts, _ = big.run(*({"SPY": x["SPY"]} for x in prices), START)
    trades = [x for a in attempts for x in a["trades"]]
    minute = lambda k: day.clock("SPY", pd.DatetimeIndex([x[k] for x in trades]))[1]
    assert trades and set(minute("opened")) <= {600, 630} and max(minute("closed")) == 660
    assert any(x["why_out"].endswith("11:00 AM") for x in trades)


def test_the_forecast_sets_the_size_only_when_written_in_time(prices, tmp_path, monkeypatch):
    path = tmp_path / "sizes.csv"
    path.write_text("day,times_account,forecast_pct,written_utc\n2025-06-30,1.00,2,2025-06-30T12:00:00Z\n2025-07-01,1.20,2,2025-07-01T14:30:00Z\n2025-07-02,3.00,0.4,2025-07-02T05:03:00Z\n")
    assert big.sizes(path) == {} == big.sizes(tmp_path / "none.csv")               # before the start day
    monkeypatch.setattr(big, "SIZED_FROM", pd.Timestamp("2025-06-01"))
    times = big.sizes(path)
    assert times == {pd.Timestamp("2025-06-30"): 1.0, pd.Timestamp("2025-07-02"): 2.0}
    p = big.plan(prices[0]["SPY"], times=times)["SPY"].groupby("date")["share"].agg(["min", "max"])
    assert (p["min"] == p["max"]).all() and p["min"][pd.Timestamp("2025-06-30")] == 1.0 and p["min"][pd.Timestamp("2025-07-01")] == 1.9 and p["min"][pd.Timestamp("2025-07-02")] == 2.0


def tjr_world(monkeypatch, path, side="long"):
    """SPY and both futures at 100 on one morning; the future follows `path` from 10:00; one ready-made signal at 10:00."""
    t = pd.Timestamp("2027-01-04 15:00", tz="UTC")
    idx = pd.date_range(t - 30 * MIN, t + 70 * MIN, freq="min")
    c = pd.Series(100.0, idx)
    c[t : t + (len(path) - 1) * MIN] = path
    c[t + len(path) * MIN :] = path[-1]
    b = pd.DataFrame({x: c for x in ("open", "high", "low", "close")})
    g = 1 if side == "long" else -1
    s = SimpleNamespace(ts=t, side=side, symbol="US500", entry=100.0, stop=100 - g * 0.5, targets=(100 + g * 0.6, 100 + g * 1.0), swept=99.0)
    monkeypatch.setattr(tjr, "signals", lambda f, after=None: [(t, g, s, s.targets[1])])
    return {"US500": b, "NAS100": b}, b, t


@pytest.mark.parametrize("side", ["long", "short"])
def test_tjr_stop_target_entry_stop_and_eleven(monkeypatch, side):
    g = 1 if side == "long" else -1
    for path, why, r in (([100, 99.4], "hit its stop", -1.2), ([100, 101.1], "hit its target", 2.2), ([100, 100.7, 100], "back at the entry", 0), ([100, 100.3], "out by 11:00", 0.6)):
        futures, spy, t = tjr_world(monkeypatch, [100 + g * (x - 100) for x in path], side)
        got = tjr.trade(futures, spy)
        (x,) = got["trades"]
        assert why in x["why_out"] and x["r"] == pytest.approx(r, abs=0.05)
        assert x["closed"] <= t + 60 * MIN and x["closed"].utcoffset() == pd.Timedelta(0) and x["qty"] * x["entry"] <= 1.9 * tjr.ACCOUNT


def test_tjr_waits_for_late_futures_prices_and_respects_holds(monkeypatch):
    futures, spy, t = tjr_world(monkeypatch, [100, 100.3])
    late = {k: b[b.index < t + 50 * MIN] for k, b in futures.items()}
    got = tjr.trade(late, spy)
    assert got["held"] and not got["trades"]
    assert not tjr.trade(futures, spy, holds=[(t - MIN, t + MIN)])["trades"]
    assert not tjr.trade(futures, spy, start=pd.Timestamp("2027-01-05"))["trades"]


def test_tjr_sees_a_contract_change_but_not_a_real_move():
    idx = pd.date_range("2027-01-04 15:00", periods=10, freq="min", tz="UTC")
    flat, jump = pd.DataFrame({"close": 100.0}, idx), pd.DataFrame({"close": [100.0] * 5 + [101.0] * 5}, idx)
    assert tjr.contract_change({"US500": jump}, flat) == idx[5]
    assert tjr.contract_change({"US500": jump}, jump) is None
