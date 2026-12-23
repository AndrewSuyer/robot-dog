"""Session recorder: append every command (and optional pose samples) to a JSONL file.

Recorded sessions are the raw material for replay, calibration and training data (goal G8).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from robodog.dog.commands import Command

SESSION_DIR = Path("data/sessions")


class SessionRecorder:
    def __init__(self, path: Path | None = None, meta: dict | None = None) -> None:
        if path is None:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            path = SESSION_DIR / f"{stamp}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._f: TextIO = path.open("a")
        self.write({"type": "meta", "utc": datetime.now(UTC).isoformat(), **(meta or {})})

    def write(self, obj: dict) -> None:
        self._f.write(json.dumps(obj) + "\n")
        self._f.flush()

    def on_command(self, cmd: Command) -> None:
        self.write({"type": "command", **cmd.to_json()})

    def pose(self, t: float, x: float, y: float, heading: float, source: str) -> None:
        self.write({"type": "pose", "t": t, "x": x, "y": y, "heading": heading, "src": source})

    def close(self) -> None:
        self._f.close()


def load_session(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
