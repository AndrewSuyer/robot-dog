"""`robodog fit-timing`: turn H22's tape-measure notes into the dog's real speeds.

During `dog-test --plan timing` the human types what they measured at each step ("62 cm,
drifted left", "about 90 degrees"). This reads those notes from the session file, takes the
first number of each, and works out:

- forward / backward speed (m/s). With both 2 s and 4 s forward runs, it fits
  `distance = speed x time + offset`. The offset is start-up and coasting, which a single run
  can't separate from speed.
- turn rate (deg/s), the average of left and right.

The result goes to `data/calib/motion.json`, which the real-dog dashboard loads, so
navigation starts from measured speeds instead of guesses. The closed loop corrects what's
left over.

Knowledge level: the step labels are the ones in `cli.py`'s timing plan. Numbers typed by a
human are [Confirmed] measurements, with tape-measure precision (a few cm, ±15° for turns).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from robodog.dog.motion import MotionCalibration
from robodog.nav.calibrate import fit_line

_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")
_STEP = re.compile(r"^(forward|backward|turn left|turn right) (\d+(?:\.\d+)?) s:")


def first_number(note: str) -> float | None:
    m = _NUMBER.search(note)
    return None if m is None else float(m.group().replace(",", "."))


def read_samples(session: Path) -> dict[str, list[tuple[float, float]]]:
    """{"forward": [(seconds, metres)], ..., "turn left": [(seconds, degrees)], ...}."""
    out: dict[str, list[tuple[float, float]]] = {}
    for line in Path(session).read_text().splitlines():
        rec = json.loads(line)
        if rec.get("type") != "observation" or rec.get("plan") != "timing":
            continue
        step = _STEP.match(rec["step"])
        value = first_number(rec.get("note", ""))
        if step is None or value is None:
            continue
        kind, seconds = step.group(1), float(step.group(2))
        amount = abs(value) / 100 if kind in ("forward", "backward") else abs(value)
        out.setdefault(kind, []).append((seconds, amount))
    return out


def latest_timing_session(folder: Path) -> Path | None:
    """Newest session file with timing measurements (later shows or tests don't count)."""
    for path in sorted(Path(folder).glob("*.jsonl"), reverse=True):
        try:
            if read_samples(path):
                return path
        except (json.JSONDecodeError, KeyError):
            continue
    return None


def _rate(samples: list[tuple[float, float]]) -> float:
    if len({t for t, _ in samples}) >= 2:
        return fit_line(samples).rate
    return sum(a for _, a in samples) / sum(t for t, _ in samples)


def fit(samples: dict[str, list[tuple[float, float]]]) -> tuple[MotionCalibration, list[str]]:
    """Calibration from whatever was measured. Unmeasured values keep the defaults."""
    cal, notes = MotionCalibration(), []
    if s := samples.get("forward"):
        cal.forward_speed = _rate(s)
        notes.append(f"forward {cal.forward_speed * 100:.1f} cm/s from {len(s)} run(s)")
    if s := samples.get("backward"):
        cal.backward_speed = _rate(s)
        notes.append(f"backward {cal.backward_speed * 100:.1f} cm/s from {len(s)} run(s)")
    turns = [_rate(s) for k in ("turn left", "turn right") if (s := samples.get(k))]
    if turns:
        cal.turn_rate_deg = sum(turns) / len(turns)
        notes.append(f"turning {cal.turn_rate_deg:.0f} deg/s from {len(turns)} direction(s)")
    if cal.forward_speed <= 0 or cal.backward_speed <= 0 or cal.turn_rate_deg <= 0:
        raise ValueError("a fitted speed came out zero or negative; check the notes")
    return cal, notes


def run(session: Path, out: Path) -> int:
    samples = read_samples(session)
    if not samples:
        print(f"No timing measurements found in {session} (was it a --plan timing session?)")
        return 1
    cal, notes = fit(samples)
    save_calibration(cal, out, source=str(session))
    for n in notes:
        print(n)
    print(f"saved {out}")
    return 0


def save_calibration(cal: MotionCalibration, path: Path, source: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "forward_speed": cal.forward_speed,
        "backward_speed": cal.backward_speed,
        "turn_rate_deg": cal.turn_rate_deg,
        "settle": cal.settle,
        "source": source,
    }
    path.write_text(json.dumps(data, indent=2) + "\n")


DEFAULT_PATH = Path(__file__).resolve().parents[3] / "data" / "calib" / "motion.json"


def measured_sim_params(path: Path = DEFAULT_PATH):
    """The simulator's DogParams with the real dog's measured speeds, or None if unmeasured.

    Then sim demos (`just show-sim`, `just web-sim`, ...) move at the real dog's pace.
    """
    import math

    from robodog.sim.dog_model import DogParams

    if not Path(path).exists():
        return None
    cal = load_calibration(path)
    return DogParams(
        forward_speed=cal.forward_speed,
        backward_speed=cal.backward_speed,
        turn_rate=math.radians(cal.turn_rate_deg),
    )


def load_calibration(path: Path) -> MotionCalibration:
    """The measured calibration if the file exists, else the placeholder defaults."""
    if not Path(path).exists():
        return MotionCalibration()
    d = json.loads(Path(path).read_text())
    return MotionCalibration(
        **{k: float(d[k]) for k in ("forward_speed", "backward_speed", "turn_rate_deg", "settle")}
    )
