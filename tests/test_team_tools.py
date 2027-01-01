"""The morning tools of the team: leans are written once before 9:30, never changed, and scored on SPY from 10:00 to 11:00."""
import csv
import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location("brief", Path(__file__).parents[1] / "team_tools" / "brief.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def tool(lean, ok=True, name="macro-regime"):
    return {"tool": name, "agent": "research", "lean": lean, "ok": ok, "says": "x"}


def bars(day, a, z):
    return pd.DataFrame({"day": [day] * 2, "clock": ["10:00", "10:55"], "open": [a, a], "close": [a, z]})


NONE = bars("2000-01-03", 1, 1)
MONDAY = pd.Timestamp("2027-01-04 13:00", tz="UTC")                    # 8:00 in New York


def test_a_lean_is_written_once_and_never_changed(tmp_path):
    p = tmp_path / "leans.csv"
    b.note(p, [tool("up"), tool("down", ok=False, name="broken")], MONDAY, NONE)
    b.note(p, [tool("down")], MONDAY + pd.Timedelta(minutes=30), NONE)
    rows = list(csv.DictReader(p.open()))
    assert [(r["tool"], r["lean"]) for r in rows] == [("macro-regime", "up")]


def test_nothing_is_written_after_the_open_or_on_weekends(tmp_path):
    p = tmp_path / "leans.csv"
    for when in ("2027-01-04 14:30", "2027-01-02 13:00"):
        assert b.note(p, [tool("up")], pd.Timestamp(when, tz="UTC"), NONE) == []


def test_past_days_are_settled_and_scored(tmp_path):
    p = tmp_path / "leans.csv"
    b.note(p, [tool("down"), tool("none", name="quiet")], MONDAY, bars("2027-01-04", 100, 99))
    assert list(csv.DictReader(p.open()))[0]["spy_10_to_11_pct"] == ""  # not on the day itself
    rows = b.note(p, [], MONDAY + pd.Timedelta(days=1), bars("2027-01-04", 100, 99))
    assert b.score(rows) == {"macro-regime": {"days": 1, "right_pct": 100, "average_pct": 1.0, "enough_at": 100}}


def test_lean_rules():
    assert [b.lean_vix(x) for x in (1.05, 0.95, 0.85)] == ["down", "none", "up"]
    assert [b.lean_macro(x) for x in (1, 3, 4)] == ["up", "none", "down"]
    assert [b.lean_cftc(x) for x in (95, 12, 10)] == ["up", "none", "down"]
    assert [b.lean_short(x) for x in (2.1, 0, -2)] == ["down", "none", "up"]
