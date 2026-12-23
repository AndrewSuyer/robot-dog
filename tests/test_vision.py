"""Camera geometry, the sim renderer and the ArUco tracker, end to end."""

import math

import numpy as np
import pytest

from robodog.camera.model import CameraModel
from robodog.camera.source import SimCameraSource
from robodog.clock import SimClock
from robodog.dog.commands import Motion
from robodog.sim.dog_model import DogModel, DogParams, DogState
from robodog.sim.render import DogAppearance, OverheadRenderer
from robodog.sim.sim_dog import SimDog
from robodog.sim.world import World
from robodog.vision.aruco_tracker import MarkerTracker

CEILING = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.5, 0), size=(1280, 720), hfov_deg=100)


def test_projection_roundtrip_on_planes():
    cam = CameraModel.look_at((-0.3, -0.3, 2.4), (1.5, 1.5, 0), size=(1280, 720))
    pts = np.array([[0.5, 0.5], [2.0, 1.0], [1.2, 2.7]])
    for z in (0.0, 0.2):
        px = cam.project(np.column_stack([pts, np.full(3, z)]))
        back = cam.pixels_to_plane(px, z=z)
        assert np.allclose(back, pts, atol=1e-6)


def test_projection_roundtrip_with_lens_distortion():
    cam = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.5, 0), size=(1280, 720))
    cam.dist = np.array([-0.25, 0.06, 0.0, 0.0, 0.0])  # barrel distortion, like cheap lenses
    pts = np.array([[0.3, 0.4], [2.6, 2.5], [1.5, 1.5]])
    px = cam.project(np.column_stack([pts, np.zeros(3)]))
    assert np.allclose(cam.pixels_to_plane(px), pts, atol=1e-3)


def test_look_at_straight_down_is_not_mirrored():
    # +x world should appear to the right, +y world towards the top of the image
    px = CEILING.project(np.array([[1.5, 1.5, 0], [2.0, 1.5, 0], [1.5, 2.0, 0]]))
    assert px[1, 0] > px[0, 0]
    assert px[2, 1] < px[0, 1]


@pytest.mark.parametrize(
    ("x", "y", "heading"), [(0.6, 0.6, 0.3), (2.2, 2.4, 2.5), (1.0, 2.6, -1.2), (2.6, 1.6, 3.1)]
)
def test_tracker_recovers_pose_from_rendered_frame(x, y, heading):
    look = DogAppearance(marker_size=0.14)
    r = OverheadRenderer(World.demo(), CEILING, look=look, noise=3, blur=3, seed=0)
    tracker = MarkerTracker(CEILING, marker_height=look.height, marker_size=look.marker_size)
    pose = tracker.track(r.render(DogState(x=x, y=y, heading=heading)))
    assert pose is not None
    assert math.hypot(pose.x - x, pose.y - y) < 0.01
    dh = (pose.heading - heading + math.pi) % (2 * math.pi) - math.pi
    assert abs(math.degrees(dh)) < 3
    assert pose.error < 0.01


def test_tracker_returns_none_without_marker():
    blank = np.full((720, 1280, 3), 180, np.uint8)
    assert MarkerTracker(CEILING).track(blank) is None


async def test_closed_loop_measurement_of_simulated_walk():
    """Drive the sim dog and measure its displacement with the camera, as Phase 4 will."""
    clock = SimClock()
    model = DogModel(
        world=World(3, 3),
        params=DogParams(speed_noise=0, heading_drift=0),
        state=DogState(x=0.8, y=1.5, heading=0.0),
    )
    look = DogAppearance(marker_size=0.14)
    renderer = OverheadRenderer(model.world, CEILING, look=look)
    cam = SimCameraSource(lambda: renderer.render(model.state), clock.now)
    tracker = MarkerTracker(CEILING, marker_height=look.height, marker_size=look.marker_size)
    async with SimDog(model=model, clock=clock) as dog:
        before = tracker.track(cam.read().image)
        dog.move(Motion.FORWARD, hold=5.0)
        await clock.sleep(6.0)
        after = tracker.track(cam.read().image)
    measured = math.hypot(after.x - before.x, after.y - before.y)
    true = model.state.x - 0.8
    assert measured == pytest.approx(true, abs=0.01)


def test_extrinsics_from_floor_markers_in_sim(tmp_path):
    from robodog.sim.render import FloorMarker
    from robodog.vision.calibration import estimate_extrinsics, load_model, save_model

    true_cam = CameraModel.look_at((-0.2, -0.4, 2.3), (1.6, 1.4, 0), size=(1280, 720))
    layout = [
        FloorMarker(0, 0.7, 0.7),
        FloorMarker(1, 2.6, 0.5),
        FloorMarker(2, 2.7, 2.7),
        FloorMarker(3, 0.3, 2.7),
    ]
    r = OverheadRenderer(World(3, 3), true_cam, floor_markers=layout)
    img = r.render(DogState(x=1.5, y=1.5))
    detections = MarkerTracker(true_cam).detect(img)
    assert {0, 1, 2, 3} <= set(detections)
    est, err = estimate_extrinsics(true_cam.K, true_cam.dist, detections, layout, true_cam.size)
    assert err < 1.0
    assert np.allclose(est.position, true_cam.position, atol=0.02)
    save_model(est, tmp_path / "cam.json")
    again = load_model(tmp_path / "cam.json")
    assert np.allclose(again.R, est.R) and np.allclose(again.t, est.t)


def test_intrinsics_from_synthetic_checkerboard_views():
    from robodog.vision.calibration import calibrate_from_corners, checkerboard_points

    true = CameraModel.look_at((0, 0, 1), (0, 0, 0), size=(1280, 720), hfov_deg=100)
    true.dist = np.array([-0.2, 0.05, 0.0, 0.0, 0.0])
    board = checkerboard_points((9, 6), 0.025)
    rng = np.random.default_rng(0)
    views = []
    for _ in range(12):
        # board ~0.4-0.7 m away at random tilts
        cam = CameraModel.look_at(
            (rng.uniform(-0.2, 0.3), rng.uniform(-0.2, 0.2), rng.uniform(0.4, 0.7)),
            (0.1, 0.06, 0),
            size=true.size,
            hfov_deg=100,
        )
        cam.dist = true.dist
        px = cam.project(board) + rng.normal(0, 0.1, (len(board), 2))
        views.append(px)
    res = calibrate_from_corners(views, (9, 6), 0.025, true.size)
    assert res.rms < 0.5
    assert res.K[0, 0] == pytest.approx(true.K[0, 0], rel=0.02)
    assert res.dist[0] == pytest.approx(-0.2, abs=0.05)
