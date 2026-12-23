"""The room: walls and obstacles, with simple circle-vs-shape collision checks."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Box:
    """Axis-aligned rectangular obstacle (e.g. a box or a chair footprint)."""

    x0: float
    y0: float
    x1: float
    y1: float

    def distance(self, x: float, y: float) -> float:
        dx = max(self.x0 - x, 0.0, x - self.x1)
        dy = max(self.y0 - y, 0.0, y - self.y1)
        return math.hypot(dx, dy)


@dataclass(frozen=True)
class Disc:
    """Round obstacle (e.g. a bin or a table leg)."""

    x: float
    y: float
    r: float

    def distance(self, x: float, y: float) -> float:
        return max(0.0, math.hypot(x - self.x, y - self.y) - self.r)


Obstacle = Box | Disc


@dataclass
class World:
    width: float = 3.0
    height: float = 3.0
    obstacles: list[Obstacle] = field(default_factory=list)

    def collides(self, x: float, y: float, radius: float) -> bool:
        if not (radius <= x <= self.width - radius and radius <= y <= self.height - radius):
            return True
        return any(o.distance(x, y) < radius for o in self.obstacles)

    @classmethod
    def from_dict(cls, d: dict) -> World:
        """Room file format (also what the dashboard sends the browser), metres:
        {"width": 3, "height": 3, "obstacles": [{"type": "box", "x0":, "y0":, "x1":, "y1":},
        {"type": "disc", "x":, "y":, "r":}]}"""
        obs: list[Obstacle] = []
        for o in d.get("obstacles", []):
            kind = o.get("type")
            if kind == "box":
                obs.append(Box(*(float(o[k]) for k in ("x0", "y0", "x1", "y1"))))
            elif kind == "disc":
                obs.append(Disc(float(o["x"]), float(o["y"]), float(o["r"])))
            else:
                raise ValueError(f"unknown obstacle type {kind!r} (use 'box' or 'disc')")
        return cls(float(d["width"]), float(d["height"]), obs)

    @classmethod
    def demo(cls) -> World:
        """A 3 x 3 m room with a few obstacles, used by examples and the teleop sim."""
        return cls(
            3.0,
            3.0,
            [Box(1.2, 1.2, 1.6, 1.5), Disc(0.7, 2.2, 0.15), Box(2.2, 0.4, 2.5, 1.0)],
        )
