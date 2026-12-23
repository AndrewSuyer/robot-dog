"""Protocol-independent vocabulary of things the dog can be told to do.

These names come from the dog's own remote (photo: docs/hardware/photos/remote-front.jpg),
so anything here maps to a physical button. Wire protocols (dog/protocols/*) translate these
into bytes; drivers send them; the recorder logs them.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import StrEnum


class Motion(StrEnum):
    """Continuous locomotion: the dog keeps doing it until told otherwise (or the deadman fires)."""

    FORWARD = "forward"
    BACKWARD = "backward"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    STOP = "stop"


class Trick(StrEnum):
    """Canned actions, one per remote button. They play out on their own and then end."""

    DANCE = "dance"
    SWIM = "swim"
    PATROL = "patrol"
    URINATE = "urinate"
    STUDY = "study"
    GREET = "greet"
    AI = "ai"
    COQUETRY = "coquetry"  # "act cute"
    BLESSING = "blessing"
    KUNGFU = "kungfu"
    SIT_DOWN = "sit_down"
    GET_DOWN = "get_down"  # lie down
    HANDSTAND = "handstand"
    PUSH_UP = "push_up"
    MUSIC = "music"
    # Toggle buttons rather than tricks, but sent the same way (a momentary press).
    LIGHT = "light"


@dataclass(frozen=True)
class LegPose:
    """Target angle of each leg in degrees (0 = straight down, positive = swung forward).

    The dog has one motor per leg (sibling teardowns), so a "joint" is a whole leg. Whether the
    Atlas can hold arbitrary angles is unknown; the Rapidpower protocol offers ~6 discrete
    positions per leg, and drivers snap to the nearest supported value.
    """

    front_left: float = 0.0
    front_right: float = 0.0
    back_left: float = 0.0
    back_right: float = 0.0

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.front_left, self.front_right, self.back_left, self.back_right)


@dataclass(frozen=True)
class Command:
    """One instruction to the dog.

    `t` is the issuing clock's time (wall-clock seconds for real drivers, simulated seconds in
    the simulator), so recorded sessions can be replayed on the same timeline.
    """

    kind: Motion | Trick | LegPose
    t: float = field(default_factory=time.time)
    source: str = "api"  # who issued it: api, teleop, planner, deadman, connect, close, ...
    hold: float | None = None  # seconds a motion should last before the deadman stops it

    def to_json(self) -> dict:
        if isinstance(self.kind, LegPose):
            kind: object = {"leg_pose": self.kind.as_tuple()}
        else:
            kind = {type(self.kind).__name__.lower(): self.kind.value}
        out = {"t": self.t, "source": self.source, **kind}
        if self.hold is not None:
            out["hold"] = self.hold
        return out  # type: ignore[return-value]
