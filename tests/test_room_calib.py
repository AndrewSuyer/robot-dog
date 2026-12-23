"""room-calib: layout files, reframe settings saved with the model, calibration in sim."""

import json
from pathlib import Path

import numpy as np
import pytest

from robodog.camera.panorama import ReframedSource, VirtualView
from robodog.camera.source import Frame
from robodog.sim.render import FloorMarker
from robodog.sim.render360 import floor_texture, render_equirect
from robodog.tools.room_calib import (
    calibrate,
    load_layout,
    reframe_meta,
    view_from_meta,
)
from robodog.vision.calibration import load_model, save_model

EXAMPLE = Path(__file__).parents[1] / "docs" / "print" / "floor-layout.example.json"


def test_example_layout_loads():
    layout = load_layout(EXAMPLE)
    assert [m.id for m in layout] == [0, 1, 2, 3]
    assert layout[2].x == pytest.approx(2.5) and layout[0].size == pytest.approx(0.15)


def test_layout_needs_two_markers(tmp_path):
    p = tmp_path / "one.json"
    p.write_text(json.dumps([{"id": 0, "x": 0, "y": 0}]))
    with pytest.raises(ValueError):
        load_layout(p)


def test_reframe_settings_round_trip_through_the_model_file(tmp_path):
    view = VirtualView(10, -80, 95, 1280, 960)
    from robodog.camera.model import CameraModel

    m = CameraModel(K=view.intrinsics(), R=np.eye(3), t=np.zeros(3), size=(1280, 960))
    save_model(m, tmp_path / "room.json", reframe_meta(view, "equirect"))
    meta = json.loads((tmp_path / "room.json").read_text())
    assert view_from_meta(meta) == (view, "equirect")
    assert np.allclose(load_model(tmp_path / "room.json").K, view.intrinsics())
    assert view_from_meta({}) is None


class Frames:
    """A fake camera: a few blank frames (camera warming up), then the real view."""

    name = "x3-sim"

    def __init__(self, image, blanks=3):
        self.image, self.blanks, self.n = image, blanks, 0

    def read(self):
        self.n += 1
        img = np.full_like(self.image, 128) if self.n <= self.blanks else self.image
        return Frame(img, float(self.n), self.n, self.name)

    def close(self):
        pass


def test_calibrate_simulated_x3_room_camera():
    layout = load_layout(EXAMPLE)
    pos = (1.4, 1.6, 2.3)
    pano = render_equirect(floor_texture(3, 3, layout), 3, 3, pos, yaw_deg=-20)
    view = VirtualView(0, -90, 100, 1600, 1200)
    src = ReframedSource(Frames(pano), view)
    model, err, _, det = calibrate(src, view.intrinsics(), np.zeros(5), (1600, 1200), layout)
    assert set(det) == {0, 1, 2, 3} and err < 2.0
    assert np.allclose(model.position, pos, atol=0.03)


def test_calibrate_reports_what_it_saw_when_markers_are_missing():
    layout = [FloorMarker(0, 0.5, 0.5), FloorMarker(1, 2.5, 0.5)]
    blank = np.full((480, 640, 3), 255, np.uint8)
    view = VirtualView(width=640, height=480)
    with pytest.raises(RuntimeError, match="need at least 2"):
        calibrate(Frames(blank, 0), view.intrinsics(), np.zeros(5), (640, 480), layout, 5)


def test_cli_parses_room_calib_and_web_reframe():
    from robodog.cli import _view_from_args, build_parser

    a = build_parser().parse_args(
        ["room-calib", "--camera", "2", "--layout", "l.json", "--reframe", "equirect",
         "--fov", "110", "--view-size", "800x600"]
    )  # fmt: skip
    assert _view_from_args(a) == VirtualView(0.0, -90.0, 110.0, 800, 600)
    w = build_parser().parse_args(["web", "--driver", "fengma", "--camera", "0"])
    assert _view_from_args(w) is None


def test_x3_video_file_to_room_calib_to_dashboard(tmp_path):
    """The H33 chain with a simulated X3 recording: room-calib, then web --calib reuses it."""
    import cv2

    from robodog.cli import _web_session, build_parser
    from robodog.tools import room_calib

    layout = load_layout(EXAMPLE)
    pano = render_equirect(floor_texture(3, 3, layout), 3, 3, (1.4, 1.6, 2.3), 15, (2880, 1440))
    clip = tmp_path / "x3.avi"
    out = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 5, (2880, 1440))
    for _ in range(5):
        out.write(pano)
    out.release()
    view = VirtualView(0, -90, 100, 1280, 960)
    calib = tmp_path / "room.json"
    assert room_calib.run(str(clip), EXAMPLE, calib, view=view, reframe_layout="auto") == 0
    model = load_model(calib)
    assert np.allclose(model.position, (1.4, 1.6, 2.3), atol=0.03)
    assert json.loads(calib.read_text())["reframe"]["layout"] == "equirect"  # "auto" resolved

    s = _web_session(
        build_parser().parse_args(["web", "--camera", str(clip), "--calib", str(calib)])
    )
    try:
        assert s.view == view and not s.can_look_around and s.tracker is not None
        assert s.camera.read().image.shape == (960, 1280, 3)
    finally:
        s.camera.close()


def test_auto_aim_finds_markers_off_to_the_side_of_a_low_camera():
    """X3 on a bookshelf in a corner: straight down sees nothing; auto-aim finds the markers."""
    from robodog.tools.room_calib import auto_aim

    layout = [
        FloorMarker(0, 1.6, 1.6, size=0.2), FloorMarker(1, 2.6, 1.5, size=0.2),
        FloorMarker(2, 2.5, 2.6, size=0.2), FloorMarker(3, 1.5, 2.5, size=0.2),
    ]  # fmt: skip
    pos = (0.3, 0.3, 1.6)
    pano = render_equirect(floor_texture(3, 3, layout), 3, 3, pos, yaw_deg=10, size=(3840, 1920))
    view = auto_aim(pano, layout)
    assert view.pitch_deg > -80  # not straight down
    src = ReframedSource(Frames(pano, 0), view)
    model, err, _, det = calibrate(src, view.intrinsics(), np.zeros(5), (1280, 960), layout)
    assert len(det) >= 3 and err < 2.0  # the farthest one may be too oblique to read
    assert np.allclose(model.position, pos, atol=0.05)


def test_room_calib_cli_with_auto_aim(tmp_path, capsys):
    import cv2

    from robodog.cli import build_parser

    layout = [
        {"id": 0, "x": 1.6, "y": 1.6, "size": 0.2}, {"id": 1, "x": 2.6, "y": 1.5, "size": 0.2},
        {"id": 2, "x": 2.5, "y": 2.6, "size": 0.2}, {"id": 3, "x": 1.5, "y": 2.5, "size": 0.2},
    ]  # fmt: skip
    (tmp_path / "layout.json").write_text(json.dumps(layout))
    markers = load_layout(tmp_path / "layout.json")
    pano = render_equirect(floor_texture(3, 3, markers), 3, 3, (0.3, 0.3, 1.6), 10, (3840, 1920))
    clip = tmp_path / "x3.avi"
    out = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"MJPG"), 5, (3840, 1920))
    for _ in range(4):
        out.write(pano)
    out.release()
    args = build_parser().parse_args(
        ["room-calib", "--camera", str(clip), "--reframe", "auto", "--auto-aim",
         "--layout", str(tmp_path / "layout.json"), "--out", str(tmp_path / "room.json")]
    )  # fmt: skip
    assert args.func(args) == 0
    assert "auto-aim:" in capsys.readouterr().out
    saved = json.loads((tmp_path / "room.json").read_text())
    assert saved["reframe"]["pitch_deg"] > -80  # the aimed view is what gets saved
    assert np.allclose(load_model(tmp_path / "room.json").position, (0.3, 0.3, 1.6), atol=0.05)
