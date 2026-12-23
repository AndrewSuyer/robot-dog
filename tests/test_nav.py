"""Closed-loop navigation and motion calibration against the simulator.

The simulated dog's true speeds are deliberately different from the controller's placeholder
calibration, and noisy: the loop must cope, as it will have to with the real dog.
"""

import math

import pytest

from robodog.camera.model import CameraModel
from robodog.camera.source import SimCameraSource
from robodog.clock import SimClock
from robodog.dog.motion import MotionCalibration, MotionController
from robodog.nav.calibrate import calibrate_motion, fit_line
from robodog.nav.navigator import NavConfig, NavigationError, Navigator
from robodog.nav.pose_source import TrackerPoseSource, TrackingLost, TruthPoseSource
from robodog.sim.dog_model import DogModel, DogParams, DogState
from robodog.sim.render import DogAppearance, OverheadRenderer
from robodog.sim.sim_dog import SimDog
from robodog.sim.world import Box, World
from robodog.vision.aruco_tracker import MarkerTracker

TRUE = DogParams(forward_speed=0.13, backward_speed=0.09, turn_rate=math.radians(65))


def _model(seed=1, world=None, **state) -> DogModel:
    return DogModel(
        world=world or World(3, 3),
        params=TRUE,
        state=DogState(**({"x": 1.5, "y": 1.5, "heading": 0.0} | state)),
        seed=seed,
    )


@pytest.mark.parametrize("seed", [1, 2, 3])
async def test_go_to_converges_despite_wrong_calibration(seed):
    clock = SimClock()
    model = _model(seed, x=0.5, y=0.5, heading=2.0)
    poses = TruthPoseSource(model, pos_noise=0.003, heading_noise=math.radians(1), seed=seed)
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog, MotionCalibration()), poses)
        pose = await nav.go_to(2.4, 2.2, final_heading=-math.pi / 2)
    s = model.state
    assert math.hypot(s.x - 2.4, s.y - 2.2) < 0.07
    assert abs(math.degrees(s.heading + math.pi / 2)) < 12
    assert pose is not None
    # online adaptation moved the calibration towards the truth
    assert nav.motion.cal.forward_speed > 0.10


async def test_go_to_through_the_camera_pipeline():
    clock = SimClock()
    model = _model(4, x=0.6, y=2.3, heading=0.0)
    cam_model = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.5, 0), (1280, 720), hfov_deg=100)
    look = DogAppearance()
    renderer = OverheadRenderer(model.world, cam_model, look=look, noise=2, blur=3, seed=0)
    camera = SimCameraSource(lambda: renderer.render(model.state), clock.now)
    tracker = MarkerTracker(cam_model, marker_height=look.height, marker_size=look.marker_size)
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog), TrackerPoseSource(camera, tracker))
        await nav.go_to(2.3, 0.8)
    assert math.hypot(model.state.x - 2.3, model.state.y - 0.8) < 0.07


async def test_go_to_reports_blocked_path_and_leaves_dog_stopped():
    clock = SimClock()
    wall = World(3, 3, obstacles=[Box(1.4, 0.0, 1.6, 3.0)])
    model = _model(5, world=wall, x=0.6, y=1.5, heading=0.0)
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog), TruthPoseSource(model))
        with pytest.raises(NavigationError, match="blocked"):
            await nav.go_to(2.5, 1.5)
        await clock.sleep(1.0)
        assert model.state.v == pytest.approx(0, abs=1e-3)


async def test_tracking_lost_when_marker_out_of_view():
    clock = SimClock()
    model = _model(x=1.5, y=1.5)
    cam_model = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.5, 0), (1280, 720), hfov_deg=100)
    renderer = OverheadRenderer(model.world, cam_model, look=DogAppearance(marker_id=9))
    camera = SimCameraSource(lambda: renderer.render(model.state), clock.now)
    with pytest.raises(TrackingLost):
        await TrackerPoseSource(camera, MarkerTracker(cam_model)).get()


def test_fit_line_recovers_rate_and_offset():
    f = fit_line([(1, 0.13 - 0.02), (2, 0.26 - 0.02), (3, 0.39 - 0.02)])
    assert f.rate == pytest.approx(0.13)
    assert f.offset == pytest.approx(-0.02)
    assert f.residual < 1e-9


async def test_motion_calibration_recovers_true_speeds():
    clock = SimClock()
    params = DogParams(
        forward_speed=0.13,
        backward_speed=0.09,
        turn_rate=math.radians(65),
        speed_noise=0.03,
        heading_drift=math.radians(1),
    )
    model = DogModel(world=World(3, 3), params=params, state=DogState(x=1.5, y=1.5), seed=7)
    async with SimDog(model=model, clock=clock) as dog:
        cal, fits = await calibrate_motion(
            MotionController(dog), TruthPoseSource(model, pos_noise=0.002, seed=7)
        )
    assert cal.forward_speed == pytest.approx(0.13, rel=0.1)
    assert cal.backward_speed == pytest.approx(0.09, rel=0.1)
    assert cal.turn_rate_deg == pytest.approx(65, rel=0.1)
    assert set(fits) == {"forward", "backward", "turn_left", "turn_right"}
    # the routine stays roughly in place
    assert math.hypot(model.state.x - 1.5, model.state.y - 1.5) < 0.5


def test_navigator_config_defaults_are_sane():
    c = NavConfig()
    assert c.max_turn < math.pi  # a turn must stay unambiguous after angle wrapping


async def test_sim_demo_runs_and_records_frames():
    from robodog.sim.demo import run_demo

    r = await run_demo(fps=2.0, waypoints=[(1.6, 0.7)])  # 960x540: smaller loses the marker
    assert r.reached == [(1.6, 0.7)]
    assert r.final_error < 0.07
    assert len(r.frames) > 5 and r.frames[0].shape == (540, 960, 3)


@pytest.mark.parametrize("seed", [1, 2])
async def test_planned_route_around_obstacles_without_bumping(seed):
    from robodog.nav.planner import Planner

    world = World.demo()
    planner = Planner(world)
    bumps = []
    collides = world.collides

    def counting(x, y, r):  # every bump the simulated dog makes from here on
        hit = collides(x, y, r)
        if hit:
            bumps.append((x, y))
        return hit

    world.collides = counting
    clock = SimClock()
    model = _model(seed, world=world, x=0.6, y=0.6, heading=0.8)
    poses = TruthPoseSource(model, pos_noise=0.003, heading_noise=math.radians(1), seed=seed)
    route = planner.plan((0.6, 0.6), (2.0, 2.0))  # straight line would cross the centre box
    assert len(route) >= 2
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog, MotionCalibration()), poses)
        for x, y in route:
            await nav.go_to(x, y)
    s = model.state
    assert math.hypot(s.x - 2.0, s.y - 2.0) < 0.07
    assert bumps == []


async def test_sim_demo_full_route_plans_around_furniture():
    from robodog.sim.demo import WAYPOINTS, run_demo

    r = await run_demo(fps=1.0)
    assert r.reached == WAYPOINTS
    assert r.final_error < 0.07
    assert r.bumps == 0


class _BlindZone:
    """Truth poses, except the camera can't see the dog where y > `blind_y` (behind a sofa)."""

    def __init__(self, model, blind_y):
        self.inner = TruthPoseSource(model, pos_noise=0.003, seed=1)
        self.model, self.blind_y = model, blind_y

    async def get(self):
        if self.model.state.y > self.blind_y:
            raise TrackingLost("marker not seen")
        return await self.inner.get()


async def test_lost_after_overshoot_undoes_the_step_and_still_arrives():
    clock = SimClock()
    model = _model(1, x=1.5, y=0.6, heading=math.pi / 2)
    poses = _BlindZone(model, blind_y=1.65)  # just past the goal
    async with SimDog(model=model, clock=clock) as dog:
        # placeholder speeds: the true dog walks ~60% further than commanded at first
        nav = Navigator(MotionController(dog, MotionCalibration()), poses)
        await nav.go_to(1.5, 1.6)
    assert any(r["kind"] == "lost" for r in nav.log)
    assert math.hypot(model.state.x - 1.5, model.state.y - 1.6) < 0.07


async def test_lost_for_good_still_raises():
    clock = SimClock()
    model = _model(1, x=1.5, y=0.6, heading=math.pi / 2)
    poses = _BlindZone(model, blind_y=0.65)  # anything forward is invisible, even after undo
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog, MotionCalibration()), poses)
        with pytest.raises((TrackingLost, NavigationError)):
            await nav.go_to(1.5, 2.0)


async def test_unknown_furniture_is_learned_by_bumping_and_avoided():
    from robodog.nav.planner import Planner, follow_route

    clock = SimClock()
    hidden = Box(1.4, 1.35, 1.6, 1.65)  # really there, but nobody drew it on the map
    model = _model(1, world=World(3, 3, [hidden]), x=0.6, y=1.5, heading=0.0)
    poses = TruthPoseSource(model, pos_noise=0.003, heading_noise=math.radians(1), seed=1)
    known = World(3, 3)  # the map the planner uses: empty
    routes = []
    async with SimDog(model=model, clock=clock) as dog:
        nav = Navigator(MotionController(dog, MotionCalibration()), poses)
        learned = await follow_route(nav, Planner, known, (2.4, 1.5), on_route=routes.append)
    assert 1 <= len(learned) <= 3 and known.obstacles == learned
    assert len(routes) == len(learned) + 1 and len(routes[-1]) >= 2  # detoured
    assert math.hypot(model.state.x - 2.4, model.state.y - 1.5) < 0.07
