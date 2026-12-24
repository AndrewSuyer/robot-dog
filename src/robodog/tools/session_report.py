"""`robodog session-report`: what happened in a recorded session, as text and a picture.

Every real-dog program writes `data/sessions/<time>.jsonl`: the commands sent (with their
source: teleop, web (dashboard), phone, nav, voice, show, deadman ...), the owner's notes,
and, for the dashboard, the dog's tracked poses. This turns one file into:

- a short text summary: duration, command counts by kind and by source, notes;
- a top-down PNG of the tracked path (if poses were recorded), coloured from blue (start) to
  red (end), next to the session file.

It's how I study a real run after the fact, like the teleop pulsing found in
`20261223T200409Z.jsonl`.
"""

from __future__ import annotations

import itertools
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from robodog.recorder import load_session


def summarize(records: list[dict]) -> dict:
    cmds = [r for r in records if r.get("type") == "command"]
    poses = [r for r in records if r.get("type") == "pose"]
    times = [r["t"] for r in cmds + poses if "t" in r]

    def kind(r: dict) -> str:
        return str(r.get("motion") or r.get("trick") or r.get("kind") or "?")

    return {
        "meta": next((r for r in records if r.get("type") == "meta"), {}),
        "seconds": round(max(times) - min(times), 1) if len(times) > 1 else 0.0,
        "commands": len(cmds),
        "by_kind": dict(Counter(kind(r) for r in cmds).most_common()),
        "by_source": dict(Counter(str(r.get("source", "?")) for r in cmds).most_common()),
        "poses": len(poses),
        "path_m": round(
            sum(
                float(np.hypot(b["x"] - a["x"], b["y"] - a["y"]))
                for a, b in itertools.pairwise(poses)
            ),
            2,
        ),
        "notes": [
            r.get("note") or r.get("text")
            for r in records
            if r.get("type") in ("observation", "note")
        ],
    }


def draw_path(poses: list[dict], px_per_m: float = 150.0, margin: int = 30) -> np.ndarray:
    xs, ys = np.array([p["x"] for p in poses]), np.array([p["y"] for p in poses])
    x0, y0 = xs.min() - 0.2, ys.min() - 0.2
    w = int((xs.max() + 0.2 - x0) * px_per_m) + 2 * margin
    h = int((ys.max() + 0.2 - y0) * px_per_m) + 2 * margin
    img = np.full((h, w, 3), 245, np.uint8)

    def px(x: float, y: float) -> tuple[int, int]:
        return int(margin + (x - x0) * px_per_m), int(h - margin - (y - y0) * px_per_m)

    for gx in np.arange(np.floor(x0 * 2) / 2, xs.max() + 0.5, 0.5):  # 0.5 m grid
        cv2.line(img, px(gx, y0), px(gx, ys.max() + 0.2), (215, 215, 215), 1)
    for gy in np.arange(np.floor(y0 * 2) / 2, ys.max() + 0.5, 0.5):
        cv2.line(img, px(x0, gy), px(xs.max() + 0.2, gy), (215, 215, 215), 1)
    n = len(poses)
    for i in range(1, n):
        f = i / max(1, n - 1)
        colour = (int(255 * (1 - f)), 60, int(255 * f))  # BGR: blue -> red
        cv2.line(img, px(xs[i - 1], ys[i - 1]), px(xs[i], ys[i]), colour, 2, cv2.LINE_AA)
    cv2.circle(img, px(xs[0], ys[0]), 6, (255, 60, 0), -1)
    cv2.circle(img, px(xs[-1], ys[-1]), 6, (0, 60, 255), -1)
    cv2.putText(img, "0.5 m grid; blue = start, red = end", (8, 18), 0, 0.5, (90, 90, 90), 1)
    return img


def run(path: Path) -> int:
    records = load_session(path)
    s = summarize(records)
    print(f"{path}: {s['meta'].get('command', '?')} with {s['meta'].get('driver', '?')}")
    print(f"  {s['seconds']} s, {s['commands']} commands, {s['poses']} poses, path {s['path_m']} m")
    print(f"  by kind:   {s['by_kind']}")
    print(f"  by source: {s['by_source']}")
    for note in s["notes"]:
        print(f"  note: {note}")
    poses = [r for r in records if r.get("type") == "pose"]
    if len(poses) >= 2:
        out = path.with_suffix(".path.png")
        cv2.imwrite(str(out), draw_path(poses))
        print(f"  path picture: {out}")
    return 0
