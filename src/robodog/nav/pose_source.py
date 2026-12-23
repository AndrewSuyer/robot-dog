"""Where is the dog right now? One interface over the different ways of answering that.

`TrackerPoseSource` is the real pipeline (camera frame -> ArUco tracker -> pose) and works the
same with a real camera or the simulated one. `TruthPoseSource` reads the simulator directly
(optionally with noise) for fast tests of the logic above it.
"""

from __future__ import annotations

import math
import random
from typing import Protocol

from robodog.camera.source import CameraSource
from robodog.sim.dog_model import DogModel
from robodog.vision.aruco_tracker import MarkerTracker, Pose


class TrackingLost(RuntimeError):
    """The marker could not be seen. Callers must stop the dog."""


class PoseSource(Protocol):
    async def get(self) -> Pose:
        """A fresh pose measurement, or raise TrackingLost."""
        ...


class TrackerPoseSource:
    def __init__(self, camera: CameraSource, tracker: MarkerTracker, attempts: int = 5) -> None:
        self.camera = camera
        self.tracker = tracker
        self.attempts = attempts

    async def get(self) -> Pose:
        # A real camera buffers a few frames; reading several also skips stale ones.
        for _ in range(self.attempts):
            frame = self.camera.read()
            if frame is None:
                continue
            pose = self.tracker.track(frame.image, frame.t)
            if pose is not None:
                return pose
        raise TrackingLost(f"marker not seen in {self.attempts} frames")


class TruthPoseSource:
    def __init__(
        self,
        model: DogModel,
        pos_noise: float = 0.0,
        heading_noise: float = 0.0,
        seed: int | None = None,
    ) -> None:
        self.model = model
        self.pos_noise = pos_noise
        self.heading_noise = heading_noise
        self.rng = random.Random(seed)

    async def get(self) -> Pose:
        s = self.model.state
        h = s.heading + self.rng.gauss(0, self.heading_noise)
        return Pose(
            s.x + self.rng.gauss(0, self.pos_noise),
            s.y + self.rng.gauss(0, self.pos_noise),
            (h + math.pi) % (2 * math.pi) - math.pi,
            s.t,
        )
