"""X3 on the dog: find the dog's own pose from wall markers in a simulated 360° image."""

import math

import numpy as np
import pytest

from robodog.sim.render360 import floor_texture, render_equirect
from robodog.vision.self_localize import WallMarker, detect_rays, localize

ROOM = (3.0, 3.0)
HEIGHT = 0.25  # X3 lens centre on the dog's back [Inferred: dog ~17 cm + mount]
# One marker per wall at lens height, plus one more on the long side: like taping sheets up.
WALLS = [
    WallMarker(10, 1.5, 0.0, HEIGHT, 90),  # south wall, facing north
    WallMarker(11, 3.0, 1.2, HEIGHT, 180),  # east wall
    WallMarker(12, 1.0, 3.0, HEIGHT, -90),  # north wall
    WallMarker(13, 0.0, 1.8, HEIGHT, 0),  # west wall
    WallMarker(14, 2.2, 3.0, HEIGHT, -90),
]


@pytest.mark.parametrize(
    ("x", "y", "heading_deg"), [(1.5, 1.5, 0), (0.8, 2.1, 135), (2.3, 0.7, -60)]
)
def test_dog_finds_itself_from_wall_markers(x, y, heading_deg):
    tex = floor_texture(*ROOM, [])
    pano = render_equirect(
        tex, *ROOM, (x, y, HEIGHT), yaw_deg=heading_deg, size=(3840, 1920), wall_markers=WALLS
    )
    rays = detect_rays(pano)
    assert len(rays) >= 3
    pose = localize(rays, WALLS, HEIGHT, ROOM)
    assert math.hypot(pose.x - x, pose.y - y) < 0.05
    dh = math.degrees(math.atan2(math.sin(pose.heading - math.radians(heading_deg)),
                                 math.cos(pose.heading - math.radians(heading_deg))))  # fmt: skip
    assert abs(dh) < 3
    assert pose.error_deg < 1.0


def test_corners_face_the_viewer():
    m = WallMarker(1, 1.0, 0.0, 0.3, 90, size=0.2)  # on the south wall, facing +y
    c = m.corners()
    assert np.allclose(c[:, 1], 0.0)
    # facing the south wall from inside the room (looking -y), your right hand points to -x
    assert c[0, 2] > c[3, 2] and c[1, 0] < c[0, 0]


def test_needs_two_markers():
    with pytest.raises(ValueError):
        localize({10: np.zeros((4, 3))}, WALLS, HEIGHT, ROOM)


def test_self_locate_command_on_a_saved_frame(tmp_path, capsys):
    from pathlib import Path

    import cv2

    from robodog.cli import build_parser

    walls = Path(__file__).parents[1] / "docs" / "print" / "walls.example.json"
    pano = render_equirect(
        floor_texture(*ROOM, []), *ROOM, (1.2, 1.4, HEIGHT), yaw_deg=40, size=(3840, 1920),
        wall_markers=WALLS,
    )  # fmt: skip
    cv2.imwrite(str(tmp_path / "x3.png"), pano)
    args = build_parser().parse_args(
        ["self-locate", "--image", str(tmp_path / "x3.png"), "--walls", str(walls)]
    )
    assert args.func(args) == 0
    out = capsys.readouterr().out
    assert "dog at x=1.20 m, y=1.40 m, heading 40°" in out


def test_dashboard_navigates_from_the_dogs_own_360_view(tmp_path):
    """web --walls: the session's tracker is the dog's self-localization."""
    from pathlib import Path

    import cv2

    from robodog.cli import _web_session, build_parser

    walls = Path(__file__).parents[1] / "docs" / "print" / "walls.example.json"
    pano = render_equirect(
        floor_texture(*ROOM, []), *ROOM, (2.0, 1.0, HEIGHT), yaw_deg=-70, size=(3840, 1920),
        wall_markers=WALLS,
    )  # fmt: skip
    clip = tmp_path / "x3-on-dog.avi"
    out = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 5, (3840, 1920))
    out.write(pano)
    out.release()
    args = build_parser().parse_args(["web", "--camera", str(clip), "--walls", str(walls)])
    s = _web_session(args)
    try:
        _, pose = s._process(s.camera.read().image)
    finally:
        s.camera.close()
    assert s.camera_model is None and s.state_json()["can_navigate"]
    assert math.hypot(pose.x - 2.0, pose.y - 1.0) < 0.05
    assert abs(math.degrees(pose.heading) + 70) < 3


def test_self_locate_live_camera_skips_dark_startup_frames(tmp_path, capsys):
    from pathlib import Path

    import cv2

    from robodog.cli import build_parser

    walls = Path(__file__).parents[1] / "docs" / "print" / "walls.example.json"
    pano = render_equirect(
        floor_texture(*ROOM, []), *ROOM, (1.6, 2.0, HEIGHT), yaw_deg=100, size=(1920, 960),
        wall_markers=WALLS,
    )  # fmt: skip
    clip = tmp_path / "x3.avi"
    out = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 5, (1920, 960))
    for _ in range(3):
        out.write(np.zeros_like(pano))  # camera warming up
    out.write(pano)
    out.release()
    args = build_parser().parse_args(["self-locate", "--camera", str(clip), "--walls", str(walls)])
    assert args.func(args) == 0
    assert "dog at x=1.60 m, y=2.00 m, heading 100°" in capsys.readouterr().out
