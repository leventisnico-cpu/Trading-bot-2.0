import numpy as np
import pandas as pd
import pytest

from research.alphaledger import prices, system


def frame(close, wiggle=0.001, freq="D"):
    c = pd.Series(close, index=pd.date_range("2020-01-01", periods=len(close), freq=freq), dtype=float)
    o = c.shift().fillna(c.iloc[0])
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + wiggle, "low": np.minimum(o, c) - wiggle, "close": c})


def flat(n, step=0.0005):
    return [1 + step * (-1) ** i for i in range(n)]


def test_snap_back_wins_on_return_and_is_stopped_on_a_run():
    back = system.snap_back(frame(flat(30) + [1.004] + flat(15)))
    assert back.side.iloc[0] == -1 and back.r.iloc[0] > 0
    run = system.snap_back(frame(flat(30) + [1.004 + 0.004 * k for k in range(12)]))
    assert run.side.iloc[0] == -1 and run.r.iloc[0] < -1  # costs come on top of one full loss


def test_snap_back_never_uses_later_prices():
    d = frame(np.cumsum(np.random.default_rng(1).normal(0, .004, 300)) + 5)
    full, cut = system.snap_back(d), system.snap_back(d.iloc[:200])
    done = cut[cut.closed < cut.closed.max()]
    pd.testing.assert_frame_equal(done.reset_index(drop=True), full.iloc[: len(done)].reset_index(drop=True))


def test_breakout_loss_is_one_risk_plus_cost_and_win_is_three():
    day = frame(flat(40, .2), .3)
    start = pd.Timestamp("2020-02-01")
    for path, want in (([100.5, 90], None), ([100.5] + [100.5 + k for k in range(1, 9)], 3)):
        h = frame([100 + .01 * (-1) ** i for i in range(30)] + path, .01, "h")
        h.index = pd.date_range(start, periods=len(h), freq="h")
        r = system.breakout(h, day + 99, .01).r.iloc[0]
        assert (r < -1) if want is None else (2.8 < r < 3)


def test_layering_closed_view_hides_the_open_loss():
    m = frame(flat(30) + list(np.linspace(1, 1.15, 40)))
    acct, _ = system.layering({"X": m})
    assert acct.equity.iloc[-1] < 0.6 < acct.balance.iloc[-1]
    cal = system.month_calendar(acct.balance, acct.equity)
    assert cal.true.min() < -10 and cal.closed_only.min() > -10


def test_halt_ends_the_account_near_its_limit():
    m = frame(flat(30) + list(np.linspace(1, 1.15, 40)))
    acct, _ = system.layering({"X": m}, halt=.10)
    assert acct.equity.iloc[-1] < .9 and len(acct) < len(m)


def test_clean_drops_a_bad_tick():
    d = frame(flat(20))
    d.iloc[10, d.columns.get_loc("close")] = 1.5
    assert len(prices.clean(d, .04)) == 19
    assert prices.clean(d, .04).high.max() < 1.05


def test_summary_counts_a_first_loss_as_a_fall():
    t = pd.DataFrame({"opened": pd.to_datetime(["2020-01-01", "2021-01-01"]),
                      "closed": pd.to_datetime(["2020-02-01", "2021-02-01"]), "r": [-1.0, 1.0]})
    assert system.summary(t)["max_fall_pct"] == pytest.approx(-0.5)


def test_trader_check_separates_hidden_from_visible_losses():
    from research.alphaledger.trader_check import flags
    base = {"equity_pct_of_balance": "100", "style": "breakout with stop", "months": "40"}
    hidden = flags({**base, "max_fall_pct": "-39", "worst_month_pct": "0.1"})
    assert any("hides" in f for f in hidden)
    assert flags({**base, "max_fall_pct": "-7", "worst_month_pct": "-3"}) == []
