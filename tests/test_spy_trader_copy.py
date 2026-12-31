import pandas as pd

from research.spy_trader_copy.run import trade_day


def day(rows: list[tuple[float, float, float, float]]) -> pd.DataFrame:
    idx = pd.date_range(
        "2026-01-05 09:30", periods=len(rows), freq="5min", tz="America/New_York"
    )
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


FLAT = (103.5, 103.6, 103.4, 103.5)


def test_long_enters_a_quarter_back_and_stops_at_the_middle() -> None:
    t = trade_day(
        day(
            [(101, 104, 100, 104), (104, 104, 102.9, 103.2), (103, 103, 101.5, 101.6)]
            + [FLAT] * 75
        ),
        99,
        4,
    )
    assert (t[0]["entry"], t[0]["stop"], t[0]["exit"]) == (103, 102, 102)
    assert len(t) == 1  # no new high, so no second try


def test_holds_to_1555_and_ignores_later_candles() -> None:
    rows = (
        [(101, 104, 100, 104), (104, 104, 102.9, 103.2)]
        + [FLAT] * 75
        + [(103.5, 200, 103, 200)]
    )
    t = trade_day(day(rows), 99, 4)
    assert t[0]["exit"] == 103.5 and t[0]["exit_time"].strftime("%H:%M") == "15:50"


def test_short_side_and_no_trade_without_a_gap() -> None:
    rows = [(100, 101, 97, 97), (97, 98.2, 97, 97.5)] + [(97.5, 97.6, 97.4, 97.5)] * 75
    t = trade_day(day(rows), 102, 4)
    assert t[0]["side"] == -1 and (t[0]["entry"], t[0]["stop"]) == (98, 99)
    assert trade_day(day(rows), 100.1, 4) == []


def test_same_candle_entry_and_stop_is_a_loss() -> None:
    t = trade_day(
        day([(101, 104, 100, 104), (104, 104, 101, 103.9)] + [FLAT] * 75), 99, 4
    )
    assert t[0]["r"] < -1
