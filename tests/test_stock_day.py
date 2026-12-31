import numpy as np
import pandas as pd

from research.stock_day.run import baskets, scores, sides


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
