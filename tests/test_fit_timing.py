"""fit-timing: human tape-measure notes from `dog-test --plan timing` -> MotionCalibration."""

import json

import pytest

from robodog.dog.motion import MotionCalibration
from robodog.tools.fit_timing import (
    first_number,
    fit,
    load_calibration,
    read_samples,
    run,
)


def _session(tmp_path, notes):
    lines = [{"type": "command", "t": 1.0, "source": "dog-test", "motion": "forward"}]
    for step, note in notes:
        lines.append({"type": "observation", "plan": "timing", "step": step, "note": note})
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return p


NOTES = [
    ("forward 2 s: measure how far it went (cm)", "22 cm, drifted left"),
    ("forward 4 s: measure how far it went (cm)", "about 50cm"),
    ("backward 2 s: measure how far (cm)", "15"),
    ("turn left 2 s: estimate the angle turned (degrees)", "90 deg"),
    ("turn right 2 s: estimate the angle turned (degrees)", "~70"),
    ("forward 1 s then RELEASE ONLY (no Stop): does it stop by itself", "kept walking 2 s"),
    ("STOP", "stopped"),
]


def test_first_number():
    assert first_number("about 62,5 cm") == 62.5
    assert first_number("no idea") is None


def test_fit_from_notes(tmp_path):
    samples = read_samples(_session(tmp_path, NOTES))
    assert samples["forward"] == [(2.0, 0.22), (4.0, 0.5)]
    cal, notes = fit(samples)
    assert cal.forward_speed == pytest.approx(0.14)  # (0.50 - 0.22) / 2 s: the line's slope
    assert cal.backward_speed == pytest.approx(0.075)
    assert cal.turn_rate_deg == pytest.approx(40.0)  # mean of 45 and 35
    assert len(notes) == 3


def test_run_saves_and_dashboard_loads(tmp_path):
    out = tmp_path / "calib" / "motion.json"
    assert run(_session(tmp_path, NOTES), out) == 0
    cal = load_calibration(out)
    assert cal.forward_speed == pytest.approx(0.14)
    assert load_calibration(tmp_path / "missing.json") == MotionCalibration()


def test_no_timing_notes(tmp_path):
    assert run(_session(tmp_path, []), tmp_path / "m.json") == 1


def test_measured_sim_params(tmp_path):
    import math

    from robodog.tools.fit_timing import measured_sim_params

    assert measured_sim_params(tmp_path / "none.json") is None
    out = tmp_path / "motion.json"
    run(_session(tmp_path, NOTES), out)
    p = measured_sim_params(out)
    assert p.forward_speed == pytest.approx(0.14)
    assert p.turn_rate == pytest.approx(math.radians(40))


def test_latest_timing_session_skips_later_non_timing_sessions(tmp_path):
    from robodog.tools.fit_timing import latest_timing_session

    timing = _session(tmp_path, NOTES)
    (tmp_path / "20261223T100000Z.jsonl").write_text(timing.read_text())
    tricks = {"type": "observation", "plan": "tricks", "step": "dance", "note": "danced 20 s"}
    (tmp_path / "20261223T110000Z.jsonl").write_text(json.dumps(tricks) + "\n")
    timing.unlink()
    assert latest_timing_session(tmp_path).name == "20261223T100000Z.jsonl"
    assert latest_timing_session(tmp_path / "empty") is None
