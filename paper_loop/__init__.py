"""Paper trading loop: signal -> plan checks -> simulated order -> exit -> journal.

Simulated money only. See README.md in this folder.
"""
import sys
from pathlib import Path

# The planner, sizing, cost model and journal are the claude-trading skill's.
# They are imported, not copied, so there is one set of limits.
_DESK = str(Path(__file__).resolve().parents[1] / ".claude" / "skills" / "claude-trading" / "scripts")
if _DESK not in sys.path:
    sys.path.insert(0, _DESK)
