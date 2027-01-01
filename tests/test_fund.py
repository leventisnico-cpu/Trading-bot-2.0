"""fund/: the shared account measures one book, only shrinks it, and never touches a bot's records."""

import csv
import datetime as dt
import importlib.util
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("fund_risk", Path(__file__).parent.parent / "fund" / "risk.py")
risk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(risk)

D0 = pd.Timestamp("2026-12-29")


def curve(values):
    return pd.Series(values, pd.bdate_range(D0, periods=len(values)), dtype=float)


def decision(day, dial, gross=1.0):
    return {"decided": day, "dial": str(dial), "gross": str(gross)}


def test_opposite_bets_in_two_bots_cancel_in_the_one_book():
    move = pd.DataFrame({"SPY": np.tile([0.01, -0.02], 150), "ES=F": np.tile([0.01, -0.02], 150)},
                        pd.bdate_range("2025-01-01", periods=300))
    alone = risk.measure({"credit": {"SPY": 0.1}}, move)
    both = risk.measure({"credit": {"SPY": 0.1}, "futures": {"ES=F": -0.1}}, move)
    assert alone["measures"]["worst_day"] == pytest.approx(0.002)
    assert both["measures"]["worst_day"] == pytest.approx(0, abs=1e-12)
    assert both["overlap"]["credit and futures"] == -1


def test_crypto_without_old_prices_uses_the_assumed_crash():
    idx = pd.bdate_range("2008-01-01", "2026-12-28")
    btc = pd.Series(0.0, idx)
    btc[:"2014-12-31"] = np.nan
    got = risk.measure({"crypto": {"BTC-USD": 0.1}}, pd.DataFrame({"BTC-USD": btc}))
    assert got["crashes"]["2008 bank crisis"] == pytest.approx(-0.04)
    assert got["crashes"]["2020 pandemic"] == 0


def test_the_tightest_limit_sets_the_size():
    ok = {k: v / 2 for k, v in risk.LIMITS.items()}
    assert risk.limit_dial(ok) == (1.0, "")
    size, name = risk.limit_dial(ok | {"worst_day": 0.06, "worst_crash": 0.06})
    assert (size, name) == (pytest.approx(0.5), "worst_day")
    assert risk.decide(ok | {"worst_day": 0.0401}, 0, None, [])["dial"] == 0.7      # 0.748 rounds down


def test_brakes_halve_hold_release_and_stay_off():
    assert risk.brake(0.039, 1.0) == 1.0
    assert risk.brake(0.04, 1.0) == 0.5
    assert risk.brake(0.03, 0.5) == 0.5
    assert risk.brake(0.02, 0.5) == 1.0
    assert risk.brake(0.07, 0.5) == 0.0
    assert risk.brake(0.0, 0.0) == 0.0


def test_old_records_can_lower_the_dial_but_not_raise_it():
    calm, last = dict.fromkeys(risk.LIMITS, 0.0), {"dial": "0.4", "brake": "1.0"}
    assert risk.decide(calm, 0, last, ["credit"])["dial"] == 0.4
    assert risk.decide(calm, 0, last, [])["dial"] == 1.0
    assert risk.decide(calm, 0.08, last, ["credit"])["dial"] == 0.0


def test_a_new_dial_works_from_the_next_weekday_and_pays_for_the_change():
    c = {"crypto": curve([1, 1.02, 1.02 * 1.02]), "credit": curve([1, 1, 1]), "futures": curve([1, 1, 1.01])}
    rows = risk.account(c, [decision("2026-12-29", 1.0), decision("2026-12-30", 0.5)], {}, pd.DataFrame())
    assert [r["day"] for r in rows] == ["2026-12-30", "2026-12-31"]
    assert rows[0]["equity"] == pytest.approx(101_000)
    day2 = 0.5 * (0.5 * 0.02 + 0.01 / 5) - 0.001 * 0.5
    assert rows[1]["equity"] == pytest.approx(101_000 * (1 + day2), abs=0.01)
    assert rows[1]["fixed_equity"] == pytest.approx(101_000 * 1.012, abs=0.01)


def test_missing_futures_days_are_estimated_and_marked():
    c = {"crypto": curve([1, 1, 1]), "credit": curve([1, 1, 1]), "futures": curve([1, 1])}
    move = pd.DataFrame({"ES=F": [0.0, 0.05, -0.02]}, pd.bdate_range(D0, periods=3))
    rows = risk.account(c, [decision("2026-12-29", 1.0)], {"ES=F": 0.5}, move)
    assert [r["estimated"] for r in rows] == ["", "yes"]
    assert rows[1]["futures_pct"] == pytest.approx(100 * 0.5 * -0.02 / 5)


def test_weekend_crypto_moves_land_on_monday():
    s = pd.Series([100, 110, 121], pd.to_datetime(["2027-01-01", "2027-01-02", "2027-01-04"]), dtype=float)
    assert risk.moves({"BTC-USD": s})["BTC-USD"].iloc[-1] == pytest.approx(0.21)


@pytest.fixture
def project(tmp_path):
    for bot, fall in (("crypto-trend", 10.2), ("credit-warning", 0)):
        (tmp_path / bot).mkdir()
        (tmp_path / bot / "days.csv").write_text(f"day,equity,fall_from_peak_pct\n2026-12-30,100000,{fall}\n")
    (tmp_path / "quant-paper").mkdir()
    (tmp_path / "quant-paper" / "days.csv").write_text("day,gain,cost,profit\n2026-12-30,0,0,0\n")
    held = {"SP500": {"n": -1, "contract": 202703, "mark": 8000}}
    (tmp_path / "quant-paper" / "state.json").write_text(json.dumps({"positions": held, "stopped": False}))
    return tmp_path


def test_a_full_run_drops_stopped_bots_decides_once_a_day_and_leaves_the_bots_alone(project):
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    move = pd.DataFrame({m: np.tile([0.01, -0.01], 150) for m in ("BTC-USD", "SPY", "ES=F")},
                        pd.bdate_range(end="2026-12-30", periods=300))
    futures = risk.futures_weights(project)
    assert futures == {"ES=F": pytest.approx(-0.04)}
    data = ({"crypto": {"BTC-USD": 0.1}, "credit": {"SPY": 0.6}, "futures": futures}, move, {"SPY": "2026-12-30"})
    now = dt.datetime(2026, 12, 30, 18, 20, tzinfo=ZoneInfo("America/New_York"))
    report = risk.run(project, now, data)
    risk.run(project, now, data)
    assert report["stopped_bots"] == ["crypto"] and report["holdings_pct"]["crypto"] == {}
    with (project / "fund" / "decisions.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 1
    risk.run(project, now + dt.timedelta(days=1), data)
    assert (project / "fund" / "days.csv").read_text().count("2026-12-30") == 1
    assert "Dial decided 2026-12-30: 1.0" in risk.text(report)
    assert all(p.read_bytes() == b for p, b in before.items())
