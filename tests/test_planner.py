"""A* planner: straight when clear, around obstacles otherwise, never through them."""

import itertools
import math

import pytest

from robodog.nav.planner import NoPath, Planner, path_length
from robodog.sim.world import Box, World


def clear_of_obstacles(world, start, waypoints, clearance):
    pts = [start, *waypoints]
    for a, b in itertools.pairwise(pts):
        n = int(math.dist(a, b) / 0.01) + 1
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            if any(o.distance(x, y) < clearance for o in world.obstacles):
                return False
    return True


def test_open_room_is_one_straight_leg():
    p = Planner(World(3, 3))
    assert p.plan((0.5, 0.5), (2.5, 2.5)) == [(2.5, 2.5)]


def test_goes_around_a_wall_with_a_gap():
    # A wall across the room with a gap near the top: the dog must go through the gap.
    world = World(3, 3, [Box(1.4, 0.0, 1.6, 2.2)])
    p = Planner(world)
    start, goal = (0.5, 0.5), (2.5, 0.5)
    wps = p.plan(start, goal)
    assert wps[-1] == goal and len(wps) >= 2
    assert clear_of_obstacles(world, start, wps, 0.12)
    assert max(y for _, y in wps) > 2.2  # went over the top of the wall
    assert path_length(start, wps) < 2 * (2.2 - 0.5) + 2.0 + 0.6  # close to the shortest route


def test_demo_room_route_is_short_and_safe():
    world = World.demo()
    p = Planner(world)
    start, goal = (0.4, 1.35), (2.6, 1.35)
    wps = p.plan(start, goal)
    assert clear_of_obstacles(world, start, wps, 0.12)
    assert len(wps) <= 4  # smoothing leaves only a few corners


def test_goal_inside_obstacle_or_walled_off():
    world = World(3, 3, [Box(1.4, 0.0, 1.6, 3.0)])  # wall from floor to ceiling
    p = Planner(world)
    with pytest.raises(NoPath):
        p.plan((0.5, 0.5), (1.5, 1.5))  # inside the wall
    with pytest.raises(NoPath):
        p.plan((0.5, 0.5), (2.5, 1.5))  # other side, no gap


def test_start_brushing_an_obstacle_still_plans():
    world = World(3, 3, [Box(1.0, 1.0, 1.4, 1.4)])
    p = Planner(world)
    wps = p.plan((0.92, 1.2), (2.5, 2.5))  # start inside the safety margin
    assert wps[-1] == (2.5, 2.5)


def test_room_file_round_trips_through_the_dashboard_format():
    import json
    from pathlib import Path

    from robodog.web.session import RobotSession

    example = Path(__file__).parents[1] / "docs" / "print" / "room.example.json"
    world = World.from_dict(json.loads(example.read_text()))
    assert world.width == 3.0 and len(world.obstacles) == 2
    sent = RobotSession.world_json(
        type("S", (), {"world": world, "camera_model": None, "learned": []})()
    )
    assert World.from_dict(sent) == world
    with pytest.raises(ValueError):
        World.from_dict({"width": 1, "height": 1, "obstacles": [{"type": "sofa"}]})
