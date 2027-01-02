"""Loads the vendored day-trader skill scripts, so the system runs the skill's own code."""

import importlib.util
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / ".claude" / "skills"


def _load(folder, name):
    spec = importlib.util.spec_from_file_location("trader_" + name, SKILLS / folder / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


entry = _load("trader-entry", "entry")
exit_ = _load("trader-exit", "exit")
size = _load("trader-budget", "size")
risk = _load("trader-risk", "check")
