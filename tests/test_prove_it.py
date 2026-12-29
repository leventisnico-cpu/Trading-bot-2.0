"""Hand-worked fills for research/prove_it: no peeking ahead, costs charged once per side."""

import importlib.util
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")


def load():
    path = Path(__file__).resolve().parents[1] / "research" / "prove_it" / "run.py"
    spec = importlib.util.spec_from_file_location("prove_it_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frame(*values):
    return pd.DataFrame({"x": values}, index=pd.bdate_range("2020-01-01", periods=len(values)), dtype=float)


PX = {"open": frame(100, 102, 104, 100), "close": frame(100, 103, 101, 99)}


def test_trade_at_the_signal_close():
    assert load().account(frame(1, 0, 0, 0), PX, 0.001).tolist() == pytest.approx([0, 0.029, -0.001, 0])


def test_trade_at_the_next_open():
    got = load().account(frame(1, 0, 0, 0), PX, 0.0, next_open=True).tolist()
    assert got == pytest.approx([0, 103 / 102 - 1, 104 / 103 - 1, 0])
