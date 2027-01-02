"""The gap signals may only use what was known at the open."""

import numpy as np
import pandas as pd
import pytest

from research.entry_signal import (
    before_open,
    better_breaks,
    break_record,
    evening,
    failed_breaks,
    joining,
    learned,
    sweeps,
    vwap_wave,
)
from research.entry_signal.daily import EARLY, LAST, OPEN, lines
from research.entry_signal.images_run import closest_pairs, pairs_side
from research.entry_signal.index_run import trades as index_trades
from research.entry_signal.monte_carlo import paths, summary
from research.entry_signal.run import fade, left_over
from research.entry_signal.spy_run import surprise
from research.entry_signal.vwap_pullback import SPANS, bands, day_trades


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


def test_pairs_are_the_closest_and_decided_the_evening_before():
    rng = np.random.default_rng(2)
    days = pd.bdate_range("2020-01-01", periods=300)
    base = np.exp(rng.normal(0, 0.01, 300).cumsum())
    close = pd.DataFrame(
        {
            "A": base,
            "B": base * (1 + rng.normal(0, 0.001, 300)),
            "C": np.exp(rng.normal(0, 0.03, 300).cumsum()),
        },
        days,
    )
    a, b = closest_pairs(close.to_numpy()[:252], 1)
    assert {a[0], b[0]} == {0, 1}
    side = pairs_side(close, close.notna())
    changed = close.copy()
    changed.iloc[-1] *= [1.5, 1, 1]
    pd.testing.assert_frame_equal(side, pairs_side(changed, close.notna()))


def test_index_addition_is_traded_the_day_before():
    days = pd.bdate_range("2024-03-14", periods=3)
    close = pd.DataFrame({"NEW": [10.0, 11.0, 20.0], "SPY": 100.0}, days)
    px = {"open": pd.DataFrame({"NEW": 10.0, "SPY": 100.0}, days), "close": close}
    t = index_trades(
        px, pd.DataFrame({"date": ["2024-03-18"], "added": ["NEW"]}), cost=0
    )
    assert t["net_bp"].tolist() == pytest.approx([1000])


def _bars(rows):
    d = np.array(rows, dtype=float)
    return np.c_[d, np.full(len(d), 100.0)], 570 + 5 * np.arange(len(d))


def test_vwap_long_waits_for_two_closes_then_first_touch():
    up = [
        [100, 100.2, 99.8, 100],
        [100, 100.2, 99.8, 100],
        [100, 101, 100, 101],
        [101, 102, 101, 102],
        [102, 103, 101.9, 103],
        [103, 103, 100, 101],
        [101, 101, 101, 101],
    ]
    d, m = _bars(up)
    mid, sd = bands(d)
    t = day_trades(d, m, SPANS["N1 out by 11:00"])
    first = t[0]
    assert first.side == 1
    assert first.bar >= 4
    assert first.entry == pytest.approx(
        min(d[first.bar, 0], mid[first.bar - 1] + sd[first.bar - 1])
    )


def test_vwap_shorts_mirror_and_later_bars_change_no_entry():
    rng = np.random.default_rng(5)
    c = 100 + rng.normal(0, 0.1, (40, 18)).cumsum(axis=1)
    for path in c:
        o = np.r_[100, path[:-1]]
        rows = np.c_[o, np.maximum(o, path) + 0.03, np.minimum(o, path) - 0.03, path]
        d, m = _bars(rows)
        flipped, _ = _bars(
            np.c_[
                200 - rows[:, 0], 200 - rows[:, 2], 200 - rows[:, 1], 200 - rows[:, 3]
            ]
        )
        a, b = (day_trades(x, m, SPANS["N1 out by 11:00"]) for x in (d, flipped))
        assert (a[0].bar, a[0].side) == (b[0].bar, -b[0].side) if a else not b
        if a:
            cut = day_trades(
                d[: a[0].bar + 1], m[: a[0].bar + 1], SPANS["N1 out by 11:00"]
            )
            assert cut[0].entry == a[0].entry


@pytest.mark.parametrize("setup", vwap_wave.SETUPS)
def test_wave_signals_use_finished_bars_and_mirror(setup):
    rng = np.random.default_rng(7)
    seen = 0
    for path in 100 + rng.normal(0, 0.1, (30, 78)).cumsum(axis=1):
        o = np.r_[100, path[:-1]]
        rows = np.c_[
            o,
            np.maximum(o, path) + 0.03,
            np.minimum(o, path) - 0.03,
            path,
            np.full(78, 100.0),
        ]
        full = vwap_wave.entries(rows, setup)
        seen += len(full)
        for i, side, stop in full[:3]:
            assert (i, side, stop) in vwap_wave.entries(rows[: i + 1], setup)
            assert (rows[i, 3] - stop) * side > 0
        mirror = np.c_[
            200 - rows[:, 0],
            200 - rows[:, 2],
            200 - rows[:, 1],
            200 - rows[:, 3],
            rows[:, 4],
        ]
        assert [(i, -s) for i, s, _ in full] == [
            (i, s) for i, s, _ in vwap_wave.entries(mirror, setup)
        ]
    assert seen > 10


def _sessions(days: int = 60) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2012-01-02", periods=days)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 3e-4, days * 390))).reshape(days, 390)
    frame = {"open": c, "high": c * 1.0002, "low": c * 0.9998, "close": c * 1.0001}
    frame["volume"] = rng.integers(100, 1000, c.shape).astype(float)
    return {k: pd.DataFrame(v, idx) for k, v in frame.items()}


def test_learned_inputs_never_see_the_entry_minute_or_later() -> None:
    t = _sessions()
    idx = t["open"].index
    names = [*learned.FUNDS, "SPY", "^VIX"]
    funds = {k: pd.DataFrame(20.0, idx, names) for k in ("open", "close")}
    for at in learned.TIMES.values():
        x, y = learned.spy_inputs(t, funds, at)
        late = {k: v.copy() for k, v in t.items()}
        for v in late.values():
            v.iloc[-1, at:] *= 1.5
        x2, _ = learned.spy_inputs(late, funds, at)
        pd.testing.assert_frame_equal(x, x2)
        start = t["open"].iloc[-1]
        assert y.iloc[-1] == pytest.approx(start[90] / start[at] - 1)


def test_learned_side_uses_only_earlier_forecasts() -> None:
    p = pd.Series(np.random.default_rng(1).normal(size=400))
    side = learned.strong(p)
    assert (side.iloc[:250] == 0).all()
    q = p.copy()
    q.iloc[300:] = 9.0
    pd.testing.assert_series_equal(side.iloc[:300], learned.strong(q).iloc[:300])
    assert set(side.unique()) == {-1.0, 0.0, 1.0}


def test_gap_before_the_open_gives_the_old_answer_when_prices_agree() -> None:
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2020-01-01", periods=140)
    spy = pd.Series(rng.normal(0, 0.01, 140), idx)
    funds = pd.DataFrame(rng.normal(0, 0.01, (140, 3)), idx).add(spy, axis=0)
    night = pd.DataFrame(rng.normal(0, 0.01, (140, 4)), idx).add(funds[1], axis=0)
    past = (night, spy, funds)
    pd.testing.assert_frame_equal(
        before_open.left_over_now(past, past), left_over(night, spy, funds)
    )
    # Today's official gap must not matter once the early price is given.
    late = night.copy()
    late.iloc[-1] = 9.0
    pd.testing.assert_frame_equal(
        before_open.left_over_now((late, spy, funds), past),
        before_open.left_over_now(past, past),
    )


def test_evening_inputs_do_not_change_with_the_day_itself() -> None:
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2012-01-02", periods=300)
    names = ["A", "B", "C", "SPY"]
    c = pd.DataFrame(50 * np.exp(rng.normal(0, 0.01, (300, 4)).cumsum(0)), idx, names)
    o = c.shift().bfill() * (1 + rng.normal(0, 0.003, (300, 4)))
    px = {"open": o, "close": c, "volume": c * 0 + 1e7}
    px["high"], px["low"] = np.maximum(o, c) * 1.001, np.minimum(o, c) * 0.999
    vix = pd.Series(20.0, idx)
    x, _, _ = evening.inputs(px, vix)
    late = {k: v.copy() for k, v in px.items()}
    for v in late.values():
        v.iloc[-1] *= [1.1, 0.9, 1.05, 1.0]
    late["close"].iloc[-1] *= 1.01
    x2, _, _ = evening.inputs(late, vix)
    for k, table in x.items():
        assert table.iloc[-1].notna().all()
        pd.testing.assert_frame_equal(table, x2[k])


def test_joining_record_waits_for_the_join_and_measures_the_short() -> None:
    days = pd.to_datetime(["2027-01-14", "2027-01-15", "2027-01-19"])
    flat = pd.DataFrame({"SPY": 100.0, "AAA": 50.0, "OLD": 50.0}, days)
    px = {t: flat.copy() for t in (570, 575, 775, 955)}
    px[955].loc["2027-01-15", ["SPY", "AAA"]] = [101.0, 49.0]
    adds = pd.DataFrame(
        {
            "announced": ["2027-01-08", "2027-01-15", "2027-01-15", "2026-12-28"],
            "joins": ["2027-01-19", "2027-01-19", "2027-01-20", "2027-01-04"],
            "stock": ["AAA", "OLD", "AAA", "OLD"],
            "skip": ["", "", "", ""],
        }
    )
    got = joining.lines(adds, px)
    assert got["day"].tolist() == ["2027-01-15", "2027-01-15"]
    assert got["bp_0935"].iloc[0] == pytest.approx(300)
    assert got["note"].tolist() == ["", "announced too late"]


def _sweep_days() -> tuple[dict[str, np.ndarray], np.ndarray]:
    """20 days that end 1% up or down by turns, then a day that breaks out at 10:00."""
    c = np.full((21, 390), 100.0)
    c[:20, 300:] = np.where(np.arange(20) % 2, 100.0, 101.0)[:, None]
    c[20, 10:] = 102.0
    a = {k: c.copy() for k in ("open", "high", "low", "close")}
    a["open"][:, 0] = 100.0
    a["volume"] = np.ones_like(c)
    return a, np.tile([100.5, 99.5], (21, 1))


def test_sweep_fixes_on_a_breakout_that_holds_and_one_that_snaps_back() -> None:
    a, pre = _sweep_days()
    now = sweeps.trades(a, pre, "now")
    assert now[["d", "side", "enter", "leave"]].to_numpy().tolist() == [[20, 1, 30, 90]]
    assert sweeps.trades(a, pre, "F2")["enter"].tolist() == [35]
    assert sweeps.trades(a, pre, "F3").empty
    for k in ("open", "high", "low", "close"):
        a[k][20, 32:] = 99.9  # snaps back two minutes after the entry
    assert sweeps.trades(a, pre, "F2").query("enter == 35").empty
    back = sweeps.trades(a, pre, "F3")
    assert back[["side", "enter", "leave"]].to_numpy().tolist() == [[-1, 35, 90]]


def test_sweep_is_seen_only_when_price_is_back_behind_the_level() -> None:
    a, pre = _sweep_days()
    pre[20] = [103.0, 99.0]
    assert not sweeps.swept(a, pre, 20, 30, 1)
    a["high"][20, 20] = 103.5
    assert sweeps.swept(a, pre, 20, 30, 1)
    a["high"][20, 20], a["high"][20, 40] = 102.0, 103.5  # after the look
    assert not sweeps.swept(a, pre, 20, 30, 1)


def test_failed_breaks_are_found_and_use_nothing_later() -> None:
    rng = np.random.default_rng(11)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 4e-4, (40, 390)), axis=1))
    a = {"open": c, "high": c * 1.0002, "low": c * 0.9998, "close": c}
    a = {k: v.copy() for k, v in a.items()}
    a["volume"] = rng.integers(100, 900, c.shape).astype(float)
    pre = np.tile([100.3, 99.7], (40, 1))
    inputs = [k for k in failed_breaks.NOT_KNOWN if k != "year"]
    for moment in ("B", "S"):
        t = failed_breaks.events(a, pre, moment)
        assert len(t) > 20
        assert t["enter"].max() <= 75
        r = t[t["d"] == 39].iloc[0] if (t["d"] == 39).any() else t.iloc[-1]
        d, at = int(r["d"]), int(r["enter"])
        late = {k: v.copy() for k, v in a.items()}
        for v in late.values():
            v[d, at:] *= 1.2
            v[d + 1 :] *= 1.2
        u = failed_breaks.events(late, pre, moment)
        same = u[(u["d"] == d) & (u["enter"] == at) & (u["side"] == r["side"])]
        pd.testing.assert_series_equal(
            same.iloc[0].drop(inputs), r.drop(inputs), check_names=False
        )
        want = r["side"] * (a["open"][d, 90] / a["open"][d, at] - 1) * 1e4
        assert r["gross"] == pytest.approx(want)


def test_target_and_stop_are_followed_by_the_minute() -> None:
    flat = np.full((3, 390), 100.0)
    a = {k: flat.copy() for k in ("open", "high", "low", "close")}
    a["high"][0, 40] = 100.6  # target of a long at 0.5 normal days of 1%
    a["high"][1, 40], a["low"][1, 40] = 100.6, 99.7  # both in one minute
    a["open"][2, 90] = 99.9
    t = pd.DataFrame({"d": [0, 1, 2], "side": 1, "enter": 30, "unit": np.log(0.01)})
    got = better_breaks.managed(a, t).tolist()
    assert got == pytest.approx([50, -25, -10])


def test_other_market_confirms_only_with_a_new_extreme_by_then() -> None:
    days = pd.bdate_range("2020-01-01", periods=2)
    flat = np.full((2, 390), 100.0)
    b = {k: flat.copy() for k in ("open", "high", "low", "close")}
    b["close"][0, 34] = 100.5
    b["close"][1, 36] = 100.5  # after the bar
    t = pd.DataFrame({"d": [0, 1], "side": -1, "enter": 35})
    got = better_breaks.alone(t, days, (b, days, flat[:, :2]))
    assert got.tolist() == [False, True]


def test_break_record_keeps_old_days_and_trades_once_a_day() -> None:
    model = {"inputs": ["x"], "mean": [0.0], "std": [1.0], "weight": [1.0]}
    model |= {"base": 0.0, "last": [0.1] * 250}
    days = pd.to_datetime(["2027-01-04", "2027-01-05"])
    t = pd.DataFrame(
        {"d": [0, 1, 1, 1], "enter": [35, 40, 45, 50], "side": [1, 1, -1, 1]}
    )
    t["x"] = [3.0, 0.05, 2.0, 3.0]
    t["entry"], t["exit"] = 500.0, 501.0
    old = pd.DataFrame({"day": ["2027-01-04"], "forecast": [9.0], "trade": [False]})
    f = break_record.update(t, days, model, old, "2027-01-04")
    assert f["forecast"].tolist() == [9.0, 0.05, 2.0, 3.0]
    assert f["trade"].tolist() == [False, False, True, False]
    a = break_record.account(f)
    assert a["pnl_usd"].tolist() == pytest.approx([-380 - 7.6])


def test_break_record_account_ends_at_a_six_percent_fall() -> None:
    f = pd.DataFrame({"day": ["a", "b", "c"], "enter": 35, "side": 1, "entry": 100.0})
    f["exit"], f["trade"] = [96.0, 99.0, 110.0], True
    assert len(break_record.account(f)) == 1
