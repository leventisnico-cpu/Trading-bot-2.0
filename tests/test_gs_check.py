"""Our simulate() against Goldman's engine on made-up prices. Needs the `goldman` extra."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("gs_quant")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "gs_check"))
import check  # noqa: E402


@pytest.fixture(scope="module")
def case():
    g = np.random.default_rng(3)
    days = pd.date_range("2024-01-01", periods=300)
    px = {}
    for name in ("AAA", "BBB"):
        close = 100 * np.exp(np.cumsum(g.normal(0, 0.02, 300)))
        px[name] = pd.DataFrame({"open": close * np.exp(g.normal(0, 0.005, 300)), "close": close}, days)
    targets = pd.DataFrame(g.choice([0, 0.2, 0.45], (300, 2)), days, ["AAA", "BBB"])
    px = pd.concat(px, axis=1)
    return px, targets, check.goldman(px, targets, 0.002)


def test_engines_agree(case):
    px, targets, theirs = case
    mine, _ = check.ours.simulate(px, targets, 0.002)
    assert (mine - theirs).abs().max() < 1e-4


@pytest.mark.parametrize("fault", ["peeks a day ahead", "forgets costs"])
def test_faults_show(case, fault):
    px, targets, theirs = case
    if fault == "forgets costs":
        wrong, _ = check.ours.simulate(px, targets, 0.0)
    else:
        wrong, _ = check.ours.simulate(px, targets.shift(-1), 0.002)
    assert (wrong - theirs).abs().max() > 5e-4
