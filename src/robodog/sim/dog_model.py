"""Kinematic model of the toy dog: commands in, pose out.

The real dog walks by swinging whole legs with one motor each, on small passive wheels, so a
unicycle model (forward speed v, turn rate w) is a fair first approximation. **All numbers in
DogParams are placeholders** until the dog is measured (hardware task H7, then the ArUco
tracker in Phase 4 fits them properly). Noise is included on purpose, so that software tested
here can't rely on perfectly repeatable motion, which the real dog won't give.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from robodog.dog.commands import Command, LegPose, Motion, Trick
from robodog.sim.world import World


@dataclass
class DogParams:
    forward_speed: float = 0.08  # m/s       PLACEHOLDER
    backward_speed: float = 0.06  # m/s      PLACEHOLDER
    turn_rate: float = math.radians(40)  # rad/s  PLACEHOLDER
    tau: float = 0.25  # s, first-order response lag  PLACEHOLDER
    radius: float = 0.12  # m, collision radius (body ~32 x 17 cm)
    speed_noise: float = 0.10  # relative, drawn per motion command
    heading_drift: float = math.radians(4)  # rad/s random-walk while walking
    trick_duration: float = 4.0  # s, how long a trick keeps the dog busy  PLACEHOLDER


@dataclass
class DogState:
    x: float = 0.5
    y: float = 0.5
    heading: float = 0.0
    v: float = 0.0
    w: float = 0.0
    motion: Motion = Motion.STOP
    trick: Trick | None = None
    trick_left: float = 0.0
    legs: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    gait_phase: float = 0.0
    bumped: bool = False
    t: float = 0.0


@dataclass
class DogModel:
    world: World = field(default_factory=World.demo)
    params: DogParams = field(default_factory=DogParams)
    state: DogState = field(default_factory=DogState)
    seed: int | None = None

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self._speed_scale = 1.0

    def apply(self, cmd: Command) -> None:
        s = self.state
        if isinstance(cmd.kind, Motion):
            if s.trick is not None and cmd.kind is not Motion.STOP:
                return  # busy performing a trick; the real dog likely ignores it too
            s.motion = cmd.kind
            if cmd.kind is Motion.STOP:
                s.trick, s.trick_left = None, 0.0
            self._speed_scale = max(0.0, self.rng.gauss(1.0, self.params.speed_noise))
        elif isinstance(cmd.kind, Trick):
            s.motion = Motion.STOP
            if cmd.kind is not Trick.LIGHT:
                s.trick, s.trick_left = cmd.kind, self.params.trick_duration
        elif isinstance(cmd.kind, LegPose):
            s.legs = cmd.kind.as_tuple()

    def targets(self) -> tuple[float, float]:
        p, m = self.params, self.state.motion
        k = self._speed_scale
        return {
            Motion.FORWARD: (p.forward_speed * k, 0.0),
            Motion.BACKWARD: (-p.backward_speed * k, 0.0),
            Motion.TURN_LEFT: (0.0, p.turn_rate * k),
            Motion.TURN_RIGHT: (0.0, -p.turn_rate * k),
        }.get(m, (0.0, 0.0))

    def step(self, dt: float) -> DogState:
        s, p = self.state, self.params
        s.t += dt
        if s.trick is not None:
            s.trick_left -= dt
            if s.trick_left <= 0:
                s.trick, s.trick_left = None, 0.0
        v_t, w_t = self.targets()
        a = 1.0 - math.exp(-dt / p.tau)
        s.v += (v_t - s.v) * a
        s.w += (w_t - s.w) * a
        if abs(s.v) > 1e-4 or abs(s.w) > 1e-4:
            s.heading += self.rng.gauss(0.0, p.heading_drift * math.sqrt(dt))
            s.gait_phase = (s.gait_phase + dt * 2.0 * math.pi * 1.5) % (2 * math.pi)
        s.heading = (s.heading + s.w * dt + math.pi) % (2 * math.pi) - math.pi
        nx = s.x + s.v * math.cos(s.heading) * dt
        ny = s.y + s.v * math.sin(s.heading) * dt
        if self.world.collides(nx, ny, p.radius):
            s.bumped = True
            s.v = 0.0
        else:
            s.bumped = False
            s.x, s.y = nx, ny
        return s
