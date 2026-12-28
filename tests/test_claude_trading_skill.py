"""The claude-trading skill's desk: limits must hold, and gaps must fail closed."""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "claude-trading"
sys.path.insert(0, str(SKILL / "scripts"))

import desk as cli  # noqa: E402
from trading_desk import alerts, book, market, planner, replay  # noqa: E402
from trading_desk.common import NY, Bar, Bars, Desk, DeskError, load_bars  # noqa: E402

NOW = datetime(2027, 1, 4, 10, 0, tzinfo=NY)   # a Monday


def iso(**delta):
    return (NOW + timedelta(**delta)).isoformat()


@pytest.fixture
def desk(tmp_path):
    d = Desk(tmp_path / "desk")
    d.init()
    set_rule(d, "equity = 0 ", "equity = 100000 ")
    set_calendar(d, [])
    return d


def set_rule(d, old, new):
    path = d.path("rules.toml")
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def set_calendar(d, events, through=None):
    d.path("calendar.json").write_text(json.dumps({
        "verified_from": iso(days=-2), "verified_through": through or iso(days=40), "events": events}))


def event(name="CPI", impact="HIGH", **delta):
    return {"name": name, "timestamp": iso(**delta), "impact": impact, "source": "https://example.com"}


def plan(**kw):
    base = {"symbol": "SPY", "direction": "long", "entry": {"price": 100.0, "trigger": "at_or_above"},
            "stop": 98.0, "target": 105.0, "enter_by": iso(hours=6), "exit_by": iso(days=10),
            "thesis": "Breakout after a long quiet range, with late sellers forced to cover.",
            "invalidation": "A close back inside the range.", "setup": {"name": "breakout", "lookback": 20},
            "acknowledged_events": []}
    return {**base, **kw}


def judge(d, p, now=NOW):
    rules = d.rules()
    return planner.evaluate(p, rules, book.account(d, rules, now), planner.load_calendar(d), now)


def failed(result):
    return {int(c["check"].split()[0]) for c in result["checks"] if not c["ok"]}


def losing_trade(d, now=NOW, price=97.0, shares=100):
    t = book.open_trade(d, now=now, price=100, shares=shares, symbol="SPY", direction="long", stop=98)
    return book.close_trade(d, t["id"], now=now + timedelta(minutes=5), price=price, reason="stop")


# ------------------------------------------------------------- the 12 checks
def test_good_plan_passes_all_twelve(desk):
    res = judge(desk, plan())
    assert len(res["checks"]) == 12
    assert failed(res) == set()
    assert res["verdict"] == "PAPER-GO"


@pytest.mark.parametrize("change, check", [
    ({"symbol": "GME"}, 1),
    ({"direction": "short", "stop": 102.0, "target": 95.0}, 2),
    ({"enter_by": iso(hours=-1)}, 3),
    ({"entry": {"price": float("nan"), "trigger": "at_or_above"}}, 3),
    ({"stop": 101.0}, 4),
    ({"target": 101.0}, 5),
    ({"shares": 5000}, 6),
    ({"exit_by": iso(days=90)}, 7),
    ({"thesis": "it goes up"}, 8),
    ({"setup": {}}, 8),
])
def test_each_flaw_is_caught(desk, change, check):
    res = judge(desk, plan(**change))
    assert check in failed(res)
    assert res["verdict"] == "NO-GO"


def test_empty_plan_is_refused_not_crashed(desk):
    res = judge(desk, {})
    assert res["verdict"] == "NO-GO" and len(res["checks"]) == 12


def test_unset_equity_refuses(desk):
    set_rule(desk, "equity = 100000 ", "equity = 0 ")
    assert 6 in failed(judge(desk, plan()))


def test_size_keeps_loss_with_costs_inside_budget(desk):
    rules = desk.rules()
    for equity in (3000, 10_000, 250_000):
        n = planner.max_shares(rules, equity, 100, 98)
        def loss(k):
            return 2 * k + planner.round_trip_cost(rules, k, 100)
        assert n > 0 and loss(n) <= equity * 0.005 + 1e-6 < loss(n + 1)


def test_tiny_account_gets_no_size(desk):
    assert planner.max_shares(desk.rules(), 300, 100, 98) == 0


def test_news_unknown_calendar_fails(desk):
    desk.path("calendar.json").unlink()
    assert 9 in failed(judge(desk, plan()))
    set_calendar(desk, [], through=iso(days=3))    # ends before exit_by
    assert 9 in failed(judge(desk, plan()))


def test_news_event_needs_acknowledgement_and_blackout_overrides_it(desk):
    set_calendar(desk, [event(days=2)])
    assert 9 in failed(judge(desk, plan()))
    assert 9 not in failed(judge(desk, plan(acknowledged_events=["CPI"])))
    set_calendar(desk, [event(minutes=-10)])
    assert 9 in failed(judge(desk, plan(acknowledged_events=["CPI"])))


# ------------------------------------------------------------- daily limits
def test_max_trades_per_day_and_reset(desk):
    for _ in range(2):
        losing_trade(desk, price=101)
    assert 11 in failed(judge(desk, plan()))
    tomorrow = NOW + timedelta(days=1)
    p = plan(enter_by=(tomorrow + timedelta(hours=2)).isoformat())
    assert 11 not in failed(judge(desk, p, tomorrow))


def test_daily_goal_stops_trading(desk):
    losing_trade(desk, price=115)
    assert 10 in failed(judge(desk, plan()))


def test_daily_loss_limit_stops_trading(desk):
    losing_trade(desk, price=89)
    assert 12 in failed(judge(desk, plan()))


def test_drawdown_stops_trading_on_later_days(desk):
    losing_trade(desk, now=NOW - timedelta(days=5), price=80, shares=600)
    assert 12 in failed(judge(desk, plan()))


def test_open_trades_share_one_risk_and_exposure_cap(desk):
    book.open_trade(desk, now=NOW, price=100, shares=450, symbol="QQQ", direction="long", stop=98)
    small = judge(desk, plan(shares=100))           # 200 more risk: over the 1% cap
    assert 12 in failed(small)
    assert "open risk" in small["checks"][11]["detail"]


# ------------------------------------------------------------- journal and stats
def test_breaking_the_plan_is_recorded_not_hidden(desk):
    saved = planner.save_plan(desk, plan(), NOW, book.account(desk, desk.rules(), NOW), "")
    t = book.open_trade(desk, now=NOW, price=100, shares=5000, plan_id=saved["id"])
    assert any("Trade size" in b for b in t["broken_rules"])
    with pytest.raises(DeskError):
        book.open_trade(desk, now=NOW, price=100, shares=1, plan_id=saved["id"])


def test_trade_lifecycle_moves_alerts_and_writes_page(desk):
    saved = planner.save_plan(desk, plan(), NOW, book.account(desk, desk.rules(), NOW), "")
    alerts.for_plan(desk, saved, NOW)
    t = book.open_trade(desk, now=NOW, price=100, shares=saved["plan"]["shares"], plan_id=saved["id"])
    assert t["broken_rules"] == []
    live = alerts.active(desk).values()
    assert {a["value"] for a in live} == {98.0, 105.0, None}
    c = book.close_trade(desk, t["id"], now=NOW + timedelta(days=1), price=105, reason="target", fees=2)
    assert c["pnl"] == pytest.approx(5 * t["shares"] - 2)
    assert c["r"] == pytest.approx(c["pnl"] / (2 * t["shares"]), abs=1e-4)
    assert alerts.active(desk) == {}
    page = desk.path("journal", f"{t['id']}.md").read_text()
    for heading in ("Journal entry", "Chart screenshot", "Rule check", "What worked", "What to repeat", "New ideas"):
        assert f"## {heading}" in page
    with pytest.raises(DeskError):
        book.close_trade(desk, t["id"], now=NOW + timedelta(days=2), price=105, reason="target")


def test_stats_refuse_to_flatter_a_small_sample(desk):
    for _ in range(5):
        losing_trade(desk, price=110)
    s = book.analytics(desk)
    assert s["trades"] == 5 and s["rules_followed_pct"] == 0
    assert "too few" in s["reading"] and "not enough data" in s["best_time"]


def test_corrupt_log_halts(desk):
    losing_trade(desk)
    with open(desk.path("trades.jsonl"), "a") as f:
        f.write('{"event": "clo')
    with pytest.raises(DeskError, match="corrupt"):
        book.account(desk, desk.rules(), NOW)


# ------------------------------------------------------------- alerts
def quote(price, prev=100.0, **age):
    return {"SPY": {"price": price, "prev_close": prev, "asof": iso(**(age or {"minutes": -1}))}}


def test_alert_fires_once(desk):
    alerts.add(desk, NOW, kind="above", symbol="SPY", value=101, label="x")
    assert alerts.check(desk, quote(100.5), NOW)["fired"] == []
    assert len(alerts.check(desk, quote(101), NOW)["fired"]) == 1
    assert alerts.check(desk, quote(102), NOW)["fired"] == []


@pytest.mark.parametrize("quotes", [{}, quote(105, hours=-3), quote(105, hours=3), quote(None)])
def test_unusable_quote_is_reported_and_alert_stays_armed(desk, quotes):
    alerts.add(desk, NOW, kind="above", symbol="SPY", value=101, label="x")
    res = alerts.check(desk, quotes, NOW)
    assert res["fired"] == [] and len(res["not_checked"]) == 1
    assert len(alerts.active(desk)) == 1


def test_move_time_and_expiry_alerts(desk):
    alerts.add(desk, NOW, kind="move_pct", symbol="SPY", value=1, label="move")
    alerts.add(desk, NOW, kind="time", at=iso(minutes=-1), label="open")
    alerts.add(desk, NOW, kind="above", symbol="SPY", value=90, label="old", expires=iso(minutes=-1))
    res = alerts.check(desk, quote(98.9), NOW)
    assert {f["label"] for f in res["fired"]} == {"move", "open"}
    assert len(res["expired"]) == 1


def test_no_entry_alert_for_a_no_go(desk):
    saved = planner.save_plan(desk, plan(symbol="GME"), NOW, book.account(desk, desk.rules(), NOW), "")
    with pytest.raises(DeskError):
        alerts.for_plan(desk, saved, NOW)


# ------------------------------------------------------------- replay
def series(closes, spread=0.0):
    rows, prev = [], closes[0]
    for i, c in enumerate(closes):
        rows.append(Bar(datetime(2000, 1, 1, tzinfo=NY) + timedelta(days=i), prev,
                        max(prev, c) + spread, min(prev, c) - spread, c))
        prev = c
    return rows


def walk(n, seed, drift=0.0):
    rng, x, out = random.Random(seed), 100.0, []
    for _ in range(n):
        x *= 1 + rng.gauss(drift, 0.01)
        out.append(x)
    return out


@pytest.mark.parametrize("setup", [{"name": "breakout", "lookback": 10},
                                   {"name": "pullback", "lookback": 20, "down_bars": 2}])
def test_signals_cannot_see_the_future(setup):
    closes = walk(400, 1)
    for sign in (1, -1):
        full = replay.signals(series(closes), setup, sign)
        assert full
        for cut in range(100, 400):       # knowing only the past gives the same signals
            assert replay.signals(series(closes[:cut]), setup, sign) == [i for i in full if i < cut]


def bar(day, o, h, l, c):
    return Bar(datetime(2020, 1, day, tzinfo=NY), o, h, l, c)


def test_fills_are_pessimistic():
    signal = bar(1, 100, 100, 100, 100)
    both = [signal, bar(2, 100, 110, 90, 105)]
    assert replay.simulate(both, 0, 1, .02, .04, 5, 0, 0)["why"] == "stop"
    gap = [signal, bar(2, 100, 101, 99, 100), bar(3, 90, 91, 89, 90)]
    t = replay.simulate(gap, 0, 1, .02, .04, 5, 0, 0)
    assert t["why"] == "stop (gap)" and t["r"] == pytest.approx(-5)
    short = replay.simulate([signal, bar(2, 100, 101, 95, 96)], 0, -1, .02, .04, 5, 0, 0)
    assert short["why"] == "target" and short["r"] == pytest.approx(2)
    assert replay.simulate(gap[:2], 0, 1, .02, .04, 5, 0, 0) is None    # unresolved, not a result


def run(desk, rows, setup, trials=1, close_only=False):
    return replay.run(Bars(rows, close_only, False), symbol="SPY", direction="long", setup=setup, stop_pct=.02,
                      target_pct=.04, max_bars=5, rules=desk.rules(), trials=trials)


def test_gate_rejects_noise_and_drift(desk):
    for seed, drift in ((2, 0.0), (3, 0.002)):
        res = run(desk, series(walk(4000, seed, drift), .2), {"name": "breakout", "lookback": 10})
        assert res["trades"] >= 100 and res["verdict"] == "NOT PROVEN"


def edge_rows():
    """A slow drift down, then a new high that is always followed by a jump."""
    closes = []
    for _ in range(150):
        closes += [100 - k / 100 for k in range(40)] + [101, 103, 106, 106]
    return series(closes)


def test_gate_can_pass_a_real_edge_but_not_on_closes_alone(desk):
    setup = {"name": "breakout", "lookback": 5}
    good = run(desk, edge_rows(), setup)
    assert good["verdict"] == "PASSED", good["reasons"]
    assert run(desk, edge_rows(), setup, close_only=True)["verdict"] == "NOT PROVEN"
    assert run(desk, edge_rows(), {"name": "every_bar"})["verdict"] == "NOT PROVEN"


def test_each_new_variant_raises_the_bar(desk):
    bars = Bars(series(walk(1500, 4), .2), False, False)
    kw = dict(symbol="SPY", direction="long", stop_pct=.02, target_pct=.04, max_bars=5)
    first = replay.run_logged(desk, bars, NOW, setup={"name": "breakout", "lookback": 10}, **kw)
    again = replay.run_logged(desk, bars, NOW, setup={"name": "breakout", "lookback": 10}, **kw)
    assert again["trials"] == 1
    assert again["last_signal"] and isinstance(again["signal_on_latest_bar"], bool)
    replay.run_logged(desk, bars, NOW, setup={"name": "breakout", "lookback": 11}, **kw)
    last = replay.run_logged(desk, bars, NOW, setup={"name": "breakout", "lookback": 10}, **kw)
    assert last["trials"] == 2 and last["lower_bound_r"] < first["lower_bound_r"]


def test_evidence_only_matches_the_same_idea(desk):
    p = plan()
    assert "UNTESTED" in replay.evidence_for(desk, p, NOW)
    replay.run_logged(desk, Bars(series(walk(1500, 4), .2), False, False), NOW, **replay.plan_params(p, NOW))
    assert replay.evidence_for(desk, p, NOW).startswith("NOT PROVEN")
    assert "UNTESTED" in replay.evidence_for(desk, plan(target=120.0), NOW)
    assert "not mechanical" in replay.evidence_for(desk, plan(setup={"name": "vibes"}), NOW)


# ------------------------------------------------------------- price files
def test_daily_stamps_keep_their_session_date(tmp_path):
    """Astral stamps recent daily bars 02:00 UTC: New York conversion moved them back a day."""
    f = tmp_path / "p.csv"
    f.write_text("timestamp,open,high,low,close\n2026-12-18T05:00:00+0000,1,1,1,1\n"
                 "2026-12-21T02:00:00+0000,1,1,1,1\n")
    assert [b.ts.date().isoformat() for b in load_bars(f).rows] == ["2026-12-18", "2026-12-21"]


@pytest.mark.parametrize("rows", [
    "2026-01-02,1,1,1,1\n2026-01-01,1,1,1,1\n",
    "2026-01-01,1,1,1,1\n2026-01-02,1,1,1,nan\n",
    "2026-01-01,1,1,1,1\n2026-01-02,5,2,1,1\n",
])
def test_bad_price_files_are_refused(tmp_path, rows):
    f = tmp_path / "p.csv"
    f.write_text("date,open,high,low,close\n" + rows)
    with pytest.raises(DeskError):
        load_bars(f)


# ------------------------------------------------------------- market agents
def test_movers_scale_by_prior_volatility():
    closes = [100 * (1.001 if i % 2 else 1) for i in range(80)] + [105]
    top = market.movers(Bars(series(closes), False, False), top=1)[0]
    assert top["move_pct"] > 4 and top["times_normal"] > 10


def test_scan_skips_stale_quotes(desk):
    quotes = {**quote(102), "QQQ": {"price": 99, "prev_close": 100, "asof": iso(days=-1)}}
    res = market.scan(quotes, ["SPY", "QQQ", "IWM"], NOW, {})
    assert [r["symbol"] for r in res["ranked"]] == ["SPY"]
    assert {s["symbol"] for s in res["skipped"]} == {"QQQ", "IWM"}


def test_big_money_never_guesses_direction():
    rec = {"source": "darkpool", "who": "?", "symbol": "SPY", "action": "quiet buying", "trade_date": "2027-01-02",
           "disclosed_date": "2027-01-02", "url": "https://example.com"}
    old = {**rec, "source": "13F", "action": "added", "trade_date": "2026-09-30", "disclosed_date": "2026-11-14"}
    out = market.big_money([old, rec, {**rec, "symbol": "TSLA"}], ["SPY"], NOW.date())
    assert [r["action"] for r in out] == ["unknown direction", "added"]
    assert out[1]["days_to_disclosure"] == 45 and out[1]["use"].startswith("stale")
    with pytest.raises(DeskError):
        market.big_money([{**rec, "disclosed_date": "2028-01-01"}], ["SPY"], NOW.date())


# ------------------------------------------------------------- packaging and CLI
def test_example_plan_and_exit_codes(desk, tmp_path, capsys):
    args = ["--home", str(desk.home), "--now", NOW.isoformat()]
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text((SKILL / "assets" / "plan.example.json").read_text())
    bad.write_text(json.dumps(plan(symbol="GME")))
    assert cli.main(["plan", str(good), *args]) == 0
    assert cli.main(["plan", str(bad), *args]) == 1
    assert cli.main(["plan", str(tmp_path / "none.json"), *args]) == 2
    assert "PAPER-GO" in capsys.readouterr().out
    for cmd in (["brief"], ["stats"], ["calendar", "week"], ["alert", "list"], ["journal", "list"]):
        assert cli.main([*cmd, *args]) == 0


@pytest.mark.parametrize("cmd", [
    ["alert", "pine"], ["alert", "from-plan"], ["alert", "add"], ["alert", "cancel"], ["calendar", "set"],
    ["journal", "open"], ["journal", "close"], ["journal", "open", "--plan", "../rules", "--price", "1", "--shares", "1"],
])
def test_missing_arguments_are_refused_not_crashed(desk, cmd):
    assert cli.main([*cmd, "--home", str(desk.home)]) == 2


def test_incomplete_saved_plan_cannot_be_traded(desk):
    saved = planner.save_plan(desk, {"symbol": "SPY"}, NOW, book.account(desk, desk.rules(), NOW), "")
    assert saved["verdict"] == "NO-GO"
    with pytest.raises(DeskError, match="incomplete"):
        book.open_trade(desk, now=NOW, price=100, shares=1, plan_id=saved["id"])


def test_init_keeps_rules_and_hides_the_desk_from_git(desk):
    assert desk.init() is False
    assert desk.rules()["account"]["equity"] == 100000
    assert desk.path(".gitignore").read_text() == "*\n"


def test_init_equity(tmp_path):
    assert cli.main(["init", "--equity", "25000", "--home", str(tmp_path)]) == 0
    assert Desk(tmp_path).rules()["account"]["equity"] == 25000


def test_missing_rule_is_refused(desk):
    set_rule(desk, "max_trades_per_day = 2\n", "")
    with pytest.raises(DeskError, match="max_trades_per_day"):
        desk.rules()
