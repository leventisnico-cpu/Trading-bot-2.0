import numpy as np
import pytest

pytest.importorskip("arch")
pytest.importorskip("hmmlearn")
from quant_models import models  # noqa: E402


def prices(n=1300):
    rng = np.random.default_rng(3)
    return rng.normal(0, np.where(np.arange(n) // 150 % 2, 0.02, 0.006))


@pytest.mark.parametrize("model", [models.garch, models.regimes])
def test_a_forecast_never_sees_its_own_day(model):
    r = prices()
    changed = r.copy()
    changed[1200:] = 0.05
    a, b = model(r), model(changed)
    assert len(a) == len(r) + 1
    np.testing.assert_allclose(a[:1201], b[:1201])
    assert not np.allclose(a[1202:], b[1202:])


def test_regimes_call_the_wild_stretch_wild():
    p = models.regimes(prices())
    assert p[1080:1190].mean() > 0.8 and p[1230:1290].mean() < 0.2   # days 1050 to 1199 are wild, then calm


def test_merton_finds_jumps_that_are_there():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 0.3, 4000) + (rng.random(4000) < 0.1) * rng.normal(-1, 0.3, 4000)
    assert models.Merton(x).loss(0.01) == pytest.approx(-np.quantile(x, 0.01), abs=0.1)
