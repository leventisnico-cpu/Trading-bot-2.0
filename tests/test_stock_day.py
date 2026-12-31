import numpy as np
import pandas as pd

from research.stock_day.daily import add_days
from research.stock_day.practice import book
from research.stock_day.run import account, baskets, scores, sides


def frames(n: int = 200) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=60)
    return tuple(
        pd.DataFrame(rng.normal(0, 0.01, (60, n)), index=idx) for _ in range(2)
    )  # type: ignore[return-value]


def test_main_score_never_sees_today() -> None:
    day, night = frames()
    before = {k: scores(day, night)[k].iloc[40].copy() for k in ("M", "T1", "T2")}
    day.iloc[40:] = 0.3
    night.iloc[40:] = -0.3
    for k, v in before.items():
        pd.testing.assert_series_equal(scores(day, night)[k].iloc[40], v)


def test_equal_sides_and_a_real_pattern_is_found() -> None:
    day, night = frames()
    day += np.linspace(-0.01, 0.01, 200)
    ok = day.notna()
    up, down = baskets(scores(day, night)["T1"], ok)
    assert (
        up.iloc[-1].sum() == down.iloc[-1].sum() == 20 and not (up & down).any().any()
    )
    s = sides(scores(day, night)["T1"], day, ok).iloc[25:]
    assert s["long"].mean() > 0.005 and s["short"].mean() > 0.005


def test_big_gap_trades_against_the_gap_and_offsets_the_market() -> None:
    side = pd.DataFrame([[1.0, -1.0, 1.0]])
    day = pd.DataFrame([[0.02, -0.01, 0.01]])
    a = account(side, day, pd.Series([0.01]), 0.0)
    assert abs(a["ret"].iloc[0] - (0.1 * 0.04 - 0.1 * 0.01 - 0.1 / 1e4)) < 1e-12


def test_all_positions_together_stay_within_twice_the_account() -> None:
    side = pd.DataFrame(np.ones((1, 50)))
    a = account(side, side * 0.01, pd.Series([0.0]), 0.0)
    assert abs(a["ret"].iloc[0] - (0.02 - 2 / 1e4)) < 1e-12


def test_practice_book_charges_costs_and_offsets() -> None:
    rows = [("A", 0.02, np.nan), ("B", -0.01, np.nan), ("SPY offset", 0.0, 2.0)]
    t = pd.DataFrame(
        [
            {"day": "2026-12-31", "stock": s, "side": "buy", "move": m, "units": u}
            for s, m, u in rows
        ]
    )
    _, days = book(t)
    assert (
        abs(days["profit"].iloc[0] - (5000 * 0.01 - 2 * 5000 * 5 / 1e4 - 10000 / 1e4))
        < 1e-9
    )


def test_recorded_days_are_never_changed_and_the_account_carries_on() -> None:
    def one(day: str, move: float) -> pd.DataFrame:
        return pd.DataFrame([{"day": day, "stock": "A", "side": "buy", "move": move}])

    t, d = add_days(
        pd.DataFrame(), pd.DataFrame(), one("2026-12-31", 0.1), ["2026-12-31"]
    )
    t2, d2 = add_days(
        t,
        d,
        pd.concat([one("2026-12-31", -0.5), one("2027-01-04", 0.0)]),
        ["2026-12-31", "2027-01-04", "2027-01-05"],
    )
    assert (
        d2["account"].iloc[0] == d["account"].iloc[0] and len(d2) == 3 and len(t2) == 2
    )
    assert (
        abs(d2["account"].iloc[1] - d["account"].iloc[0] * (1 - 0.05 * 5 / 1e4)) < 0.01
    )
    assert d2["trades"].iloc[2] == 0 and d2["account"].iloc[2] == d2["account"].iloc[1]
