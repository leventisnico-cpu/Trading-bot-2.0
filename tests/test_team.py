"""team/: no look-ahead, costs charged, fired agents really gone, prices never rewritten."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "team"))
import live  # noqa: E402
import news  # noqa: E402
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
    seats = {**dict.fromkeys(team.AGENTS, version), "calendar": version}
    full = team.run(bars, seats, START)
    assert len(full["fills"]) > 5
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
    pos, pnl, fills, *_ = team.trade("BTC-USD", b, np.ones(600), np.full(600, 3), {**team.FULL, "alerts": 0, "planner": 0}, idx[500])
    assert [f[0] for f in fills] == [idx[500]]
    assert pnl.sum() == pytest.approx(team.CAP["BTC-USD"] * (sum(c[501:] / c[500:-1] - 1) - 0.002))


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


def test_a_change_of_agents_keeps_the_holdings_and_the_record(bars):
    change = pd.Timestamp("2025-07-01 15:00", tz="UTC")
    same = [{"from": str(START), "seats": team.FULL}, {"from": str(change), "seats": team.FULL}]
    one, two = live.account(bars, same[:1]), live.account(bars, same)
    assert two["segments"] == 2
    assert two["fills"] == one["fills"]              # the same agents again: stops and waits must carry over
    assert np.allclose(two["daily"], one["daily"])
    sizes = {m: sum(f[2] for f in two["fills"] if f[1] == m) for m in team.MARKETS}
    assert all(sizes[m] == pytest.approx(two["holding"][m]) for m in team.MARKETS)


def test_the_account_stops_at_its_limit_and_records_are_not_rewritten(tmp_path):
    d = pd.Series([0.01, -0.06, -0.06, 0.5], pd.date_range("2027-01-01", periods=4, tz="UTC"))
    rows = live.rows(d, d)
    assert len(rows) == 3 and rows[-1]["fall_pct"] >= 10
    assert live.append(tmp_path / "days.csv", rows[:2]) == "" and live.append(tmp_path / "days.csv", rows) == ""
    assert (tmp_path / "days.csv").read_text().count("day,") == 1
    changed = [{**rows[0], "equity": 5.0}] + rows[1:]
    assert live.append(tmp_path / "days.csv", changed).startswith("STOPPED")


def test_missing_hours_after_the_stored_ones_stop_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(team, "MARKETS", ("BTC-USD",))
    hours = pd.date_range("2025-06-01", periods=480, freq="h", tz="UTC")
    raw = lambda t: {"timestamp": [int(x.timestamp()) for x in t], "indicators": {"quote": [{k: [1.0] * len(t) for k in store.COLUMNS}]}}
    now = pd.Timestamp("2025-07-01", tz="UTC")
    monkeypatch.setattr(store, "fetch", lambda *_: raw(hours[:100]))
    store.refresh(tmp_path, now)
    monkeypatch.setattr(store, "fetch", lambda *_: raw(hours[:100].append(hours[300:])))
    with pytest.raises(SystemExit, match="gap"):
        store.refresh(tmp_path, now)
    monkeypatch.setattr(store, "fetch", lambda *_: raw(hours))
    assert len(store.refresh(tmp_path, now)["BTC-USD"]) == 480


def test_loss_brakes_halve_switch_off_and_charge_for_it():
    assert [live.next_dial(*x) for x in [(1, 3.9), (1, 4), (0.5, 3), (0.5, 2), (1, 7), (0, 0)]] == [1, 0.5, 0.5, 1, 0, 0]
    idx = pd.date_range("2027-01-01", periods=96, freq="h", tz="UTC")
    c = np.r_[np.full(24, 100.0), np.full(24, 90.0), np.full(24, 80.0), np.full(24, 80.0)]
    b = {"BTC-USD": pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, idx)}
    moves = pd.DataFrame({"BTC-USD": [0.0, 0.5 * -0.1, 0.5 * (80 / 90 - 1), 0.0]}, idx[::24])
    got = live.braked(b, {"by_market": moves, "fills": [(idx[0], "BTC-USD", 0.5, 100.0, "x")], "orders": {}})
    # day 3 opens lower: the gap is lost at full size, then half is sold, then the 7% brake sells the rest
    assert got["daily"].iloc[2] == pytest.approx(0.5 * (80 / 90 - 1) - 0.25 * 0.002)
    assert [round(f[2], 3) for f in got["fills"]] == [0.5, -0.25, -0.25] and got["dial"] == 0
    assert got["holding"]["BTC-USD"] == 0


def test_brakes_change_nothing_without_a_big_fall(bars):
    plain = live.account(bars, [{"from": str(START), "seats": team.FULL}])
    got = live.braked(bars, plain)
    if got["dial"] == 1:
        assert np.allclose(got["daily"], plain["daily"]) and len(got["fills"]) == len(plain["fills"])


def test_a_run_before_the_first_hour_works(bars, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(store, "refresh", lambda *_: bars)
    live.main(tmp_path)                              # starts at the next hour: no hour of its own yet
    assert "days 0, trades 0" in capsys.readouterr().out
    assert (tmp_path / "board.json").exists() and not (tmp_path / "days.csv").exists()


def test_a_news_hold_stops_buys_only_and_only_from_when_it_was_written(bars, tmp_path):
    seats = {**team.FULL, "calendar": 3}
    plain = team.run(bars, seats, START)
    assert plain["fills"] == team.run(bars, team.FULL, START)["fills"]           # no holds: same as before
    t = [f[0] for f in plain["fills"] if f[1] == "BTC-USD" and f[2] > 0][1]      # decided as this hour opens
    hour = pd.Timedelta(hours=1)
    news.write(tmp_path, "BTC-USD", t - hour, t + 5 * hour, "late", now=t + pd.Timedelta(minutes=12))
    late = team.run(news.mark(tmp_path, bars), seats, START)
    assert t in [f[0] for f in late["fills"]]                                    # a filled buy is never undone
    news.write(tmp_path, "BTC-USD", t - hour, t + 5 * hour, "in time", now=t - hour)
    held = news.mark(tmp_path, bars)
    got = team.run(held, seats, START)
    buys = [f[0] for f in got["fills"] if f[1] == "BTC-USD" and f[2] > 0]
    assert not [x for x in buys if t - hour <= x < t + 5 * hour]
    assert [f for f in got["fills"] if f[1] == "SPY"] == [f for f in plain["fills"] if f[1] == "SPY"]
    assert [f for f in got["fills"] if f[0] < t] == [f for f in plain["fills"] if f[0] < t]
    assert team.run(held, team.FULL, START)["fills"] == plain["fills"]           # another calendar ignores holds
    with pytest.raises(SystemExit):
        news.write(tmp_path, "ALL", t, t + 31 * hour, "too long", now=t)
