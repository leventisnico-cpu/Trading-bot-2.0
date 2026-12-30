"""boss/: the practice account waits for complete signals, and the go-live review follows its checkpoints."""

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


def trades(results, rules=1, placed="yes", per_day=5):
    """One trade per result in R, risking $500 each."""
    day = dt.date(2027, 1, 1)
    return [{"closed_utc": "%sT%02d:00:00Z" % (day + dt.timedelta(days=i // per_day), i % per_day),
             "pnl_usd": str(500 * x), "risk_usd": "500", "rules": str(rules), "on_tradingview": placed}
            for i, x in enumerate(results)]


WINNER = [1.5, -1, 1.5, -1, 1.5, 1.5, -1, 1.5, -1, -1]     # +0.25R, days of +2.5R and 0R


def test_no_verdict_between_checkpoints():
    assert review.review(trades(WINNER * 9))["verdict"] == "KEEP TRADING"


def test_a_clear_winner_passes_every_point():
    got = review.review(trades(WINNER * 10))
    assert got["verdict"] == "PASSED" and all(got["points"].values())


def test_a_later_loss_does_not_reopen_a_passed_checkpoint_and_a_later_win_does_not_rescue_a_drop():
    assert review.review(trades(WINNER * 10 + [-1] * 20))["verdict"] == "PASSED"
    assert review.review(trades([-1, -1, 1.5, -1, -1, 1.5, -1, -1, 1.5, -1] * 10 + [1.5] * 200))["verdict"] == "DROP"


def test_no_edge_is_dropped_at_the_second_checkpoint():
    flat = [1, -1, 1, -1, 1, -1, 1, -1, 1, -1]
    assert review.review(trades(flat * 15))["verdict"] == "KEEP TRADING"
    assert review.review(trades(flat * 20))["verdict"] == "DROP"


def test_a_change_of_rules_restarts_the_count_and_raises_the_bar():
    got = review.review(trades(WINNER * 10) + trades(WINNER, rules=2))
    assert (got["rules"], got["trades"], got["verdict"]) == (2, 10, "KEEP TRADING")
    assert review.BARS[0] < review.BARS[1] < review.BARS[2]


def test_trades_worked_out_afterwards_do_not_prove_we_can_place_them():
    got = review.review(trades(WINNER * 10, placed="no"))
    assert got["verdict"] == "PASSED" and not got["points"]["5 enough trades really placed"]


def test_one_day_past_the_daily_limit_fails_the_firm_point():
    got = review.review(trades([-2.2] * 5 + WINNER * 10))
    assert not got["points"]["3 inside the firm's limits"]


def test_the_firm_test_is_likely_for_a_winner_and_rare_for_a_loser():
    assert review.chance([1.0, -0.5]) > 0.9
    assert review.chance([0.5, -0.6]) < 0.1
