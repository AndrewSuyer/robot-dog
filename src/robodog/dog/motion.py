"""Mid-level motion primitives: forward(metres), turn(degrees), ...

Open loop for now: the duration of each command comes from a `MotionCalibration` (speeds),
so accuracy is only as good as the calibration, and the real dog slips. Phase 4 adds pose
feedback from the overhead camera and closes the loop. The interface stays the same.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from robodog.dog.commands import Motion
from robodog.dog.driver import DogDriver


@dataclass
class MotionCalibration:
    """Effective speeds of the dog. PLACEHOLDERS until measured (task H7 / Phase 4)."""

    forward_speed: float = 0.08  # m/s
    backward_speed: float = 0.06  # m/s
    turn_rate_deg: float = 40.0  # deg/s
    settle: float = 0.25  # s to wait after stopping, so momentum dies out

    def duration(self, motion: Motion, amount: float) -> float:
        rate = {
            Motion.FORWARD: self.forward_speed,
            Motion.BACKWARD: self.backward_speed,
            Motion.TURN_LEFT: self.turn_rate_deg,
            Motion.TURN_RIGHT: self.turn_rate_deg,
        }[motion]
        return abs(amount) / rate


class MotionController:
    def __init__(self, dog: DogDriver, calibration: MotionCalibration | None = None) -> None:
        self.dog = dog
        self.cal = calibration or MotionCalibration()

    async def run_for(self, motion: Motion, seconds: float) -> None:
        """Hold one motion for `seconds`, then Stop and wait `settle`."""
        if seconds <= 0:
            return
        # Renew the hold in short slices: if this coroutine is cancelled, the deadman still
        # stops the dog within one slice.
        slice_s = min(0.3, self.dog.deadman)
        end = self.dog.clock.now() + seconds
        try:
            while (left := end - self.dog.clock.now()) > 1e-6:
                self.dog.move(motion, hold=min(slice_s, left) + 0.05, source="motion")
                await self.dog.clock.sleep(min(slice_s, left))
        finally:
            self.dog.stop(source="motion")
        await self.dog.clock.sleep(self.cal.settle)

    async def forward(self, metres: float) -> None:
        motion = Motion.FORWARD if metres >= 0 else Motion.BACKWARD
        await self.run_for(motion, self.cal.duration(motion, metres))

    async def backward(self, metres: float) -> None:
        await self.forward(-metres)

    async def turn(self, degrees: float) -> None:
        """Turn in place; positive = left (counter-clockwise)."""
        motion = Motion.TURN_LEFT if degrees >= 0 else Motion.TURN_RIGHT
        await self.run_for(motion, self.cal.duration(motion, degrees))

    async def turn_radians(self, radians: float) -> None:
        await self.turn(math.degrees(radians))
