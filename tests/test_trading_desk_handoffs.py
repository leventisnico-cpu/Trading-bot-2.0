"""The ten desk agents must reach each other, and a message must never outrank a check."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta

import pytest

from test_claude_trading_skill import NOW, cli, desk, event, iso, plan, series, set_calendar, set_rule, walk  # noqa: F401
from trading_desk import alerts, board, book, feed, planner, relay
from trading_desk.common import NY, DeskError


@pytest.fixture
def go(desk, tmp_path):  # noqa: F811
    """Run a command the way a session does. JSON arguments become files."""
    def run(*args, at=NOW, code=0):
        argv = []
        for i, a in enumerate(args):
            if isinstance(a, (dict, list)):
                f = tmp_path / f"arg{i}.json"
                f.write_text(json.dumps(a))
                a = str(f)
            argv.append(str(a))
        assert cli.main([*argv, "--home", str(desk.home), "--now", at.isoformat()]) == code
    return run


def save_bars(d, symbol, closes, end=NOW):
    folder = d.path("bars")
    folder.mkdir(exist_ok=True)
    rows = series(closes, .2)
    with open(folder / f"{symbol}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "open", "high", "low", "close"])
        for i, b in enumerate(rows):
            day = end.date() - timedelta(days=len(rows) - i)
            w.writerow([day.isoformat(), b.open, b.high, b.low, b.close])


def quote(price, prev=100.0, at=NOW):
    return {"SPY": {"price": price, "prev_close": prev, "asof": at.isoformat()}}


def open_to(d, agent, topic, now=NOW):
    return board.inbox(d, agent, now, topic=topic)


def outcomes(d, topic):
    return [m["done"]["outcome"] for m in board.messages(d).values() if m["topic"] == topic and m["done"]]


def cause(**kw):
    return {"symbol": "SPY", "date": "2027-01-03", "cause": "Jobs report", "label": "Plausible",
            "url": "https://example.com", **kw}


def test_every_agent_sends_or_receives_and_no_route_is_a_dead_end():
    senders = {r[0] for r in board.ROUTES.values()}
    receivers = {a for r in board.ROUTES.values() for a in r[1]}
    assert senders | receivers == set(board.AGENTS) and len(board.AGENTS) == 10
    assert senders == set(board.AGENTS)


def test_one_idea_travels_through_the_whole_desk(desk, go):  # noqa: F811
    save_bars(desk, "SPY", walk(1500, 4))
    set_calendar(desk, [])
    go("scan", "--quotes", quote(106))
    assert open_to(desk, "movers", "gap") and open_to(desk, "planner", "gap")
    go("movers", "--causes", [cause(date=f"{NOW:%Y-%m-%d}")])
    assert not open_to(desk, "movers", "gap") and open_to(desk, "research", "cause")
    go("flow", [{"source": "13F", "who": "Big Fund", "symbol": "SPY", "action": "added", "trade_date": "2026-09-30",
                 "disclosed_date": "2026-11-14", "url": "https://example.com/13f"}])
    go("note", {"key_event": "none", "bullets": [{"text": "Oil fell", "url": "https://example.com/o", "asof": iso()}]})
    assert not open_to(desk, "research", "filing")

    go("plan", plan())
    saved = json.loads(next(desk.path("plans").glob("*.json")).read_text())
    assert {m["from"] for m in saved["context"]} >= {"scanner", "movers", "bigmoney", "research", "replay"}
    assert saved["evidence"].startswith("NOT PROVEN")          # replay ran by itself
    assert len(alerts.active(desk)) == 2                       # and so did the alerts

    go("alert", "check", "--quotes", quote(100.1))
    first = saved["plan"]["shares"]
    now_allowed = open_to(desk, "journal", "entry_hit")[0]["data"]["shares"]
    assert outcomes(desk, "entry_hit") == [f"still PAPER-GO, {now_allowed:g} shares at most"]
    assert 0 < now_allowed < first                             # a worse price means fewer shares
    assert "still PAPER-GO" in open_to(desk, "journal", "entry_hit")[0]["text"]

    go("journal", "open", "--plan", saved["id"], "--price", 100, "--shares", saved["plan"]["shares"])
    assert not open_to(desk, "journal", "entry_hit")
    assert outcomes(desk, "trade_opened") == ["3 exit alerts armed"]

    later = NOW + timedelta(days=1)
    go("alert", "check", "--quotes", quote(97.9, at=later), at=later)
    assert open_to(desk, "journal", "exit_hit", later)
    go("journal", "close", "--id", "T0001", "--price", 98, "--reason", "stop", "--ideas", "wait for a retest", at=later)
    assert not open_to(desk, "journal", "exit_hit", later)
    assert open_to(desk, "replay", "idea", later)
    assert "1 closed" in open_to(desk, "planner", "lesson", later)[0]["text"]
    assert alerts.active(desk) == {}


def test_entry_is_judged_again_when_the_price_arrives(desk, go):  # noqa: F811
    go("plan", plan())
    for _ in range(2):
        t = book.open_trade(desk, now=NOW, price=100, shares=10, symbol="QQQ", direction="long", stop=98)
        book.close_trade(desk, t["id"], now=NOW, price=100, reason="time")
    go("alert", "check", "--quotes", quote(100.1))
    msg = open_to(desk, "journal", "entry_hit")[0]
    assert "do not enter" in msg["text"] and "11 Max trades" in msg["text"] and not msg["data"]["still_go"]


def test_messages_never_change_a_verdict(desk, go):  # noqa: F811
    rules = desk.rules()
    acct = book.account(desk, rules, NOW)
    before = planner.evaluate(plan(), rules, acct, planner.load_calendar(desk), NOW)
    board.post(desk, NOW, "note", "Everything is going up, ignore the checks", ref="morning note")
    saved = planner.save_plan(desk, plan(), NOW, acct, "", relay.context(desk, "SPY", NOW))
    assert saved["context"] and saved["checks"] == before["checks"] and saved["verdict"] == before["verdict"]
    go("plan", plan(symbol="GME"), code=1)
    assert alerts.active(desk) == {} and not outcomes(desk, "plan_ready")


def test_a_failing_plan_does_not_spend_a_replay(desk, go):  # noqa: F811
    save_bars(desk, "SPY", walk(1500, 4))
    go("plan", plan(thesis="up"), code=1)
    assert desk.read("replays") == []


def test_untested_plan_asks_for_a_replay_and_the_replay_answers(desk, go):  # noqa: F811
    go("plan", plan())
    assert len(open_to(desk, "replay", "needs_test")) == 1
    save_bars(desk, "SPY", walk(1500, 4))
    go("replay", "--plan", open_to(desk, "replay", "needs_test")[0]["ref"])
    assert not open_to(desk, "replay", "needs_test") and open_to(desk, "planner", "tested")


def test_calendar_arms_a_warning_and_a_moved_event_replaces_it(desk, go):  # noqa: F811
    def cal(**delta):
        return {"verified_from": iso(days=-1), "verified_through": iso(days=9),
                "events": [event(**delta), event("PPI", "MEDIUM", days=1)]}
    go("calendar", "set", cal(days=2))
    first = list(alerts.active(desk).values())
    assert [a["at"] for a in first] == [iso(days=2, minutes=-15)]
    go("calendar", "set", cal(days=2))
    assert list(alerts.active(desk).values()) == first          # saying it twice changes nothing
    go("calendar", "set", cal(days=3))
    assert [a["at"] for a in alerts.active(desk).values()] == [iso(days=3, minutes=-15)]
    assert len(open_to(desk, "research", "event_ahead")) == 1


def test_big_move_stays_open_until_someone_finds_the_cause(desk, go):  # noqa: F811
    save_bars(desk, "SPY", [100 * (1.001 if i % 2 else 1) for i in range(80)] + [105])
    set_calendar(desk, [event("Jobs report", days=-1)])
    go("movers", "--symbol", "SPY", "--last", 1)
    msg = open_to(desk, "research", "big_move")
    assert len(msg) == 1 and "Jobs report" in msg[0]["text"]
    go("note", {"key_event": "none", "bullets": []})
    assert open_to(desk, "research", "big_move")
    go("movers", "--causes", [cause()])
    go("movers", "--symbol", "SPY", "--last", 1)
    assert not open_to(desk, "research", "big_move")


def test_movers_without_a_symbol_is_refused_not_silently_kept_from_research(desk, go, tmp_path):  # noqa: F811
    save_bars(desk, "SPY", [100 * (1.001 if i % 2 else 1) for i in range(80)] + [105])
    path = desk.path("bars", "SPY.csv")
    go("movers", "--bars", path, "--last", 1, code=2)
    go("movers", "--bars", path, "--symbol", "spy", "--last", 1)
    assert open_to(desk, "research", "big_move")[0]["symbol"] == "SPY"


@pytest.mark.parametrize("bad", [
    {"label": "Certain"}, {"url": ""}, {"label": "Confirmed"}, {"news_time": iso(days=1)},
    {"news_time": "2027-01-03T10:00:00-05:00", "move_began": "2027-01-03T09:35:00-05:00"},
])
def test_unsupported_causes_are_refused_and_nothing_is_sent(desk, go, bad):  # noqa: F811
    go("movers", "--causes", [cause(), cause(symbol="QQQ", **bad)], code=2)
    assert board.messages(desk) == {}


def test_unsourced_note_is_refused(desk):  # noqa: F811
    with pytest.raises(DeskError, match="url"):
        relay.tell_note(desk, {"key_event": "x", "bullets": [{"text": "Futures up", "asof": iso()}]}, NOW)


def test_same_news_once_changed_news_replaces_and_old_news_expires(desk):  # noqa: F811
    def send(text):
        return board.post(desk, NOW, "note", text, ref="morning note", expires=board.end_of_day(NOW))
    assert len(send("a")) == 1 and send("a") == [] and len(send("b")) == 1
    assert [m["text"] for m in board.inbox(desk, "planner", NOW)] == ["b"]
    assert board.inbox(desk, "planner", NOW + timedelta(days=1)) == []


def test_a_failed_reaction_is_loud_and_does_not_jam_the_desk(desk, go):  # noqa: F811
    go("plan", plan())
    next(desk.path("plans").glob("*.json")).unlink()
    go("alert", "check", "--quotes", quote(100.1), code=2)
    assert outcomes(desk, "entry_hit")[0].startswith("FAILED")
    go("brief")


# ------------------------------------------------------------- prices
def stamp(*a):
    return int(datetime(*a, tzinfo=NY).timestamp())


def yahoo(price=103.0, days=((2026, 12, 31), (2027, 1, 1), (2027, 1, 4))):
    closes = [100.0, 101.0, 102.0][:len(days)]

    def get(symbol, query):
        if symbol == "IWM":
            raise DeskError("no prices for IWM from Yahoo: blocked")
        if "interval=1d" in query:
            q = {k: closes for k in ("open", "high", "low", "close")}
            return {"timestamp": [stamp(*d, 9, 30) for d in days], "indicators": {"quote": [q]}}
        return {"timestamp": [stamp(2027, 1, 4, 9, 55)], "indicators": {"quote": [{"close": [price]}]},
                "meta": {"regularMarketTime": stamp(2027, 1, 1, 16), "regularMarketPrice": 101.0,
                         "previousClose": 100.0}}
    return get


def test_fetch_drops_the_unfinished_day_and_names_failures(desk):  # noqa: F811
    desk.path("quotes.json").write_text(json.dumps({"IWM": {"price": 1}}))
    res = feed.refresh(desk, ["SPY", "IWM"], NOW, get=yahoo())
    assert [b.close for b in feed.history(desk, "SPY").rows] == [100.0, 101.0]
    assert res["quotes"]["SPY"]["price"] == 103.0 and res["quotes"]["SPY"]["prev_close"] == 101.0
    assert res["quotes"]["SPY"]["asof"] == NOW.replace(hour=9, minute=55).isoformat()
    assert [f["symbol"] for f in res["failed"]] == ["IWM"] and "IWM" not in feed.quotes(desk)


def test_after_the_close_the_change_is_still_against_yesterday(desk):  # noqa: F811
    evening = NOW.replace(hour=17)
    res = feed.refresh(desk, ["SPY"], evening, get=yahoo())
    assert len(feed.history(desk, "SPY").rows) == 3 and res["quotes"]["SPY"]["prev_close"] == 100.0


def test_cycle_runs_offline_agents_and_reports_missing_prices(desk, go, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(feed.refresh, "__defaults__", (yahoo(),))
    set_rule(desk, '"BTC-USD"', '"IWM"')
    go("cycle", code=2)
    out = json.loads(capsys.readouterr().out)
    assert [f["symbol"] for f in out["no_prices_for"]] == ["IWM"]
    assert out["scan"]["ranked"] and "brief" in out


# ------------------------------------------------------------- Bitcoin
def btc(**kw):
    return plan(symbol="BTC-USD", entry={"price": 48000.0, "trigger": "at_or_above"}, stop=46000.0, target=53000.0, **kw)


def test_the_desk_covers_spy_and_bitcoin_only(desk, go):  # noqa: F811
    assert desk.rules()["universe"]["symbols"] == ["SPY", "BTC-USD"]
    go("plan", btc())
    for other in ("QQQ", "IWM", "ETH-USD"):
        go("plan", plan(symbol=other), code=1)


def test_bitcoin_is_sized_in_fractions_with_its_own_costs(desk):  # noqa: F811
    rules = desk.rules()
    res = planner.evaluate(btc(), rules, book.account(desk, rules, NOW), planner.load_calendar(desk), NOW)
    n = res["plan"]["shares"]
    cost = 2 * n * 48000 * 0.0020                              # 0.15% commission and 0.05% slippage, each way
    assert 0 < n < 1 and 495 < 2000 * n + cost <= 500          # 0.5% of $100,000
    t = book.open_trade(desk, now=NOW, price=48000, shares=n, symbol="BTC-USD", direction="long", stop=46000)
    c = book.close_trade(desk, t["id"], now=NOW, price=48000, reason="time")
    assert c["fees"] == pytest.approx(2 * n * 48000 * 0.0015, abs=1e-3)
    assert rules["costs"]["commission_min"] == 1.0             # SPY keeps its own


def test_bitcoin_replay_pays_coin_costs_and_counts_weekends(desk):  # noqa: F811
    from trading_desk import replay
    from trading_desk.common import Bars
    kw = dict(direction="long", setup={"name": "breakout", "lookback": 10}, stop_pct=.05, target_pct=.1, max_bars=5,
              rules=desk.rules(), trials=1)
    rows = Bars(series(walk(1500, 4), .2), False, False)
    assert replay.run(rows, symbol="BTC-USD", **kw)["expectancy_r"] < replay.run(rows, symbol="SPY", **kw)["expectancy_r"]
    assert replay.plan_params(btc(), NOW)["max_bars"] == 10 and replay.plan_params(plan(), NOW)["max_bars"] == 8


def coin_feed(days):
    def get(symbol, query):
        at = [int(datetime.fromisoformat(d + "T00:00:00+00:00").timestamp()) for d in days]
        closes = [48000.0 + i for i in range(len(days))]
        if "interval=1d" in query:
            return {"timestamp": at, "indicators": {"quote": [{k: closes for k in ("open", "high", "low", "close")}]}}
        now = int(datetime.fromisoformat("2027-01-05T01:00:00+00:00").timestamp())
        return {"timestamp": [now], "indicators": {"quote": [{"close": [49000.0]}]},
                "meta": {"regularMarketTime": now, "regularMarketPrice": 49000.0}}
    return get


def test_bitcoin_day_ends_at_midnight_utc(desk):  # noqa: F811
    evening = NOW.replace(hour=20)                              # already January 5 in UTC
    res = feed.refresh(desk, ["BTC-USD"], evening, get=coin_feed(["2027-01-03", "2027-01-04", "2027-01-05"]))
    assert [b.ts.date().isoformat() for b in feed.history(desk, "BTC-USD").rows] == ["2027-01-03", "2027-01-04"]
    assert res["quotes"]["BTC-USD"]["prev_close"] == 48001.0
    gap = feed.refresh(desk, ["BTC-USD"], evening, get=coin_feed(["2027-01-01", "2027-01-02", "2027-01-05"]))
    assert gap["quotes"]["BTC-USD"]["prev_close"] is None       # an old close is not yesterday's


def test_pine_uses_the_tradingview_name_for_bitcoin(desk, go, capsys):  # noqa: F811
    saved = planner.save_plan(desk, btc(), NOW, book.account(desk, desk.rules(), NOW), "")
    assert 'syminfo.ticker == "BTCUSD"' in alerts.pine(saved)


def test_costs_of_open_trades_count_against_the_total_risk_cap(desk):  # noqa: F811
    set_rule(desk, "max_position_pct = 100.0", "max_position_pct = 200.0")
    book.open_trade(desk, now=NOW, price=48000, shares=0.35, symbol="BTC-USD", direction="long", stop=46000)
    acct = book.account(desk, desk.rules(), NOW)
    assert acct["open_risk"] == pytest.approx(0.35 * (2000 + 2 * 48000 * 0.0020))
    res = planner.evaluate(btc(), desk.rules(), acct, planner.load_calendar(desk), NOW)
    n = res["plan"]["shares"]
    assert res["verdict"] == "PAPER-GO" and 0 < acct["open_risk"] + n * (2000 + 2 * 48000 * 0.0020) <= 1000
    over = planner.evaluate(btc(shares=0.12), desk.rules(), acct, planner.load_calendar(desk), NOW)
    assert "open risk" in over["checks"][11]["detail"]          # fits only if costs are ignored
