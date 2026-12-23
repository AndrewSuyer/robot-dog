"""Measure the dog's real speeds with the camera and fit a `MotionCalibration` (Phase 4).

The routine drives a fixed pattern that stays roughly in place (forward then back, left then
right) for a few different durations, measures each move with the pose source, and fits
`distance = speed * duration + offset` by least squares. The offset captures start-up and
coasting effects (the legs take a moment to get going; the dog coasts a little after Stop).
Run it with the dog in the middle of a clear area at least 1.5 m across.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from robodog.dog.commands import Motion
from robodog.dog.motion import MotionCalibration, MotionController
from robodog.nav.navigator import wrap
from robodog.nav.pose_source import PoseSource


@dataclass
class Fit:
    rate: float  # m/s or deg/s
    offset: float  # m or deg
    residual: float  # RMS of the fit, same unit as offset
    samples: list[tuple[float, float]] = field(default_factory=list)  # (seconds, amount)


def fit_line(samples: list[tuple[float, float]]) -> Fit:
    t = np.array([s[0] for s in samples])
    d = np.array([s[1] for s in samples])
    A = np.column_stack([t, np.ones_like(t)])
    (rate, offset), *_ = np.linalg.lstsq(A, d, rcond=None)
    res = float(np.sqrt(np.mean((A @ [rate, offset] - d) ** 2)))
    return Fit(float(rate), float(offset), res, samples)


async def calibrate_motion(
    motion: MotionController,
    poses: PoseSource,
    durations: tuple[float, ...] = (1.0, 2.0, 3.0),
    turn_durations: tuple[float, ...] = (0.5, 1.0, 1.5),
    repeats: int = 2,
) -> tuple[MotionCalibration, dict[str, Fit]]:
    samples: dict[Motion, list[tuple[float, float]]] = {m: [] for m in Motion if m != Motion.STOP}
    pose = await poses.get()
    for _ in range(repeats):
        for T, Tt in zip(durations, turn_durations, strict=True):
            for m in (Motion.FORWARD, Motion.BACKWARD):
                h = pose.heading
                await motion.run_for(m, T)
                new = await poses.get()
                d = (new.x - pose.x) * math.cos(h) + (new.y - pose.y) * math.sin(h)
                samples[m].append((T, abs(d)))
                pose = new
            # turns are kept short so they stay well under 180 degrees (angles wrap)
            for m in (Motion.TURN_LEFT, Motion.TURN_RIGHT):
                await motion.run_for(m, Tt)
                new = await poses.get()
                samples[m].append((Tt, abs(math.degrees(wrap(new.heading - pose.heading)))))
                pose = new
    fits = {m.name.lower(): fit_line(s) for m, s in samples.items()}
    turn = (fits["turn_left"].rate + fits["turn_right"].rate) / 2
    cal = MotionCalibration(
        forward_speed=fits["forward"].rate,
        backward_speed=fits["backward"].rate,
        turn_rate_deg=turn,
        settle=motion.cal.settle,
    )
    return cal, fits
