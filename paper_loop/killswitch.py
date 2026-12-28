"""A kill switch that survives restarts. Present, even unreadable, means stopped."""
from __future__ import annotations

import json
import os
from datetime import datetime

from trading_desk.common import Desk, DeskError


class KillSwitch:
    def __init__(self, desk: Desk):
        self._desk, self.path, self._reason = desk, desk.path("KILL"), ""

    def reason(self) -> str:
        """Why trading is stopped, or an empty string."""
        if not os.path.lexists(self.path):
            return self._reason
        try:
            return str(json.loads(self.path.read_text(encoding="utf-8"))["reason"]) or "no reason given"
        except (OSError, ValueError, KeyError, TypeError):
            return "KILL file present but unreadable"

    def trip(self, reason: str, now: datetime) -> None:
        self._reason = self._reason or reason       # holds even if the disk write fails
        if os.path.lexists(self.path):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"reason": reason, "ts": now.isoformat()}, f)
            f.flush()
            os.fsync(f.fileno())
        self._desk.append("events", {"ts": now.isoformat(), "event": "kill", "reason": reason})

    def reset(self, who: str, now: datetime) -> None:
        if not who.strip():
            raise DeskError("a reset needs the name of the person doing it")
        was = self.reason()
        if not was:
            raise DeskError("the kill switch is not on")
        self._desk.append("events", {"ts": now.isoformat(), "event": "kill_reset", "by": who, "was": was})
        self.path.unlink(missing_ok=True)
        self._reason = ""
