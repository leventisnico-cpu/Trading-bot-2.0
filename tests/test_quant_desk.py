"""quant_desk: formulas against known answers, and the report on made-up files."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant_desk import diagnostics
from quant_desk import formulas as f
from quant_desk import kelly
from quant_desk import report


def test_day_variance_is_right_on_average():
    rng = np.random.default_rng(0)
    steps = rng.normal(0, 0.01 / math.sqrt(2000), (3000, 2000)).cumsum(axis=1)
    gap = rng.normal(0, 0.004, 3000)
    p = 100 * np.exp(gap[:, None] + np.c_[np.zeros(3000), steps])
    v = f.day_variance(p[:, 0], p.max(axis=1), p.min(axis=1), p[:, -1], np.full(3000, 100.0))
    assert v.mean() == pytest.approx(0.01 ** 2 + 0.004 ** 2, rel=0.06)


@pytest.mark.parametrize("model", [f.ewma, lambda v: f.har(v, window=100), lambda v: f.har(v, np.exp(v * 100), window=100)])
def test_forecasts_never_see_the_day_they_forecast(model):
    v = np.exp(np.random.default_rng(1).normal(-9, 0.5, 300))
    changed = v.copy()
    changed[200:] *= 50
    a, b = model(v), model(changed)
    assert len(a) == 301
    np.testing.assert_array_equal(a[:201], b[:201])
    assert a[201] != b[201]


def test_har_finds_lasting_movement_and_qlike_rewards_it():
    rng = np.random.default_rng(2)
    y = np.zeros(3000)
    for i in range(1, 3000):
        y[i] = 0.95 * y[i - 1] + rng.normal(0, 0.3)
    v = np.exp(y - 9) * rng.chisquare(5, 3000) / 5
    h = f.har(v)[1100:3000]
    assert f.qlike(v[1100:], h).mean() < f.qlike(v[1100:], np.full(1900, v.mean())).mean()
    assert (v[1100:] / h).mean() == pytest.approx(1, abs=0.1)
    assert f.qlike([2.0], [2.0])[0] == 0


def test_reach():
    end, touch = f.reach(1.96, 1)
    assert end == pytest.approx(0.025, abs=1e-4) and touch == 2 * end
    assert f.reach(0, 1) == (0.5, 1.0) and f.reach(1, 0) == (0.0, 0.0) and f.reach(-1, 0) == (1.0, 1.0)
    assert f.reach(-1.96, 1) == (pytest.approx(0.975, abs=1e-4), 1.0)                # already past the level


def test_crowd_and_shrink():
    rng = np.random.default_rng(3)
    centre, spread, error = f.crowd(rng.normal(1, 2, 4000) + rng.normal(0, 1, 4000), np.ones(4000))
    assert centre == pytest.approx(1, abs=0.15) and spread == pytest.approx(2, rel=0.06)
    assert error == pytest.approx(math.sqrt(5 / 4000), rel=0.05)
    assert f.crowd([1.0, 1.1, 0.9], [5.0, 5.0, 5.0])[1] == 0       # all luck: no true spread
    assert f.shrink(3, 1, 1, 1) == (2.0, pytest.approx(math.sqrt(0.5)))
    assert f.shrink(3, 1, 1, 0, 0.4) == (1, 0.4)                    # full trust in the crowd still carries the crowd's own error


def test_kelly():
    assert f.kelly(0.001, 0, 0.01, part=1) == pytest.approx(0.1)
    assert f.kelly(0.001, 0.001, 0.01, part=1) == pytest.approx(0.05)
    assert f.kelly(-0.001, 0, 0.01) == 0 and f.kelly(1, 0, 0.01) == 2.0


def test_steady_size():
    assert f.steady_size(1.9, 0.01, 0.02) == 0.95
    assert f.steady_size(1.9, 0.01, 0.001) == 2.0


def test_tail():
    x = np.arange(-10, 90) / 100
    assert f.tail(x) == (pytest.approx(0.06), pytest.approx(0.08))


def test_ruin():
    assert f.ruin([-0.01], 1, 10, 0.05) == (1.0, 0.0)
    assert f.ruin([0.01], 1, 20, 0.05, goal=0.10) == (0.0, 1.0)
    assert f.ruin([0.0], 1, 5, 0.05, goal=0.1) == (0.0, 0.0)
    # without an edge: chance of +10% before a fall of 6% below the best is exp(-10/6) for small steps, in log terms
    made = f.ruin([-0.004, 0.004], 1, 6000, 0.06, goal=0.10, runs=3000)[1]
    assert made == pytest.approx(math.exp(-math.log(1.1) / -math.log(0.94) * 1.0), abs=0.05)


def test_costs():
    assert f.impact(1e6, 1e8, 0.01) == pytest.approx(0.001)
    assert f.round_trip(100, 500, 1e8, 0.0) == pytest.approx(1.0)


def test_skill_and_agree():
    assert f.skill([1, -1, 1, -1], [1, -1, 1, -1])[0] == pytest.approx(1)
    assert f.skill([1, 1, 1], [1, 2, 3]) is None
    assert f.agree([1, 1, -1, 0]) == 0.25 and f.agree([]) == 0
    assert f.looks_needed(0.05) == 1600


@pytest.fixture
def root(tmp_path):
    rng = np.random.default_rng(4)
    team = tmp_path / "team"
    (team / "daybars").mkdir(parents=True)
    (team / "big").mkdir()
    days = pd.bdate_range("2026-10-01", "2026-12-30")
    at = pd.DatetimeIndex([d.tz_localize(report.NY) + pd.Timedelta(minutes=570 + 5 * i) for d in days for i in range(78)])
    c = 700 * np.exp(rng.normal(0, 0.001, len(at)).cumsum())
    o = np.r_[700, c[:-1]]
    pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "volume": 1e6}, at.tz_convert("UTC")).to_csv(team / "daybars" / "SPY-5m.csv")
    (team / "big" / "live.json").write_text(json.dumps({"position": None, "equity": 100000.0}))
    agents = {a: {"view": "up"} for a in report.VOTERS}
    (team / "live.json").write_text(json.dumps({"written": "2026-12-30T21:03:40Z", "markets": {"SPY": {"agents": agents}}}))
    old = tmp_path / "quant-research" / "replay-2020-2026"
    old.mkdir(parents=True)
    n = 300
    t = pd.DataFrame({"opened_utc": pd.bdate_range("2024-01-02", periods=n).strftime("%Y-%m-%dT15:00:00Z"), "qty": 300, "entry": 600.0, "pnl_usd": rng.normal(0, 600, n), "unit": 0.01})
    t.to_csv(old / "BIG11.csv", index=False)
    for k in ("S1", "W1", "K1"):
        t.assign(pnl_usd=rng.normal(0, 600, n)).to_csv(old / f"{k}.csv", index=False)
    return tmp_path


def prices(seed=5):
    rng = np.random.default_rng(seed)
    day = pd.bdate_range("2021-01-04", "2026-12-30")
    c = 400 * np.exp(rng.normal(0, 0.01, len(day)).cumsum())
    o = np.r_[400, c[:-1]] * 1.001
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.003, "low": np.minimum(o, c) * 0.997, "close": c, "volume": 5e7, "vix": 16 + rng.normal(0, 1, len(day))}, day)


NOW = pd.Timestamp("2026-12-31T15:03:00Z")


def test_report_reads_and_writes_only_its_own_files(root, monkeypatch):
    monkeypatch.setattr(report, "daily", lambda *_: prices())
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    out = report.main(root, NOW)
    assert {p for p in root.rglob("*") if p.is_file()} - set(before) == {root / "team" / "quant.json", root / "quant-desk" / "views.csv"}
    assert all(p.read_bytes() == x for p, x in before.items())
    assert json.loads((root / "team" / "quant.json").read_text()) == out
    assert out["model"] == "HAR with VIX" and out["edge"]["live_trades"] == 0
    assert 0.5 < out["day_move_pct"] < 2 and 0 < out["window"]["move_pct"] < out["day_move_pct"]


def test_report_survives_without_daily_prices_and_never_uses_old_ones(root, monkeypatch):
    def broken(*_):
        raise OSError("no network")
    monkeypatch.setattr(report, "daily", broken)
    assert "14-day" in report.main(root, NOW)["model"]
    monkeypatch.setattr(report, "daily", lambda *_: prices().iloc[:-1])
    assert "14-day" in report.main(root, NOW)["model"]


def test_report_with_an_open_short_and_a_closed_trade(root, monkeypatch):
    monkeypatch.setattr(report, "daily", lambda *_: prices())
    last = report.bars(root / "team")["close"].iloc[-1]
    held = {"side": "short", "qty": 270, "entry": last + 1000 / 270}
    (root / "team" / "big" / "live.json").write_text(json.dumps({"position": held, "equity": 100000.0}))
    pd.DataFrame([{"opened_utc": "2026-12-30T15:01:00Z", "side": "long", "qty": 270, "entry": 700.0, "pnl_usd": 500.0}]).to_csv(root / "team" / "big" / "daytrades.csv", index=False)
    out = report.main(root, NOW)
    assert out["holding"] and out["window"]["chance_end_1000"] == pytest.approx(0.5, abs=0.001)
    assert out["edge"]["live_trades"] == 1 and out["edge"]["trades"] == 301
    assert out["trades"][0]["result_in_expected_moves"] > 0 and out["trades"][0]["result_r"] > 0
    assert "Latest trade: +" in "".join(out["lines"]) and out["diagnostics"]["days"] > 700


def test_views_are_kept_once_and_marked_with_the_next_hour(root):
    b = report.bars(root / "team")
    live = {**json.loads((root / "team" / "live.json").read_text()), "written": "2026-12-30T15:03:40Z"}
    path = root / "quant-desk" / "views.csv"
    upto = b[b.index < pd.Timestamp("2026-12-30T15:00:00Z")]
    assert report.note_views(path, live, upto) == []
    assert report.note_views(path, live, upto) == []
    rows = report.note_views(path, live, b)
    assert len(rows) == 1 and rows[0]["analytics"] == "1" and report.agents(rows)["average_view"] == 1
    a = pd.Timestamp("2026-12-30T15:00:00Z").tz_convert(report.NY)
    assert rows[0]["next_hour"] == round(b["close"][a + pd.Timedelta(minutes=55)] / b["open"][a] - 1, 6)


def test_the_size_is_written_once_before_ten_and_never_changes(tmp_path):
    path = tmp_path / "quant-desk" / "sizes.csv"
    at = lambda x: pd.Timestamp(x, tz=report.NY).tz_convert("UTC")
    assert report.note_size(path, at("2026-12-31 09:03"), 1.2, 0.01) == report.SIZE       # not yet in force
    assert report.note_size(path, at("2027-01-04 09:03"), None, 0.01) == report.SIZE      # no fresh forecast
    assert not path.exists()
    assert report.note_size(path, at("2027-01-04 09:33"), 1.234, 0.01) == 1.23
    assert report.note_size(path, at("2027-01-04 09:43"), 1.9, 0.02) == 1.23
    assert report.note_size(path, at("2027-01-05 10:03"), 1.5, 0.01) == report.SIZE       # too late for the first look
    assert report.note_size(path, at("2027-01-09 08:03"), 1.5, 0.01) == report.SIZE       # Saturday
    assert len(path.read_text().splitlines()) == 2


def test_sizes_use_only_the_days_before():
    s = np.full(300, 0.01)
    s[299] = 0.02
    x = report.sizes(s)
    assert x[298] == pytest.approx(1.9) and x[299] == pytest.approx(0.95) and x[10] == report.SIZE


def test_growth_surface():
    assert kelly.best(0.6, 1) == pytest.approx(0.2) and kelly.best(0.4, 1) == 0
    g = kelly.growth(np.array([0.19, 0.2, 0.21]), 0.6, 1)
    assert g[1] > g[0] and g[1] > g[2] and kelly.growth(0, 0.6, 1) == 0
    assert kelly.growth(0.01, kelly.break_even(1.5), 1.5) < 0                       # no edge: any bet shrinks the account
    r = np.array([1.0] * 6 + [-1.0] * 4)
    assert kelly.real_best(r) == pytest.approx(0.2) and kelly.real_growth(0.2, r) == pytest.approx(kelly.growth(0.2, 0.6, 1))
    assert kelly.real_best([1, -2]) == 0
    assert np.isnan(kelly.real_growth(0.6, [1, -2]))


def test_estimates_and_day_clusters():
    x = np.array([2.0, -1.0] * 100)
    e = kelly.estimate(x)
    assert (e["p"], e["b"], e["edge_r"], e["best_f"]) == (0.5, 2.0, 0.5, 0.25)
    assert e["p_range"][0] == pytest.approx(0.5 - 1.96 * 0.5 / 200 ** 0.5, abs=0.01)
    same = kelly.estimate(np.repeat(np.array([2.0, -1.0] * 10), 10), np.repeat(np.arange(20), 10))
    assert same["days"] == 20 and np.ptp(same["p_range"]) > 2 * np.ptp(e["p_range"])     # ten copies of a trade are not ten trades


def test_density_and_correlation():
    rng = np.random.default_rng(6)
    at = np.linspace(-8, 8, 801)
    d = kelly.density(rng.normal(0, 1, 5000), at)
    assert d.sum() * 0.02 == pytest.approx(1, abs=0.01) and d.max() == pytest.approx(0.4, abs=0.03)
    day = np.repeat(np.arange(2000), 5)
    x = rng.normal(0, 1, 2000)[day] * 0.6 + rng.normal(0, 0.8, 10000)
    assert kelly.same_day_correlation(x, day) == pytest.approx(0.36, abs=0.04)
    assert kelly.separate_bets(10, 0) == 10 and kelly.separate_bets(10, 1) == 1


def test_diagnostics():
    x = np.array([1.0, -1.0, 3.0, 0.0])
    d = diagnostics.ratios(x, year=4)
    assert d["sharpe"] == pytest.approx(2 * 0.75 / x.std(ddof=1)) and d["sortino"] == pytest.approx(2 * 0.75 / 0.5)
    y = np.random.default_rng(7).normal(0, 1, 40000)
    d = diagnostics.ratios(y)
    assert abs(d["skew"]) < 0.05 and abs(d["excess_kurtosis"]) < 0.1
    assert diagnostics.ratios(np.exp(y))["skew"] > 2
    # the image's own numbers fit together: mean 0.136, sd 0.995, 3,225 trades give t near 7.8
    z = (y[:3225] - y[:3225].mean()) / y[:3225].std(ddof=1) * 0.995 + 0.136
    t, p = diagnostics.luck(z)
    assert t == pytest.approx(7.76, abs=0.01) and p < 1e-13
    rho, band = diagnostics.echo(y)
    assert len(rho) == 20 and np.mean(np.abs(rho) < band) > 0.8
    assert diagnostics.echo(np.tile([1.0, -1.0], 100))[0][0] < -0.9
    c, mean = diagnostics.grid([y[:1000], -y[:1000], y[1000:2000]])
    assert c[0, 1] == pytest.approx(-1) and mean == pytest.approx((c[0, 1] + c[0, 2] + c[1, 2]) / 3)


def test_a_day_without_a_close_is_filled_from_the_teams_bars(monkeypatch):
    days = pd.bdate_range("2026-12-28", "2026-12-31")
    spy = pd.DataFrame({"open": 10.0, "high": 12.0, "low": 9.0, "close": 11.0, "volume": 5.0}, days)
    spy.iloc[-1, 3] = np.nan
    monkeypatch.setattr(report, "fetch", lambda s: spy if s == "SPY" else pd.DataFrame({"close": 15.0}, days))
    monday = pd.Timestamp("2027-01-04 14:03", tz="UTC")
    b = pd.DataFrame({"day": days[-1], "minute": 570 + 5 * np.arange(78), "open": 10.5, "high": 11.9, "low": 9.5, "close": np.linspace(10, 11.5, 78), "volume": 1.0})
    assert report.daily(monday).index[-1] == days[-2]
    d = report.daily(monday, b)
    assert d.index[-1] == days[-1] and d["close"].iloc[-1] == 11.5 and d["high"].iloc[-1] == 12 and d["close"].iloc[0] == 11
    assert report.daily(monday, b.iloc[:20]).index[-1] == days[-2]                  # half a day of bars is not a day
