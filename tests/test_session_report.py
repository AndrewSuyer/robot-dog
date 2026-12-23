"""session-report: summaries of real recordings, and the path picture."""

import json
import math
from pathlib import Path

from robodog.recorder import load_session
from robodog.tools.session_report import run, summarize

SESSIONS = Path(__file__).resolve().parents[1] / "data" / "sessions"


def test_owner_teleop_recording_shows_the_old_pulsing():
    s = summarize(load_session(SESSIONS / "20261223T200409Z.jsonl"))
    assert s["meta"]["command"] == "teleop"
    assert s["by_source"]["teleop"] > 20
    assert s["by_kind"]["forward"] > 5 and s["by_kind"]["stop"] > 5  # forward/stop/forward...


def test_path_picture_from_poses(tmp_path, capsys):
    path = tmp_path / "s.jsonl"
    lines = [{"type": "meta", "command": "web", "driver": "fengma"}]
    for i in range(20):
        a = i / 19 * math.pi
        lines.append({"type": "pose", "t": i * 0.5, "x": 1 + math.cos(a), "y": 1 + math.sin(a),
                      "heading": a, "src": "camera"})  # fmt: skip
    lines.append({"type": "command", "t": 1.0, "source": "web", "motion": "forward"})
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    assert run(path) == 0
    out = capsys.readouterr().out
    assert "20 poses" in out and "path 3.1" in out  # a half circle of radius 1 m
    assert (tmp_path / "s.path.png").exists()
