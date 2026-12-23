"""A watchable demo: the simulated dog visits waypoints, steered only by what the camera sees.

The whole real pipeline is used: render camera frame → ArUco tracker → Navigator → MotionController
→ DogDriver → simulated dog. The navigator never reads the simulator's true pose. The video
shows the camera view with overlays:

- green trail: where the dog really went (simulator truth, for comparison only)
- magenta arrow: the last pose the tracker measured (what the navigator believes)
- yellow circles: waypoints (filled once reached)
- dashed orange: the route the planner chose around the furniture (`nav/planner.py`)
"""

from __future__ import annotations

import asyncio
import itertools
import math
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.camera.source import SimCameraSource
from robodog.clock import SimClock
from robodog.dog.motion import MotionCalibration, MotionController
from robodog.nav.navigator import Navigator
from robodog.nav.planner import Planner
from robodog.nav.pose_source import TrackerPoseSource
from robodog.sim.dog_model import DogModel, DogParams, DogState
from robodog.sim.render import DogAppearance, OverheadRenderer
from robodog.sim.sim_dog import SimDog
from robodog.sim.world import World
from robodog.vision.aruco_tracker import MarkerTracker, Pose

# Each straight line between these would hit furniture, so the planner must detour.
WAYPOINTS = [(2.0, 1.9), (0.5, 2.6), (1.9, 0.35), (0.6, 0.6)]


class _Recordingtracker(TrackerPoseSource):
    """TrackerPoseSource that remembers the last measurement for the overlay."""

    last: Pose | None = None

    async def get(self) -> Pose:
        self.last = await super().get()
        return self.last


@dataclass
class DemoResult:
    frames: list[np.ndarray] = field(default_factory=list)
    reached: list[tuple[float, float]] = field(default_factory=list)
    final_error: float = math.nan
    sim_seconds: float = 0.0
    calibration: MotionCalibration | None = None
    bumps: int = 0  # sim steps in which the dog touched an obstacle or wall


async def run_demo(
    fps: float = 10.0,
    size: tuple[int, int] = (960, 540),
    waypoints: list[tuple[float, float]] | None = None,
    seed: int = 3,
) -> DemoResult:
    waypoints = waypoints or WAYPOINTS
    world = World.demo()
    planner = Planner(world)
    route: list[tuple[float, float]] = []
    model = DogModel(
        world=world,
        # true speeds deliberately differ from MotionCalibration's placeholders
        params=DogParams(forward_speed=0.12, turn_rate=math.radians(55)),
        state=DogState(x=0.6, y=0.6, heading=math.radians(100)),
        seed=seed,
    )
    # Straight down from above the room centre: sees the whole floor, and furniture hides the
    # dog least from there.
    cam = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.45, 0), size=size, hfov_deg=95)
    look = DogAppearance()
    renderer = OverheadRenderer(world, cam, look=look, noise=2, blur=3, seed=seed)
    clock = SimClock()
    camera = SimCameraSource(lambda: renderer.render(model.state), clock.now)
    tracker = MarkerTracker(cam, marker_height=look.height, marker_size=look.marker_size)
    poses = _Recordingtracker(camera, tracker)
    result = DemoResult()
    trail: list[tuple[float, float]] = []
    acc = [0.0]

    def overlay(img: np.ndarray) -> np.ndarray:
        def px(x, y, z=0.0):
            return tuple(int(v) for v in cam.project(np.array([[x, y, z]]))[0])

        for i, (wx, wy) in enumerate(waypoints):
            done = (wx, wy) in result.reached
            cv2.circle(img, px(wx, wy), 12, (0, 220, 255), -1 if done else 2, cv2.LINE_AA)
            cv2.putText(
                img,
                str(i + 1),
                px(wx + 0.08, wy + 0.08),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 220, 255),
                2,
                cv2.LINE_AA,
            )
        if route and poses.last is not None:
            pts = [px(poses.last.x, poses.last.y), *(px(x, y) for x, y in route)]
            for a, b in itertools.pairwise(pts):  # dashed
                n = max(1, int(math.dist(a, b) // 12))
                for k in range(0, n, 2):
                    p0 = (a[0] + (b[0] - a[0]) * k // n, a[1] + (b[1] - a[1]) * k // n)
                    p1 = (a[0] + (b[0] - a[0]) * (k + 1) // n, a[1] + (b[1] - a[1]) * (k + 1) // n)
                    cv2.line(img, p0, p1, (0, 140, 255), 2, cv2.LINE_AA)
        if len(trail) > 1:
            pts = np.array([px(x, y) for x, y in trail], np.int32)
            cv2.polylines(img, [pts], False, (60, 200, 60), 2, cv2.LINE_AA)
        if poses.last is not None:
            p = poses.last
            a = px(p.x, p.y, look.height)
            b = px(p.x + 0.25 * math.cos(p.heading), p.y + 0.25 * math.sin(p.heading), look.height)
            cv2.arrowedLine(img, a, b, (255, 0, 255), 3, cv2.LINE_AA, tipLength=0.3)
        c = motion.cal
        text = (
            f"t={clock.now():5.1f}s  measured fwd {c.forward_speed * 100:4.1f} cm/s, "
            f"turn {c.turn_rate_deg:4.1f} deg/s  (true 12.0 / 55.0)"
        )
        cv2.rectangle(img, (0, 0), (img.shape[1], 30), (0, 0, 0), -1)
        cv2.putText(
            img, text, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA
        )
        return img

    def on_step(dt: float) -> None:
        acc[0] += dt
        if acc[0] >= 1.0 / fps - 1e-9:
            acc[0] = 0.0
            trail.append((model.state.x, model.state.y))
            result.bumps += int(model.state.bumped)
            result.frames.append(overlay(renderer.render(model.state)))

    async with SimDog(model=model, clock=clock) as dog:
        motion = MotionController(dog, MotionCalibration())
        clock.on_advance(on_step)  # after SimDog registered model.step
        nav = Navigator(motion, poses)
        for wx, wy in waypoints:
            here = await poses.get()
            route[:] = planner.plan((here.x, here.y), (wx, wy))
            for lx, ly in list(route):
                await nav.go_to(lx, ly)
                route.pop(0)
            result.reached.append((wx, wy))
        await clock.sleep(1.0)
    s = model.state
    result.final_error = math.hypot(s.x - waypoints[-1][0], s.y - waypoints[-1][1])
    result.sim_seconds = clock.now()
    result.calibration = motion.cal
    return result


def write_video(frames: list[np.ndarray], path: Path, fps: float = 10.0, speedup: int = 3) -> None:
    """MP4, played `speedup` times faster than real time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]
    out = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), fps * speedup, (w, h))
    for f in frames:
        out.write(f)
    out.release()


def main(out: Path, fps: float = 10.0) -> DemoResult:
    result = asyncio.run(run_demo(fps=fps))
    write_video(result.frames, out, fps)
    return result
