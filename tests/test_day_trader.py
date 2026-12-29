"""day_trader: the vendored skill's own published example, fills, limits and the ledger."""

import datetime
import gzip
import re
from collections import Counter
from pathlib import Path

import pytest

from day_trader import book as B, data, signals as S
from day_trader.skill import entry as E

FIX = Path(__file__).parent / "fixtures" / "day_trader_TSLA.json.gz"
DAY = "2026-10-19"


@pytest.fixture(scope="module")
def tsla():
    return data.sessions(E.parse_chart(gzip.decompress(FIX.read_bytes()).decode(), "TSLA"))


def bar(o, h, l, c, v=1_000_000):
    return {"t": 0, "o": o, "h": h, "l": l, "c": c, "v": v}


def flat_day(px=100.0):
    return {k: bar(px, px, px, px) for k in range(78)}


def trade(**kw):
    base = dict(day=DAY, symbol="AAA", side=1, slot_in=5, entry=100.0, stop=99.0, target=101.0, rvol=0.0)
    return S.Trade(**{**base, **kw})


def test_reproduces_the_skills_published_example(tsla):
    t = S.skill_orb("TSLA", DAY, tsla[DAY])
    assert (t.entry, t.stop, t.target, B.clock(t.slot_in, True)) == (364.18, 358.32, 370.04, "10:15")
    past = [S.settle(t, tsla[d]).why for d in sorted(tsla) if d < DAY and len(tsla[d]) == 78
            for t in [S.skill_orb("TSLA", d, tsla[d])] if t]
    # README of the skill: fired 33 times, 13 target, 15 stop, 5 neither.
    assert Counter(past) == {"target": 13, "stop": 15, "time": 5}


def test_later_bars_cannot_change_an_entry(tsla):
    whole = S.skill_orb("TSLA", DAY, tsla[DAY])
    cut = S.skill_orb("TSLA", DAY, {k: b for k, b in tsla[DAY].items() if k <= whole.slot_in})
    assert whole == cut


def test_stop_wins_when_one_bar_touches_both():
    bars = flat_day()
    bars[6] = bar(100, 102, 98, 100)
    t = S.settle(trade(), bars)
    assert (t.why, t.exit) == ("stop", 99.0)


def test_gap_through_the_stop_fills_at_the_open():
    bars = flat_day()
    bars[6] = bar(97, 97, 96, 97)
    t = S.settle(trade(), bars)
    assert t.exit == 97 and t.net_r < t.gross_r == -3


def test_everything_is_out_at_1555():
    t = S.settle(trade(), flat_day())
    assert (t.why, B.clock(t.slot_out)) == ("time", "15:55")


def test_unfinished_and_short_days_are_not_traded():
    assert not data.full_day("2026-12-24") and not data.full_day("2026-12-25") and not data.full_day("2026-12-26")
    assert data.full_day("2026-12-28")
    assert not B.finished(DAY, B.utc(DAY, 76)) and B.finished(DAY, B.utc("2026-10-20", 0))


def crowd(n, risk=2.0):
    """n stocks that all break out at 09:50 and then get stopped."""
    book = {}
    for i in range(n):
        d = flat_day()
        for k in range(3):
            d[k] = bar(100, 100 + risk / 2, 100 - risk, 100)
        for k in range(3, 78):
            d[k] = bar(100 + risk, 100 + risk, 100 + risk, 100 + risk)
        d[10] = bar(90, 90, 90, 90)
        t0 = E.ts_of(E.eastern_to_utc(datetime.datetime.fromisoformat(DAY + "T09:30:00")))
        for k, b in d.items():
            b["t"] = t0 + 300 * k
        book["S" + chr(65 + i)] = {DAY: d}
    return book


def test_limits_trades_a_day_sector_and_risk():
    book = crowd(6)
    rows, n, refused = B.run_day(book, {s: "Tech" for s in book}, DAY, "S1", 100_000, 0.5)
    assert n == 6 and len(rows) == 1 and refused == {"sector": 5}
    rows, _, refused = B.run_day(book, {s: s for s in book}, DAY, "S1", 100_000, 0.5)
    assert len(rows) == 3 and refused == {"trades": 3}
    for r in rows:
        assert r["qty"] * (r["entry"] - r["stop"]) <= 500
        assert r["qty"] * r["entry"] <= 25_000


def test_trades_that_costs_would_eat_are_refused():
    book = crowd(1, risk=0.1)
    rows, _, refused = B.run_day(book, {"SA": "x"}, DAY, "S1", 100_000, 0.5)
    assert rows == [] and refused == {"costs": 1}


def test_ledger_resumes_without_repeating_and_catches_tampering(tmp_path):
    book = crowd(3)
    sectors = {s: s for s in book}
    for _ in range(2):
        B.update("skill", "S1", tmp_path, book, sectors, [DAY])
    assert len(B.read(tmp_path / "skill" / "days.csv")) == 1
    assert B.problems(tmp_path / "skill") == []
    path = tmp_path / "skill" / "trades.csv"
    path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
    assert B.problems(tmp_path / "skill")


@pytest.mark.parametrize("equity,note,trades", [(94_000, "half risk", 3), (91_000, "stopped", 0)])
def test_drawdown_halves_risk_then_stops(tmp_path, equity, note, trades):
    folder = tmp_path / "skill"
    folder.mkdir()
    B.append(folder / "days.csv", B.DAY_FIELDS, [{"day": "2026-10-16", "equity": equity}])
    book = crowd(3)
    B.update("skill", "S1", tmp_path, book, {s: s for s in book}, [DAY])
    last = B.read(folder / "days.csv")[-1]
    assert last["note"].startswith(note) and int(last["trades"]) == trades


def test_missing_prices_mean_no_trades(tmp_path):
    book = crowd(3)
    B.update("skill", "S1", tmp_path, book, {str(i): "x" for i in range(10)}, [DAY])
    assert B.read(tmp_path / "skill" / "days.csv")[0]["note"].startswith("no trades")


def test_no_way_to_reach_a_broker():
    for f in Path(B.__file__).parent.glob("*.py"):
        text = f.read_text()
        assert not re.search(r"alpaca|ibkr|ib_insync|MetaTrader|api_key", text, re.I), f
        assert set(re.findall(r"https?://([^/\"]+)", text)) <= {"query1.finance.yahoo.com"}, f
