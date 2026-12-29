"""The paper loop: limits hold bar by bar, fills are pessimistic, money is never real."""
from __future__ import annotations

import ast
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import paper_loop
from paper_loop.__main__ import main
from paper_loop.broker import EntryOrder, SimBroker
from paper_loop.config import DEFAULT, load_config
from paper_loop.killswitch import KillSwitch
from paper_loop.loop import PaperLoop, merge
from paper_loop.strategy import PlaceholderSweep, Signal, Strategy, load_strategy
from trading_desk import book
from trading_desk.common import NY, Bar, Desk, DeskError

START = datetime(2027, 1, 5, 9, 30, tzinfo=NY)      # a Tuesday
FIVE = timedelta(minutes=5)
FLAT = (100, 100.1, 99.9, 100)


def bars(*rows, start=START):
    return [Bar(start + i * FIVE, *map(float, r)) for i, r in enumerate(rows)]


class Scripted(Strategy):
    """Says what the test tells it to, on the bar the test names."""
    name = "scripted"

    def __init__(self, script):
        self.script = script

    def on_bar(self, symbol, history):
        make = self.script.get((symbol, len(history)))
        return make(symbol, history[-1]) if callable(make) else make


def signal(symbol="SPY", last=None, **kw):
    base = dict(symbol=symbol, direction="long", entry=100.0, trigger="at_or_above", stop=99.0, target=103.0,
                enter_by=START + timedelta(hours=1), exit_by=START + timedelta(hours=3),
                thesis="A scripted signal, used only to test the loop's plumbing.",
                invalidation="A close under the stop.")
    return Signal(**{**base, **kw})


@pytest.fixture
def desk(tmp_path):
    d = Desk(tmp_path / "desk")
    d.init(25_000)
    calendar(d)
    return d


def calendar(d, *events):
    d.path("calendar.json").write_text(json.dumps({
        "verified_from": "2027-01-01T00:00:00-05:00", "verified_through": "2027-02-01T00:00:00-05:00",
        "events": [{"name": n, "timestamp": ts.isoformat(), "impact": "HIGH", "source": "test"} for n, ts in events]}))


def rule(d, old, new):
    text = d.path("rules.toml").read_text()
    assert old in text
    d.path("rules.toml").write_text(text.replace(old, new))


def make(d, script, tmp_path=None, **settings):
    text = DEFAULT.read_text()
    for old, new in settings.pop("config", {}).items():
        assert old in text
        text = text.replace(old, new)
    path = d.path("loop.toml")
    path.write_text(text)
    cfg, rules = load_config(path), d.rules()
    equity = book.account(d, rules, START)["equity"]
    return PaperLoop(d, cfg, Scripted(script), SimBroker(equity, rules, FIVE, **settings))


def play(loop, spy, **others):
    return loop.run(merge({"SPY": spy, **others}, FIVE))


def trades(d):
    return list(book.trades(d).values())


def reasons(d, event):
    return [e.get("reason", "") for e in d.read("events") if e["event"] == event]


# ------------------------------------------------------------ signal to exit
def test_demo_goes_from_signal_to_journal(tmp_path, capsys):
    assert main(["demo", "--home", str(tmp_path / "d")]) == 0
    d = Desk(tmp_path / "d")
    (t,) = trades(d)
    assert t["closed"]["reason"] == "target" and not t["broken_rules"] and not t["closed"]["broken_rules"]
    assert d.rules()["account"]["equity"] == 25_000
    assert [e["event"] for e in d.read("events") if e.get("plan") == t["plan_id"]] == ["order", "entry", "exit"]
    assert "PLACEHOLDER-not-TJR" in d.path("journal", "T0001.md").read_text()
    assert "UNTESTED" in d.path("plans", f"{t['plan_id']}.json").read_text()
    # The same bars twice would count the same trade twice.
    assert main(["demo", "--home", str(tmp_path / "d")]) == 2


def test_stop_exit_loses_no_more_than_the_risk_rule(desk):
    loop = make(desk, {("SPY", 2): signal()})
    play(loop, bars(FLAT, FLAT, (100, 100.2, 99.9, 100), FLAT, (99.5, 99.6, 98.5, 98.8), FLAT))
    (t,) = trades(desk)
    assert t["closed"]["reason"] == "stop" and t["broken_rules"] == []
    assert -25_000 * 0.005 <= t["closed"]["pnl"] < 0
    assert loop.broker.cash == pytest.approx(25_000 + t["closed"]["pnl"], abs=0.01)


def test_short_trades_mirror_longs(desk):
    rule(desk, "allow_short = false", "allow_short = true")
    s = signal(direction="short", trigger="at_or_below", stop=101.0, target=97.0)
    loop = make(desk, {("SPY", 2): s})
    play(loop, bars(FLAT, FLAT, FLAT, (99, 99.2, 96.5, 97), FLAT))
    (t,) = trades(desk)
    assert t["closed"]["reason"] == "target" and t["closed"]["pnl"] > 0 and t["price"] < 100
    assert loop.broker.cash == pytest.approx(25_000 + t["closed"]["pnl"], abs=0.01)


def test_shorts_are_refused_by_default(desk):
    play(make(desk, {("SPY", 2): signal(direction="short", trigger="at_or_below", stop=101.0, target=97.0)}),
         bars(*[FLAT] * 5))
    assert not trades(desk) and "forbid shorts" in reasons(desk, "refused")[0]


# ------------------------------------------------------------ fills
def order(**kw):
    base = dict(id="P1", symbol="SPY", direction="long", shares=10, trigger="at_or_above", price=100.0, limit=100.05,
                stop=99.0, target=102.0, enter_by=START + timedelta(hours=1))
    return EntryOrder(**{**base, **kw})


def sim(desk, *rows, **kw):
    b = SimBroker(25_000, desk.rules(), FIVE)
    b.submit(order(**kw))
    return b, [e for bar in bars(*rows) for e in b.advance("SPY", bar)]


def test_bar_touching_stop_and_target_counts_as_a_stop(desk):
    _, ev = sim(desk, FLAT, (100, 103, 98, 101))
    assert [(e.kind, e.reason) for e in ev] == [("entry", ""), ("exit", "stop")]
    assert ev[1].price < 99


def test_no_target_on_the_entry_bar_but_the_stop_counts(desk):
    assert [e.kind for e in sim(desk, (99.8, 103, 99.7, 102.5))[1]] == ["entry"]
    assert [e.reason for e in sim(desk, (99.8, 100.5, 98.9, 100))[1]] == ["", "stop"]


def test_gap_through_the_stop_fills_at_the_open(desk):
    _, ev = sim(desk, FLAT, (97, 97.5, 96, 97))
    assert ev[1].price < 97


def test_breakout_that_gaps_too_far_is_dropped(desk):
    b, ev = sim(desk, (100.5, 101, 100.4, 100.8))
    assert ev[0].kind == "cancelled" and not b.working() and b.cash == 25_000


def test_limit_entry_needs_a_trade_through_its_price(desk):
    kw = dict(trigger="at_or_below", price=99.5, limit=99.5)
    assert sim(desk, (100, 100.1, 99.5, 100), **kw)[1] == []
    assert sim(desk, (100, 100.1, 99.49, 100), **kw)[1][0].price == 99.5


def test_simulator_will_not_lend_money_or_loosen_a_stop(desk):
    b, _ = sim(desk, FLAT)
    with pytest.raises(DeskError):
        b.submit(order(id="P2", shares=245))
    with pytest.raises(DeskError):
        b.move_stop("P1", 98.0)
    b.move_stop("P1", 99.5)


def test_limit_order_gapped_past_its_stop_is_still_journalled(desk):
    s = signal(trigger="at_or_below", entry=99.8)
    play(make(desk, {("SPY", 2): s}), bars(FLAT, FLAT, (98, 98.5, 97.5, 98), FLAT))
    (t,) = trades(desk)
    assert "filled beyond the stop" in t["broken_rules"] and t["closed"]["reason"] == "stop"
    assert not KillSwitch(desk).reason()


def test_partial_fill_is_journalled_at_its_real_size(desk):
    loop = make(desk, {("SPY", 2): signal()}, max_fill=7)
    play(loop, bars(FLAT, FLAT, FLAT, (101, 103.5, 100.9, 103), FLAT))
    (t,) = trades(desk)
    assert t["shares"] == 7 and t["closed"]["reason"] == "target" and not KillSwitch(desk).reason()


# ------------------------------------------------------------ entries
@pytest.mark.parametrize("at, kw, why", [
    (1, dict(entry=100.0, exit_by=START + timedelta(days=1)), "end-of-day"),
    (30, dict(enter_by=START + timedelta(hours=3), exit_by=START + timedelta(hours=4)), "entry window"),
    (2, dict(stop=99.9, target=100.4), "costs are"),
    (2, dict(symbol="SPY", target=101.0), "Profit target"),
    (2, dict(stop=100.05, target=103.0), "through the stop"),
])
def test_refusals(desk, at, kw, why):
    play(make(desk, {("SPY", at): signal(**kw)}), bars(*[FLAT] * 32))
    assert not trades(desk) and why in reasons(desk, "refused")[0]


def test_plan_must_pass_at_the_worst_allowed_fill(desk):
    # 1.56 after costs at 100.00, but under 1.5 at the 100.05 limit.
    play(make(desk, {("SPY", 2): signal(target=101.76)}), bars(*[FLAT] * 5))
    assert "worst allowed fill" in reasons(desk, "refused")[0]


def test_no_calendar_means_no_trades(desk):
    desk.path("calendar.json").unlink()
    play(make(desk, {("SPY", 2): signal()}), bars(*[FLAT] * 5))
    assert not trades(desk) and "unknown is not quiet" in reasons(desk, "refused")[0]


def test_waiting_entry_is_cancelled_when_a_check_starts_failing(desk):
    # Refused at the signal if unacknowledged, so let the event appear afterwards.
    loop = make(desk, {("SPY", 2): signal(entry=100.5, stop=99.5, target=104.0)})
    feed = merge({"SPY": bars(*[FLAT] * 6)}, FIVE)
    for sym, b in feed[:2]:
        loop.step(sym, b)
    assert loop.broker.working()
    calendar(desk, ("Surprise", START + timedelta(minutes=40)))
    loop.step(*feed[2])
    assert not loop.broker.working() and "Surprise" in reasons(desk, "cancelled")[0]


def test_entry_expires(desk):
    s = signal(entry=100.5, stop=99.5, target=104.0, enter_by=START + timedelta(minutes=15))
    loop = make(desk, {("SPY", 2): s})
    for item in merge({"SPY": bars(*[FLAT] * 6)}, FIVE):
        loop.step(*item)
    assert not loop.broker.working() and "entry window closed" in reasons(desk, "cancelled")[0]


def test_two_waiting_orders_are_counted_together(desk):
    rule(desk, "max_trades_per_day = 2", "max_trades_per_day = 1")
    rule(desk, "max_position_pct = 100.0", "max_position_pct = 40.0")
    later = signal(entry=100.5, stop=99.5, target=104.0)
    loop = make(desk, {("QQQ", 2): signal("QQQ", entry=100.5, stop=99.5, target=104.0), ("SPY", 2): later})
    for item in merge({"SPY": bars(*[FLAT] * 3), "QQQ": bars(*[FLAT] * 3)}, FIVE):
        loop.step(*item)
    assert len(loop.broker.working()) == 1 and "11 Max trades" in reasons(desk, "refused")[0]


def test_one_trade_per_symbol(desk):
    play(make(desk, {("SPY", 2): signal(), ("SPY", 4): signal()}), bars(*[FLAT] * 6))
    assert len(trades(desk)) == 1 and "already in" in reasons(desk, "refused")[0]


# ------------------------------------------------------------ managing
def test_time_exit(desk):
    s = signal(enter_by=START + timedelta(minutes=20), exit_by=START + timedelta(minutes=30))
    play(make(desk, {("SPY", 2): s}), bars(*[FLAT] * 9))
    (t,) = trades(desk)
    assert t["closed"]["reason"] == "time" and t["closed"]["broken_rules"] == []


def test_early_close_day_refuses_a_late_exit(desk):
    loop = make(desk, {("SPY", 2): signal(exit_by=START.replace(hour=14))}, config={"2027-11-26": "2027-01-05"})
    play(loop, bars(*[FLAT] * 5))
    assert "end-of-day" in reasons(desk, "refused")[0]


def test_breakeven_stop(desk):
    loop = make(desk, {("SPY", 2): signal()}, config={"breakeven_at_r = 0.0": "breakeven_at_r = 1.0"})
    play(loop, bars(FLAT, FLAT, FLAT, (100, 101.5, 100, 101.2), (101, 101.1, 99.5, 99.8), FLAT))
    (t,) = trades(desk)
    assert t["closed"]["reason"] == "stop" and t["closed"]["r"] > -0.2


# ------------------------------------------------------------ safety
def loose(desk):
    """Bigger size and a tight daily limit, so an open loss alone can breach it."""
    rule(desk, "daily_loss_limit_pct = 1.0", "daily_loss_limit_pct = 0.3")


def test_open_loss_trips_the_daily_limit_and_the_day_stays_over(desk):
    loose(desk)
    dip = (99.3, 99.4, 99.2, 99.25)
    loop = make(desk, {("SPY", 2): signal(), ("SPY", 8): signal()})
    play(loop, bars(FLAT, FLAT, FLAT, dip, (100, 100.2, 99.9, 100.1), *[FLAT] * 5))
    (t,) = trades(desk)
    assert t["closed"]["reason"] == "halt" and t["closed"]["broken_rules"] == []
    assert "daily loss limit" in reasons(desk, "refused")[0]
    assert not KillSwitch(desk).reason()        # tomorrow is allowed
    # ... and a restart on the same day remembers.
    again = make(desk, {("SPY", 1): signal()})
    again.step("SPY", Bar(START + timedelta(hours=1), 100, 100.1, 99.9, 100))
    assert "daily loss limit" in reasons(desk, "refused")[-1]


def test_drawdown_trips_the_kill_switch_until_a_person_resets_it(desk):
    rule(desk, "max_drawdown_pct = 10.0", "max_drawdown_pct = 0.3")
    loop = make(desk, {("SPY", 2): signal()})
    play(loop, bars(FLAT, FLAT, FLAT, (99.3, 99.4, 99.2, 99.25), FLAT, FLAT))
    assert trades(desk)[0]["closed"]["reason"] == "halt"
    assert "drawdown" in KillSwitch(desk).reason()
    with pytest.raises(DeskError, match="kill switch"):
        make(desk, {})
    with pytest.raises(DeskError):
        KillSwitch(desk).reset(" ", START)
    KillSwitch(desk).reset("Nico", START)
    make(desk, {})


def test_kill_command_flattens_a_running_loop(desk):
    loop = make(desk, {("SPY", 2): signal(), ("SPY", 6): signal()})
    feed = merge({"SPY": bars(*[FLAT] * 8)}, FIVE)
    for item in feed[:4]:
        loop.step(*item)
    assert loop.broker.positions()
    assert main(["kill", "--home", str(desk.home)]) == 0
    for item in feed[4:]:
        loop.step(*item)
    assert len(trades(desk)) == 1 and trades(desk)[0]["closed"]["reason"] == "halt"


def test_unreadable_kill_file_still_stops_trading(desk):
    desk.path("KILL").write_text("{")
    with pytest.raises(DeskError, match="unreadable"):
        make(desk, {})


@pytest.mark.parametrize("bad", [
    lambda *_: 1 / 0, lambda *_: signal(entry=float("nan")), lambda *_: signal("QQQ"), lambda *_: "buy"])
def test_a_broken_strategy_kills_the_loop_and_closes_the_trade(desk, bad):
    loop = make(desk, {("SPY", 2): signal(), ("SPY", 5): bad})
    play(loop, bars(*[FLAT] * 8))
    assert KillSwitch(desk).reason() and trades(desk)[0]["closed"]["reason"] == "halt"
    assert not loop.broker.positions()


def test_broker_and_journal_must_agree(desk):
    loop = make(desk, {("SPY", 2): signal()})
    feed = merge({"SPY": bars(*[FLAT] * 6)}, FIVE)
    for item in feed[:4]:
        loop.step(*item)
    loop.broker._positions.clear()
    loop.step(*feed[4])
    assert "disagree" in KillSwitch(desk).reason()


def test_open_journal_trade_blocks_a_restart(desk):
    book.open_trade(desk, now=START, price=100, shares=1, symbol="SPY", direction="long", stop=99)
    with pytest.raises(DeskError, match="open trades"):
        make(desk, {})


def test_missing_bars_stop_new_trades_for_the_day(desk):
    rows = bars(*[FLAT] * 8)
    play(make(desk, {("SPY", 5): signal()}), rows[:2] + rows[4:])
    assert not trades(desk) and "bars are missing" in reasons(desk, "refused")[0]


def test_a_day_that_starts_late_gets_no_trades(desk):
    play(make(desk, {("SPY", 3): signal()}), bars(*[FLAT] * 6, start=START + FIVE))
    assert not trades(desk) and "bars are missing" in reasons(desk, "refused")[0]


def test_trade_left_open_when_the_data_ends_is_not_called_a_halt(desk):
    play(make(desk, {("SPY", 2): signal()}), bars(*[FLAT] * 5))
    assert trades(desk)[0]["closed"]["reason"] == "data_end" and not KillSwitch(desk).reason()


def test_out_of_order_bars_kill_the_loop(desk):
    loop = make(desk, {})
    a, b = bars(FLAT, FLAT)
    loop.step("SPY", b)
    loop.step("SPY", a)
    assert "out of order" in KillSwitch(desk).reason()


# ------------------------------------------------------------ real money is impossible
def test_only_the_simulator_is_accepted(desk):
    class Other(SimBroker):
        pass
    with pytest.raises(DeskError, match="simulated money only"):
        PaperLoop(desk, load_config(), PlaceholderSweep(), Other(1, desk.rules(), FIVE))


def test_package_imports_nothing_that_could_reach_a_broker():
    allowed = {"__future__", "abc", "argparse", "collections", "dataclasses", "datetime", "importlib", "json", "math",
               "os", "pathlib", "sys", "tomllib", "trading_desk"}
    for path in Path(paper_loop.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            assert {n.split(".")[0] for n in names} <= allowed, path


@pytest.mark.parametrize("old, new", [
    ('mode = "simulated"', 'mode = "live"'), ("bar_minutes = 5", "bar_minutes = 5\nlive = true"),
    ('flat_by = "15:55"', 'flat_by = "16:30"'), ("max_chase_bps = 5.0", "max_chase_bps = nan")])
def test_bad_config_is_refused(tmp_path, old, new):
    text = DEFAULT.read_text()
    assert old in text
    (tmp_path / "c.toml").write_text(text.replace(old, new))
    with pytest.raises(DeskError):
        load_config(tmp_path / "c.toml")


# ------------------------------------------------------------ strategy plug-in
def test_strategy_loading():
    assert isinstance(load_strategy("placeholder"), PlaceholderSweep)
    assert isinstance(load_strategy("paper_loop.strategy:PlaceholderSweep"), PlaceholderSweep)
    for bad in ("nope", "json:loads", "paper_loop.strategy:Strategy"):
        with pytest.raises(DeskError):
            load_strategy(bad)


def test_wrong_bar_size_is_refused():
    with pytest.raises(DeskError, match="apart"):
        merge({"SPY": bars(FLAT, FLAT)}, timedelta(minutes=1))
