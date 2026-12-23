r"""Path planning around obstacles: A* on a grid, then straightened into a few waypoints.

Goal G5 ("navigate a room around obstacles"). The navigator (`navigator.py`) can only drive
in a straight line to a point. This module picks *which* points: a route around the furniture
that the stop-and-look navigator then follows one leg at a time.

How it works (a classic robotics recipe, good to know):
1. **Occupancy grid**: chop the floor into small squares (5 cm). A square is "blocked" if a dog
   standing there would hit a wall or obstacle. "Would hit" uses the dog's radius plus a safety
   margin; this is called *inflating* the obstacles, so the dog can be treated as a point.
2. **A\*** finds the shortest chain of free squares from start to goal (8 neighbours,
   diagonal steps cost √2). It is Dijkstra's algorithm plus a hint (the straight-line distance
   to the goal) that makes it search towards the goal first.
3. **Smoothing**: the grid path zig-zags. Drop every waypoint that the dog can skip in a
   straight line without crossing a blocked square ("line of sight"). Fewer waypoints means
   fewer stops to look and turn.

The obstacle map comes from `World` (known furniture in the simulator, or measured by hand).
Later it can come from the room camera (an occupancy grid seen from above).
"""

from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import dataclass

import numpy as np

from robodog.sim.world import Box, World


class NoPath(RuntimeError):
    pass


@dataclass(frozen=True)
class PlannerConfig:
    cell: float = 0.05  # m, grid resolution
    radius: float = 0.12  # m, the dog's collision radius (sim DogModel)
    margin: float = 0.10  # m, extra clearance: overshoot and tracking errors must not cause bumps


class Planner:
    def __init__(self, world: World, config: PlannerConfig | None = None) -> None:
        self.world = world
        self.cfg = config or PlannerConfig()
        c = self.cfg.cell
        self.nx, self.ny = math.ceil(world.width / c), math.ceil(world.height / c)
        clearance = self.cfg.radius + self.cfg.margin
        self.blocked = np.zeros((self.nx, self.ny), bool)
        for i in range(self.nx):
            for j in range(self.ny):
                self.blocked[i, j] = world.collides(*self.center(i, j), clearance)

    # ------------------------------------------------------------ grid helpers
    def cell_of(self, x: float, y: float) -> tuple[int, int]:
        c = self.cfg.cell
        return (min(max(int(x / c), 0), self.nx - 1), min(max(int(y / c), 0), self.ny - 1))

    def center(self, i: int, j: int) -> tuple[float, float]:
        c = self.cfg.cell
        return ((i + 0.5) * c, (j + 0.5) * c)

    def free(self, x: float, y: float) -> bool:
        return not self.blocked[self.cell_of(x, y)]

    def line_free(self, a: tuple[float, float], b: tuple[float, float]) -> bool:
        """True if the straight segment a→b crosses no blocked cell (sampled every 1/4 cell)."""
        n = max(1, int(math.dist(a, b) / (self.cfg.cell / 4)))
        return all(
            self.free(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            for k in range(n + 1)
        )

    def _nearest_free(self, cell: tuple[int, int], max_r: int = 6) -> tuple[int, int]:
        """The start can sit in an inflated cell (the dog brushed an obstacle): step out."""
        if not self.blocked[cell]:
            return cell
        best = None
        for r in range(1, max_r + 1):
            for di in range(-r, r + 1):
                for dj in range(-r, r + 1):
                    i, j = cell[0] + di, cell[1] + dj
                    if 0 <= i < self.nx and 0 <= j < self.ny and not self.blocked[i, j]:
                        d = di * di + dj * dj
                        if best is None or d < best[0]:
                            best = (d, (i, j))
            if best:
                return best[1]
        raise NoPath("start is deep inside an obstacle")

    # ------------------------------------------------------------ planning
    def plan(
        self, start: tuple[float, float], goal: tuple[float, float]
    ) -> list[tuple[float, float]]:
        """Waypoints from start to goal (start excluded, goal included)."""
        if not self.free(*goal):
            raise NoPath(f"goal ({goal[0]:.2f}, {goal[1]:.2f}) is too close to an obstacle or wall")
        if self.line_free(start, goal):
            return [goal]
        s = self._nearest_free(self.cell_of(*start))
        g = self.cell_of(*goal)
        cells = self._astar(s, g)
        pts = [self.center(*c) for c in cells]
        pts[-1] = goal
        return self._smooth([start, *pts])[1:]

    def _astar(self, s: tuple[int, int], g: tuple[int, int]) -> list[tuple[int, int]]:
        def h(c: tuple[int, int]) -> float:
            return math.hypot(c[0] - g[0], c[1] - g[1])

        steps = [(di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]
        openq: list[tuple[float, float, tuple[int, int]]] = [(h(s), 0.0, s)]
        came: dict[tuple[int, int], tuple[int, int]] = {}
        cost = {s: 0.0}
        while openq:
            _, gc, cur = heapq.heappop(openq)
            if cur == g:
                path = [cur]
                while cur in came:
                    cur = came[cur]
                    path.append(cur)
                return path[::-1]
            if gc > cost.get(cur, math.inf):
                continue
            for di, dj in steps:
                nb = (cur[0] + di, cur[1] + dj)
                if not (0 <= nb[0] < self.nx and 0 <= nb[1] < self.ny) or self.blocked[nb]:
                    continue
                if (
                    di
                    and dj
                    and (self.blocked[cur[0] + di, cur[1]] or self.blocked[cur[0], cur[1] + dj])
                ):
                    continue  # no cutting corners diagonally past an obstacle
                nc = gc + (math.sqrt(2) if di and dj else 1.0)
                if nc < cost.get(nb, math.inf):
                    cost[nb], came[nb] = nc, cur
                    heapq.heappush(openq, (nc + h(nb), nc, nb))
        raise NoPath("no route: the goal is walled off")

    def _smooth(self, pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        out = [pts[0]]
        i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self.line_free(pts[i], pts[j]):
                j -= 1
            out.append(pts[j])
            i = j
        return out


def path_length(start: tuple[float, float], waypoints: list[tuple[float, float]]) -> float:
    pts = [start, *waypoints]
    return sum(math.dist(a, b) for a, b in itertools.pairwise(pts))


async def follow_route(
    nav,
    planner_for,
    world: World,
    goal: tuple[float, float],
    on_route=None,
    max_bumps: int = 3,
    on_leg=None,
) -> list[Box]:
    """Plan and drive to `goal`, learning unknown furniture by bumping into it.

    If the dog makes no progress (it walked into something that isn't on the map), a small
    box is added just in front of it, a new route is planned, and the drive continues. That's
    the simplest form of *mapping by touch*. `planner_for(world)` builds a planner (so the
    caller decides the grid and margins); `on_route(route)` is told every new route.
    Returns the boxes it learned. Gives up after `max_bumps` bumps.
    """
    from robodog.nav.navigator import NavigationError

    learned: list[Box] = []
    while True:
        here = await nav.poses.get()
        route = planner_for(world).plan((here.x, here.y), goal)
        if on_route is not None:
            on_route(route)
        try:
            for i, (wx, wy) in enumerate(route, 1):
                if on_leg is not None:
                    on_leg(i, len(route), wx, wy)
                await nav.go_to(wx, wy)
            return learned
        except NavigationError as e:
            if "no progress" not in str(e) or len(learned) >= max_bumps:
                raise
            p = await nav.poses.get()
            cx = p.x + 0.17 * math.cos(p.heading)  # just in front of the nose
            cy = p.y + 0.17 * math.sin(p.heading)
            box = Box(cx - 0.08, cy - 0.08, cx + 0.08, cy + 0.08)
            world.obstacles.append(box)
            learned.append(box)
            nav._record("bump", x=cx, y=cy)
