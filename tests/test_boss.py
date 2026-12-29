"""boss/: the practice account waits for complete signals, and the review fires only by the rules."""

import csv
import datetime as dt
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

BOSS = Path(__file__).parent.parent / "boss"


def load(name):
    spec = importlib.util.spec_from_file_location("boss_" + name, BOSS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review, credit = load("review"), load("credit_book")


def spy(closes):
    idx = pd.bdate_range("2026-12-28", periods=len(closes))
    px = pd.concat({"SPY": pd.DataFrame({"open": closes, "close": closes}, idx, dtype=float)}, axis=1)
    return px, pd.DataFrame({"SPY": 0.5}, idx)


def test_the_account_trades_from_the_start_day_and_not_before():
    px, goal = spy([100, 200, 200, 220])
    got = credit.rows(px, goal, goal, px.index[-1])
    assert [r["day"] for r in got] == ["2026-12-30", "2026-12-31"]
    assert got[0]["equity"] == pytest.approx(100_000 * (1 - 0.5 * 0.0005))
    assert got[1]["equity"] == pytest.approx(got[0]["equity"] * 1.05, rel=1e-4)


def test_a_day_waits_until_the_signal_before_it_is_complete():
    px, goal = spy([100] * 5)
    assert len(credit.rows(px, goal, goal, px.index[2])) == 2     # funds known to 12-30: 12-31 can be recorded
    assert len(credit.rows(px, goal, goal, px.index[1])) == 1


def test_runs_before_the_first_day_leave_no_file(tmp_path):
    row = {"day": "2026-12-30", "equity": 1e5, "always_long_equity": 1e5, "spy_pct": 0, "fall_from_peak_pct": 0}
    for fresh in ([], [], [row]):
        credit.book.update(tmp_path, fresh, credit.FIELDS, credit.LINE)
    assert (tmp_path / "days.csv").read_text().count("day,") == 1    # one header


def test_a_session_counts_only_after_the_close():
    assert credit.last_close(dt.datetime(2026, 12, 30, 15, 0)) == "2026-12-29"
    assert credit.last_close(dt.datetime(2026, 12, 30, 17, 52)) == "2026-12-30"


def crypto(tmp_path, daily):
    e, rows, day = 1e5, [], dt.date(2026, 12, 30)
    for i, r in enumerate(daily):
        e *= 1 + r
        rows.append({"day": day + dt.timedelta(days=i), "equity": e, "always_long_equity": 1e5})
    (tmp_path / "crypto-trend").mkdir()
    with (tmp_path / "crypto-trend" / "days.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    return review.account("Crypto trend", tmp_path, rows[-1]["day"])


LOSER = [-0.002, 0.001]     # t near -2.6 after 60 days


def test_a_short_losing_run_does_not_fire(tmp_path):
    assert crypto(tmp_path, LOSER * 25)["verdict"] == "KEEP"


def test_a_long_reliable_loser_is_fired(tmp_path):
    got = crypto(tmp_path, LOSER * 40)
    assert (got["verdict"], got["why"]) == ("FIRE", "reliable live loser")


def test_the_loss_limit_fires_at_once(tmp_path):
    got = crypto(tmp_path, [-0.06, -0.06])
    assert got["verdict"] == "FIRE" and not got["funded_account_survives"]


def test_tjr_is_never_fired_without_nico(tmp_path):
    (tmp_path / "tjr-paper").mkdir()
    lines = ["2026-12-30,%s" % r for r in [-1, -0.5] * 25]
    (tmp_path / review.TJR).write_text("date,result_r\n" + "\n".join(lines) + "\n")
    assert review.tjr(tmp_path, dt.date(2026, 12, 30))["verdict"] == "ASK NICO TO FIRE"
