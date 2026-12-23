"""Closed-loop `turn_to` and `go_to`: move a bit, stop, look, correct (goal G7, Phase 4).

Why "stop and look" instead of continuous steering: the dog has only four discrete motions
(forward / back / turn left / turn right, no curves), the cheap cameras have a few hundred ms
of latency, and the dog wobbles while walking. Measuring only while the dog stands still
avoids all three problems. It's slower but robust, and a good baseline to beat later.

Every step is also a free measurement of the dog's real speed. `adapt=True` updates the
`MotionCalibration` with a running average, so commands get more accurate as it drives.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from robodog.dog.motion import MotionController
from robodog.nav.pose_source import PoseSource, TrackingLost
from robodog.vision.aruco_tracker import Pose


class NavigationError(RuntimeError):
    pass


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


@dataclass
class NavConfig:
    position_tol: float = 0.05  # m
    heading_tol: float = math.radians(8)
    aim_tol: float = math.radians(15)  # re-aim before walking if off by more than this
    max_step: float = 0.40  # m, longest open-loop walk between looks
    max_turn: float = math.radians(120)  # longest open-loop turn between looks
    max_iterations: int = 25
    adapt: bool = True
    adapt_rate: float = 0.3  # weight of each new speed measurement
    min_progress: float = 0.01  # m; walking less than this means we're stuck
    recover_lost: bool = True  # marker lost right after a move: undo that move once, look again


class Navigator:
    def __init__(
        self, motion: MotionController, poses: PoseSource, config: NavConfig | None = None
    ) -> None:
        self.motion = motion
        self.poses = poses
        self.cfg = config or NavConfig()
        self.log: list[dict] = []

    def _record(self, kind: str, **data) -> None:
        self.log.append({"kind": kind, **data})

    async def _look_after(self, undo) -> tuple[Pose, bool]:
        """Pose after a move. If the camera lost the dog (walked behind furniture or out of
        view), undo the move once: the dog was visible a moment ago, so it likely is again."""
        try:
            return await self.poses.get(), False
        except TrackingLost:
            if not self.cfg.recover_lost:
                raise
            self._record("lost", action="undo last move")
            await undo()
            return await self.poses.get(), True  # still lost: TrackingLost propagates

    def _blend(self, current: float, measured: float) -> float:
        a = self.cfg.adapt_rate
        return (1 - a) * current + a * measured

    async def turn_to(self, heading: float) -> Pose:
        cal = self.motion.cal
        pose = await self.poses.get()
        for _ in range(self.cfg.max_iterations):
            err = wrap(heading - pose.heading)
            if abs(err) <= self.cfg.heading_tol:
                return pose
            cmd = max(-self.cfg.max_turn, min(self.cfg.max_turn, err))
            await self.motion.turn_radians(cmd)
            new, lost = await self._look_after(lambda c=cmd: self.motion.turn_radians(-c))
            if lost:
                pose = new
                continue  # the turn was undone: nothing to learn from it
            turned = wrap(new.heading - pose.heading)
            self._record("turn", commanded=cmd, measured=turned)
            # only learn from clean measurements: same direction, not tiny
            if self.cfg.adapt and abs(cmd) > math.radians(10) and turned * cmd > 0:
                ratio = turned / cmd
                cal.turn_rate_deg = self._blend(cal.turn_rate_deg, cal.turn_rate_deg * ratio)
            pose = new
        raise NavigationError(f"turn_to({math.degrees(heading):.0f} deg) did not converge")

    async def go_to(self, x: float, y: float, final_heading: float | None = None) -> Pose:
        cal = self.motion.cal
        pose = await self.poses.get()
        stuck = 0
        shrink = 1.0  # halved each time a step loses the dog, so the retry is more careful
        for _ in range(self.cfg.max_iterations):
            dx, dy = x - pose.x, y - pose.y
            dist = math.hypot(dx, dy)
            if dist <= self.cfg.position_tol:
                break
            bearing = math.atan2(dy, dx)
            if abs(wrap(bearing - pose.heading)) > self.cfg.aim_tol:
                pose = await self.turn_to(bearing)
                continue
            # walk along the current heading; project the goal onto it
            along = dx * math.cos(pose.heading) + dy * math.sin(pose.heading)
            step = min(self.cfg.max_step, max(along, 0.0)) * shrink
            if step < self.cfg.position_tol / 2:
                pose = await self.turn_to(bearing)
                continue
            await self.motion.forward(step)
            new, lost = await self._look_after(lambda s=step: self.motion.backward(s))
            if lost:
                pose = new
                shrink /= 2
                stuck += 1  # walking there loses the dog; repeated, it's as good as blocked
                if stuck >= 3:
                    raise NavigationError(f"the camera loses the dog towards ({x:.2f}, {y:.2f})")
                continue
            walked = (new.x - pose.x) * math.cos(pose.heading) + (new.y - pose.y) * math.sin(
                pose.heading
            )
            self._record("forward", commanded=step, measured=walked)
            if walked < self.cfg.min_progress:
                stuck += 1
                if stuck >= 2:
                    raise NavigationError(f"no progress towards ({x:.2f}, {y:.2f}): blocked?")
            else:
                stuck, shrink = 0, 1.0
                if self.cfg.adapt and step > 0.05:
                    cal.forward_speed = self._blend(
                        cal.forward_speed, cal.forward_speed * walked / step
                    )
            pose = new
        else:
            raise NavigationError(f"go_to({x:.2f}, {y:.2f}) did not converge")
        if final_heading is not None:
            pose = await self.turn_to(final_heading)
        return pose
