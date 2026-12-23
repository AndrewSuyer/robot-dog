"""Dashboard server: page, state stream, driving with the deadman, and stop on disconnect."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from robodog.web.server import create_app
from robodog.web.session import sim_session


def _client():
    # 960x540: smaller frames make the marker too small to detect (see logbook 003 sweep)
    return TestClient(create_app(lambda: sim_session(fps=10, size=(960, 540))))


def _state(ws, pred, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        m = ws.receive_json()
        if m["type"] == "state" and pred(m):
            return m
    raise AssertionError("condition not reached")


def test_page_and_world_message():
    with _client() as c:
        assert "robodog" in c.get("/").text
        with c.websocket_connect("/ws") as ws:
            world = ws.receive_json()
            assert world["type"] == "world" and world["width"] == 3.0
            assert "dance" in world["tricks"]
            _state(ws, lambda m: m["driver"] == "sim")


def test_drive_then_deadman_stops_when_renewals_stop():
    with _client() as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "drive", "motion": "forward"})
        _state(ws, lambda m: m["motion"] == "forward")
        m = _state(ws, lambda m: m["motion"] == "stop")  # no renewal -> deadman
        assert any(e["source"] == "deadman" for e in m["commands"])


def test_camera_frames_and_tracking_in_sim():
    with _client() as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        _state(ws, lambda m: m["tracked"] is not None)
        r = c.get("/frame.jpg")
        assert r.status_code == 200 and r.content[:2] == b"\xff\xd8"


def test_bad_message_reports_error_and_disconnect_stops_dog():
    app_client = _client()
    with app_client as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            ws.send_json({"type": "nonsense"})
            while ws.receive_json()["type"] != "error":
                pass
            ws.send_json({"type": "drive", "motion": "turn_left"})
            _state(ws, lambda m: m["motion"] == "turn_left")
        session = c.app.state.session
        end = time.monotonic() + 2
        while session.dog.motion != "stop" and time.monotonic() < end:
            time.sleep(0.05)
        assert session.dog.motion == "stop"


def test_show_button_runs_the_demo_and_stop_cancels_it():
    with _client() as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "show", "walk": True})
        m = _state(ws, lambda m: m["nav"] == "running" and "show: [1/" in m["nav_message"])
        assert any(e["source"] == "show" for e in m["commands"])
        ws.send_json({"type": "stop"})
        m = _state(ws, lambda m: m["nav"] == "idle" and m["motion"] == "stop")
        assert m["nav_message"] == "cancelled"


def test_360_look_around_sliders_change_the_virtual_view():
    """A reframed 360° camera without calibration can be pointed around from the browser."""
    import numpy as np

    from robodog.camera.panorama import ReframedSource, VirtualView
    from robodog.camera.source import Frame
    from robodog.sim.dog_model import DogModel
    from robodog.sim.sim_dog import SimDog
    from robodog.web.session import RobotSession

    pano = np.zeros((512, 1024, 3), np.uint8)

    class Pano:
        name = "x3-fake"

        def read(self):
            time.sleep(0.02)
            return Frame(pano, time.monotonic(), 1, self.name)

        def close(self):
            pass

    def session():
        cam = ReframedSource(Pano(), VirtualView(0, -90, 100, 320, 240))
        return RobotSession(SimDog(model=DogModel()), camera=cam)

    with TestClient(create_app(session)) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        m = _state(ws, lambda m: m["view"] is not None)
        assert m["view"]["adjustable"] and m["view"]["pitch"] == -90
        ws.send_json({"type": "view", "yaw": 400, "pitch": -200, "fov": 70})
        m = _state(ws, lambda m: m["view"]["fov"] == 70)
        assert m["view"]["yaw"] == 40 and m["view"]["pitch"] == -90  # wrapped and clamped


def test_web_session_real_camera_with_sim_dog(tmp_path):
    """`robodog web --camera FILE --reframe equirect` with the sim dog: look, nothing moves."""
    import subprocess

    from robodog.camera.panorama import ReframedSource
    from robodog.cli import _web_session, build_parser
    from robodog.sim.sim_dog import SimDog

    clip = tmp_path / "pano.avi"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1024x512:rate=10",
         "-t", "1", "-c:v", "mjpeg", str(clip)],
        check=True,
    )  # fmt: skip
    args = build_parser().parse_args(
        ["web", "--camera", str(clip), "--reframe", "equirect", "--pitch", "0"]
    )
    s = _web_session(args)
    assert isinstance(s.dog, SimDog) and isinstance(s.camera, ReframedSource)
    assert s.can_look_around
    frame = s.camera.read()
    assert frame.image.shape == (960, 1280, 3)
    s.camera.close()


def test_click_to_go_plans_around_the_box():
    """The sim dog starts at (0.6, 0.6); the straight line to (2.0, 2.0) crosses the demo box."""
    with _client() as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        _state(ws, lambda m: m["tracked"] is not None)
        ws.send_json({"type": "goto", "x": 2.0, "y": 2.0})
        m = _state(ws, lambda m: m["nav_message"].startswith("leg 1/"))
        assert len(m["route"]) >= 2 and m["route"][-1] == [2.0, 2.0]
        ws.send_json({"type": "stop"})
        _state(ws, lambda m: m["nav"] == "idle" and m["route"] == [])


def test_web_session_opens_a_calibrated_webcam_at_its_calibrated_size(tmp_path, monkeypatch):
    import numpy as np

    from robodog.camera import source
    from robodog.camera.model import CameraModel
    from robodog.cli import _web_session, build_parser
    from robodog.vision.calibration import save_model

    opened = {}

    class FakeCV:
        name = "fake"

        def __init__(self, target, size=None, **kw):
            opened["size"] = size

        def close(self):
            pass

    monkeypatch.setattr(source, "OpenCVSource", FakeCV)
    K = np.array([[600.0, 0, 320], [0, 600, 240], [0, 0, 1]])
    save_model(CameraModel(K=K, R=np.eye(3), t=np.zeros(3), size=(640, 480)), tmp_path / "c.json")
    args = build_parser().parse_args(["web", "--camera", "0", "--calib", str(tmp_path / "c.json")])
    _web_session(args)
    assert tuple(opened["size"]) == (640, 480)


def test_draw_furniture_on_the_map_then_save_it(tmp_path):
    import json

    from robodog.sim.world import World

    def make():
        s = sim_session(fps=10, size=(960, 540))
        s.room_file = tmp_path / "furniture.json"
        return s

    with TestClient(create_app(make)) as c, c.websocket_connect("/ws") as ws:
        world = ws.receive_json()
        n = len(world["obstacles"])
        ws.send_json({"type": "add_box", "x0": 0.2, "y0": 2.5, "x1": 0.6, "y1": 2.8})
        m = _state(ws, lambda m: len(m["obstacles"]) == n + 1)
        assert "added" in m["notice"]
        assert c.app.state.session.planner.free(0.4, 2.65) is False  # planner knows it
        ws.send_json({"type": "add_box", "x0": 1, "y0": 1, "x1": 1.01, "y1": 1.01})
        while ws.receive_json()["type"] != "error":  # too small: refused, says why
            pass
        ws.send_json({"type": "save_room"})
        _state(ws, lambda m: m["notice"].startswith("saved"))
        saved = World.from_dict(json.loads((tmp_path / "furniture.json").read_text()))
        assert len(saved.obstacles) == n + 1
        ws.send_json({"type": "clear_obstacles"})
        _state(ws, lambda m: m["obstacles"] == [])


def test_floor_map_from_the_calibrated_camera():
    with _client() as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        m = _state(ws, lambda m: m["has_floor"] and m["tracked"] is not None)
        r = c.get("/floor.jpg")
        assert r.status_code == 200 and r.content[:2] == b"\xff\xd8"
        import cv2
        import numpy as np

        top = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
        assert top.shape[:2] == (300, 300)  # 3 x 3 m at 100 px/m
        assert m["obstacles"]


def test_world_message_shows_where_the_room_camera_is():
    with _client() as c, c.websocket_connect("/ws") as ws:
        cam = ws.receive_json()["camera"]
        assert (cam["x"], cam["y"], cam["z"]) == pytest.approx((1.5, 1.5, 2.4), abs=0.01)


def test_session_recorder_gets_commands_and_poses(tmp_path):
    import json

    from robodog.recorder import SessionRecorder

    path = tmp_path / "s.jsonl"

    def make():
        s = sim_session(fps=10, size=(960, 540))
        s.recorder = SessionRecorder(path, meta={"command": "web"})
        s.dog.add_listener(s.recorder.on_command)
        return s

    with TestClient(create_app(make)) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        _state(ws, lambda m: m["tracked"] is not None)
        ws.send_json({"type": "trick", "name": "dance"})
        _state(ws, lambda m: any(e["source"] == "web" for e in m["commands"]))
        time.sleep(1.2)
    kinds = [json.loads(line)["type"] for line in path.read_text().splitlines()]
    assert "command" in kinds and 2 <= kinds.count("pose") <= 6  # throttled to ~2/s


def test_voice_in_the_dashboard_cancels_navigation():
    """`web --voice`: a spoken 'stop' ends a click-to-go; heard text shows as a notice."""
    import asyncio

    from robodog.voice.listen import Heard

    gate = {}

    async def speech():
        await gate["go"].wait()
        yield Heard("stop", final=True)
        await asyncio.sleep(3600)  # keep "listening"

    def make():
        s = sim_session(fps=10, size=(960, 540))
        gate["go"] = asyncio.Event()
        s.voice = (speech, None)
        return s

    with TestClient(create_app(make)) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        _state(ws, lambda m: m["tracked"] is not None)
        ws.send_json({"type": "goto", "x": 2.0, "y": 2.0})
        _state(ws, lambda m: m["nav"] == "running")
        session = c.app.state.session
        c.portal.call(gate["go"].set)
        m = _state(ws, lambda m: m["notice"].startswith("voice:") and m["nav"] == "idle")
        assert "stop" in m["notice"] and session.dog.motion.value == "stop"


def test_voice_failure_shows_as_a_notice():
    async def broken_mic():
        raise OSError("no microphone")
        yield  # pragma: no cover

    def make():
        s = sim_session(fps=10, size=(960, 540))
        s.voice = (broken_mic, None)
        return s

    with TestClient(create_app(make)) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        m = _state(ws, lambda m: m["notice"].startswith("voice stopped"))
        assert "no microphone" in m["notice"]


def test_learned_obstacles_are_tagged_and_saved_loadable(tmp_path):
    from robodog.sim.world import Box, World

    s = sim_session(fps=10, size=(320, 180))
    bump = Box(1.0, 1.0, 1.16, 1.16)
    s.world.obstacles.append(bump)
    s.learned.append(bump)
    obs = s.world_json()["obstacles"]
    assert [o.get("learned", False) for o in obs][-1] is True
    assert sum(o.get("learned", False) for o in obs) == 1
    s.room_file = tmp_path / "room.json"
    s.save_room()
    again = World.from_dict(json.loads((tmp_path / "room.json").read_text()))
    assert len(again.obstacles) == len(obs)  # the extra tag doesn't break loading
    s.clear_obstacles()
    assert s.learned == [] and s.world_json()["obstacles"] == []
