"""RobotSession: everything the dashboard controls, in one place, with one owner per device.

- The **dog driver** sends Stop on connect and on close (driver rules). Browser driving uses a
  short hold (`DRIVE_HOLD`) that the browser keeps renewing while a key is held. If the browser,
  network or tab dies, the deadman stops the dog within that hold.
- The **camera** is read only by `_capture_loop`. It keeps the latest JPEG for the video
  stream and the latest tracked pose. Navigation asks for a pose *newer than* the moment the dog
  stopped (`fresh_pose`), so it never acts on a stale frame.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.camera.source import CameraSource, SimCameraSource
from robodog.dog.commands import Command, Motion, Trick
from robodog.dog.driver import DogDriver
from robodog.dog.motion import MotionController
from robodog.nav.navigator import NavigationError, Navigator
from robodog.nav.planner import NoPath, Planner, follow_route
from robodog.nav.pose_source import TrackingLost
from robodog.sim.dog_model import DogModel, DogParams
from robodog.sim.world import Box, Disc, World
from robodog.vision.aruco_tracker import MarkerTracker, Pose

log = logging.getLogger(__name__)

DRIVE_HOLD = 0.4  # s; the browser renews every 0.15 s while a key is held
# Phones on Wi-Fi often pause 200-400 ms (power saving), which with 0.4 s made the dog stop
# and start: the "pulsing" the owner disliked in teleop. Letting go still sends an explicit
# Stop at once; this only decides how soon a *lost* connection stops the dog.
DRIVE_HOLD_PHONE = 0.7
# 0.4 s of 16 kHz 16-bit silence, around each phone push-to-talk utterance (hear_audio).
PAD_SILENCE = bytes(2 * 16000 * 4 // 10)


@dataclass
class SessionStatus:
    nav: str = "idle"  # idle | running | done | error
    nav_message: str = ""
    goal: tuple[float, float] | None = None
    last_commands: list[dict] = field(default_factory=list)


class _FreshPoses:
    """PoseSource for the navigator, backed by the capture loop's tracker results."""

    def __init__(self, session: RobotSession, timeout: float = 2.0) -> None:
        self.session = session
        self.timeout = timeout

    async def get(self) -> Pose:
        return await self.session.fresh_pose(time.monotonic(), self.timeout)


class RobotSession:
    def __init__(
        self,
        dog: DogDriver,
        camera: CameraSource | None = None,
        camera_model: CameraModel | None = None,
        tracker: MarkerTracker | None = None,
        world: World | None = None,
        sim_model: DogModel | None = None,
        fps: float = 10.0,
    ) -> None:
        self.dog = dog
        self.camera = camera
        self.camera_model = camera_model
        self.tracker = tracker
        self.world = world or World()
        self.sim_model = sim_model
        self.fps = fps
        self.status = SessionStatus()
        self.jpeg: bytes | None = None
        self.frame_seq = 0
        self.tracked: Pose | None = None
        self.tracked_at = 0.0  # monotonic time of the frame that produced `tracked`
        self._new_frame = asyncio.Event()
        self._tasks: list[asyncio.Task] = []
        self._nav_task: asyncio.Task | None = None
        self.motion = MotionController(dog)
        self.planner = Planner(self.world)  # routes around the room's known obstacles
        self.route: list[tuple[float, float]] = []
        self.raw: np.ndarray | None = None  # latest camera frame, before annotation
        self.room_file: Path | None = None  # where "save furniture" writes
        self.notice = ""  # one-line message for the UI (e.g. "saved ...")
        self.recorder = None  # SessionRecorder: commands + tracked poses, for later analysis
        self._rec_at = -1e9
        self.voice = None  # (callable -> AsyncIterator[Heard], wake word or None)
        self._voice_tasks: set[asyncio.Task] = set()  # voice shows/routines (cancel_nav ends them)
        self._phone_heard: asyncio.Queue | None = None  # phone push-to-talk -> one voice runner
        self._phone_rec = None  # the recogniser for phone audio, loaded on first use
        self._phone_lock = asyncio.Lock()
        self.learned: list[Box] = []  # obstacles found by bumping into them
        self.dog.add_listener(self._on_command)

    # ---------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        await self.dog.connect()  # sends Stop first
        if self.voice is not None:  # (make the heard-stream, wake word), set by `web --voice`
            make_heard, wake = self.voice
            from robodog.voice.run import ECHO_GUARD_SECONDS

            self.start_voice(make_heard(), wake, echo_guard=ECHO_GUARD_SECONDS)
        if self.camera is not None:
            self._tasks.append(asyncio.create_task(self._capture_loop()))

    async def close(self) -> None:
        await self.cancel_nav()
        for t in self._tasks:
            t.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await t
        await self.dog.close()  # sends Stop
        if self.camera is not None:
            self.camera.close()
        if self.recorder is not None:
            self.recorder.close()
            log.info("session recorded to %s", self.recorder.path)

    # ---------------------------------------------------------------- controls
    def _on_command(self, cmd: Command) -> None:
        entry = {"t": round(time.monotonic(), 2), "cmd": str(cmd.kind), "source": cmd.source}
        self.status.last_commands = [entry, *self.status.last_commands[:9]]

    # `source` ("web" = the laptop dashboard, "phone" = the phone page) goes into the session
    # recording, so a report can tell who drove.
    async def drive(self, motion: Motion, source: str = "web") -> None:
        if motion is Motion.STOP:
            await self.stop(source)
            return
        await self.cancel_nav()  # manual driving overrides navigation
        hold = DRIVE_HOLD_PHONE if source == "phone" else DRIVE_HOLD
        self.dog.move(motion, hold=hold, source=source)

    async def trick(self, trick: Trick, source: str = "web") -> None:
        await self.cancel_nav()
        self.dog.trick(trick, source=source)

    async def stop(self, source: str = "web") -> None:
        await self.cancel_nav()
        self.dog.stop(source=source)

    async def cancel_nav(self) -> None:
        """End navigation, the show, and any voice routine: before every new command."""
        voice_tasks = list(self._voice_tasks)  # the same set stays: runners hold its .add
        self._voice_tasks.clear()
        for t in voice_tasks:
            if not t.done():
                t.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await t
        task, self._nav_task = self._nav_task, None
        if task and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            self.status.nav, self.status.nav_message = "idle", "cancelled"

    async def go_to(self, x: float, y: float) -> None:
        await self.cancel_nav()
        if self.tracker is None:
            self.status.nav, self.status.nav_message = "error", "no calibrated camera"
            return
        self.status.goal = (x, y)
        self.status.nav, self.status.nav_message = "running", f"going to ({x:.2f}, {y:.2f})"
        self._nav_task = asyncio.create_task(self._run_nav(x, y))

    # ---------------------------------------------------------------- 360° look-around
    @property
    def view(self):
        """The virtual view of a reframed 360° camera, or None for an ordinary camera."""
        return getattr(self.camera, "view", None)

    @property
    def can_look_around(self) -> bool:
        # Once calibrated, the view must stay exactly as it was when the room was measured.
        return self.view is not None and self.tracker is None

    def set_view(self, yaw: float, pitch: float, fov: float) -> None:
        """Point the 360° camera's virtual view somewhere else (only while uncalibrated)."""
        from dataclasses import replace

        from robodog.camera.panorama import Reframer

        if not self.can_look_around:
            raise ValueError("no uncalibrated 360° camera to look around with")
        view = replace(
            self.view,
            yaw_deg=float(yaw) % 360,
            pitch_deg=max(-90.0, min(90.0, float(pitch))),
            hfov_deg=max(20.0, min(150.0, float(fov))),
        )
        self.camera.view = view
        self.camera.reframer = Reframer(view, self.camera.reframer.layout)

    async def hear_audio(self, websocket) -> None:
        """One push-to-talk from the phone: 16 kHz mono PCM frames, then the text "end".

        Results go to a single long-lived voice runner, so a routine started by one press
        ("shake buttocks") keeps going after the button is released, and the next command
        (above all "stop") cancels it, exactly as with the laptop microphone.
        """
        from robodog.voice.commands import grammar
        from robodog.voice.listen import Recognizer

        # Holding the talk button already says "I'm talking to the dog": no wake word here, even
        # when the laptop microphone uses one (`web --voice --wake atlas`).
        wake = None
        if self._phone_rec is None:
            self._phone_rec = await asyncio.to_thread(Recognizer, phrases=grammar(wake))
        if self._phone_heard is None:
            self._phone_heard = asyncio.Queue()
            queue = self._phone_heard

            async def heard():
                while True:
                    yield await queue.get()

            self.start_voice(heard(), wake)
        rec, queue = self._phone_rec, self._phone_heard
        async with self._phone_lock:  # one speaker at a time
            # Push-to-talk starts recording when the button goes down, and people often speak
            # at once: without some silence first the recogniser misses a short first word
            # ("come", "back"). Found with `robodog voice-check`; padding fixes it there.
            await asyncio.to_thread(rec.feed, PAD_SILENCE)

            async def finish():
                """Silence after the speech, then the end: the final result comes from either."""
                h = await asyncio.to_thread(rec.feed, PAD_SILENCE)
                if h is None or not h.final:
                    h = rec.flush()
                if h is not None:
                    await queue.put(h)
                return h

            while True:
                msg = await websocket.receive()
                if msg["type"] == "websocket.disconnect":
                    await finish()
                    return
                if msg.get("bytes"):
                    h = await asyncio.to_thread(rec.feed, msg["bytes"])
                elif msg.get("text") == "end":
                    h = await finish()
                    await websocket.send_json(
                        {"type": "heard", "text": h.text if h else "", "final": True}
                    )
                    return
                else:
                    continue
                if h is not None:
                    await queue.put(h)
                    await websocket.send_json({"type": "heard", "text": h.text, "final": h.final})

    def start_voice(self, heard, wake: str | None = None, echo_guard: float = 0.0) -> None:
        """Voice commands while the dashboard runs (robodog.voice). Heard text shows as a notice.

        Each voice command first cancels the dashboard's own navigation or show."""
        from robodog.voice.run import run_voice

        def say(text: str) -> None:
            self.notice = f"voice: {text.strip()}"

        async def guarded() -> None:
            try:
                await run_voice(
                    self.dog,
                    heard,
                    say=say,
                    wake=wake,
                    before_action=self.cancel_nav,
                    on_task=self._voice_tasks.add,
                    echo_guard=echo_guard,
                )
            except asyncio.CancelledError:
                raise
            except Exception as e:  # e.g. the microphone went away: say so, don't die silently
                self.notice = f"voice stopped: {e}"

        self._tasks.append(asyncio.create_task(guarded()))

    async def start_show(self, walk: bool = True) -> None:
        """Run the demo show (robodog.demo.show). Stop, driving or a trick cancel it."""
        from robodog.demo import show

        await self.cancel_nav()
        self.status.nav, self.status.nav_message = "running", "show starting"

        def say(text: str) -> None:
            self.status.nav_message = f"show: {text}"

        async def run() -> None:
            try:
                await show.perform(self.dog, self.dog.clock, walk=walk, say=say)
                self.status.nav = "done"
            finally:
                self.dog.stop(source="show")

        self._nav_task = asyncio.create_task(run())

    async def _run_nav(self, x: float, y: float) -> None:
        poses = _FreshPoses(self)
        nav = Navigator(self.motion, poses)

        def on_route(route: list[tuple[float, float]]) -> None:
            self.route = list(route)

        def on_leg(i: int, n: int, wx: float, wy: float) -> None:
            if n > 1:
                self.status.nav_message = f"leg {i}/{n} to ({wx:.2f}, {wy:.2f})"

        try:
            learned = await follow_route(
                nav, Planner, self.world, (x, y), on_route=on_route, on_leg=on_leg
            )
            if learned:  # bumped into furniture nobody drew: it's on the map now
                self.learned.extend(learned)
                self.planner = Planner(self.world)
                self.notice = f"learned {len(learned)} obstacle(s) by bumping (not saved yet)"
            pose = await poses.get()
            self.status.nav = "done"
            self.status.nav_message = f"arrived at ({pose.x:.2f}, {pose.y:.2f})"
        except (NavigationError, TrackingLost, NoPath) as e:
            self.status.nav, self.status.nav_message = "error", str(e)
        finally:
            self.route = []
            self.dog.stop(source="nav")

    # ---------------------------------------------------------------- camera
    async def fresh_pose(self, after: float, timeout: float = 2.0) -> Pose:
        """Wait for a tracked pose from a frame captured after `after` (monotonic seconds)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.tracked is not None and self.tracked_at > after:
                return self.tracked
            self._new_frame.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._new_frame.wait(), deadline - time.monotonic())
        raise TrackingLost("no fresh marker sighting from the camera")

    def _process(self, img: np.ndarray) -> tuple[bytes, Pose | None]:
        """Runs in a worker thread: track, annotate, encode."""
        pose = self.tracker.track(img) if self.tracker else None
        if pose is not None and self.camera_model is not None:
            h = self.tracker.marker_height
            pts = np.array(
                [
                    [pose.x, pose.y, h],
                    [
                        pose.x + 0.25 * math.cos(pose.heading),
                        pose.y + 0.25 * math.sin(pose.heading),
                        h,
                    ],
                ]
            )
            a, b = (tuple(int(v) for v in p) for p in self.camera_model.project(pts))
            cv2.arrowedLine(img, a, b, (255, 0, 255), 3, cv2.LINE_AA, tipLength=0.3)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])
        return (buf.tobytes() if ok else b""), pose

    async def _capture_loop(self) -> None:
        period = 1.0 / self.fps
        while True:
            t0 = time.monotonic()
            try:
                frame = await asyncio.to_thread(self.camera.read)
                if frame is not None:
                    captured = time.monotonic()
                    if self.camera_model is not None:
                        self.raw = frame.image.copy()  # for the bird's-eye floor map
                    jpeg, pose = await asyncio.to_thread(self._process, frame.image)
                    self.jpeg, self.frame_seq = jpeg, self.frame_seq + 1
                    if pose is not None:
                        self.tracked, self.tracked_at = pose, captured
                        if self.recorder is not None and captured - self._rec_at >= 0.5:
                            self._rec_at = captured  # 2 poses/s keeps the file small
                            self.recorder.pose(captured, pose.x, pose.y, pose.heading, "camera")
                    self._new_frame.set()
            except Exception:
                log.exception("camera capture failed")
            await asyncio.sleep(max(0.0, period - (time.monotonic() - t0)))

    # ---------------------------------------------------------------- floor map + furniture
    def floor_jpeg(self) -> bytes | None:
        """The camera frame redrawn from above (vision/birdseye.py), 100 px per metre."""
        from robodog.vision.birdseye import birdseye

        if self.raw is None or self.camera_model is None:
            return None
        top = birdseye(self.raw, self.camera_model, (self.world.width, self.world.height))
        ok, buf = cv2.imencode(".jpg", top, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buf.tobytes() if ok else None

    def add_box(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """Furniture drawn on the map: the planner routes around it from now on."""
        x0, x1 = sorted((max(0.0, x0), min(self.world.width, x1)))
        y0, y1 = sorted((max(0.0, y0), min(self.world.height, y1)))
        if x1 - x0 < 0.03 or y1 - y0 < 0.03:
            raise ValueError("box too small (drag a bigger rectangle)")
        self.world.obstacles.append(Box(x0, y0, x1, y1))
        self.planner = Planner(self.world)
        self.notice = f"added a {x1 - x0:.2f} x {y1 - y0:.2f} m box (not saved yet)"

    def clear_obstacles(self) -> None:
        self.world.obstacles.clear()
        self.learned.clear()
        self.planner = Planner(self.world)
        self.notice = "furniture cleared (not saved yet)"

    def save_room(self) -> Path:
        import json

        path = self.room_file or Path("data/calib/furniture.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.world_json(), indent=2) + "\n")
        self.notice = f"saved {path}; next time: --room-file {path}"
        return path

    # ---------------------------------------------------------------- state for the UI
    def world_json(self) -> dict:
        obs = []
        for o in self.world.obstacles:
            if isinstance(o, Box):
                box = {"type": "box", "x0": o.x0, "y0": o.y0, "x1": o.x1, "y1": o.y1}
                if any(o is b for b in self.learned):
                    box["learned"] = True  # found by bumping, not drawn
                obs.append(box)
            elif isinstance(o, Disc):
                obs.append({"type": "disc", "x": o.x, "y": o.y, "r": o.r})
        out = {"width": self.world.width, "height": self.world.height, "obstacles": obs}
        if self.camera_model is not None:  # where the calibration put the room camera
            x, y, z = (round(float(v), 3) for v in self.camera_model.position)
            out["camera"] = {"x": x, "y": y, "z": z}
        return out

    def state_json(self) -> dict:
        def pose(p) -> dict | None:
            return None if p is None else {"x": p.x, "y": p.y, "heading": p.heading}

        truth = self.sim_model.state if self.sim_model else None
        return {
            "type": "state",
            "driver": self.dog.name,
            "motion": str(self.dog.motion),
            "truth": pose(truth),
            "tracked": pose(self.tracked),
            "tracked_age": round(time.monotonic() - self.tracked_at, 2) if self.tracked else None,
            "has_camera": self.camera is not None,
            "has_floor": self.camera_model is not None,
            "obstacles": self.world_json()["obstacles"],
            "notice": self.notice,
            "view": None
            if self.view is None
            else {
                "yaw": self.view.yaw_deg,
                "pitch": self.view.pitch_deg,
                "fov": self.view.hfov_deg,
                "adjustable": self.can_look_around,
            },
            "can_navigate": self.tracker is not None,
            "nav": self.status.nav,
            "nav_message": self.status.nav_message,
            "goal": self.status.goal,
            "route": self.route,
            "calibration": {
                "forward_cm_s": round(self.motion.cal.forward_speed * 100, 1),
                "turn_deg_s": round(self.motion.cal.turn_rate_deg, 1),
            },
            "commands": self.status.last_commands,
        }


def sim_session(
    fps: float = 10.0, size: tuple[int, int] = (960, 540), params: DogParams | None = None
) -> RobotSession:
    """A complete simulated setup: sim dog in real time + simulated overhead camera."""
    from robodog.clock import RealClock
    from robodog.sim.dog_model import DogState
    from robodog.sim.render import DogAppearance, OverheadRenderer
    from robodog.sim.sim_dog import SimDog

    world = World.demo()
    model = DogModel(
        world=world,
        params=params or DogParams(forward_speed=0.12, turn_rate=math.radians(55)),
        state=DogState(x=0.6, y=0.6, heading=math.radians(45)),
    )
    dog = SimDog(model=model, clock=RealClock())
    # Straight down from above the room centre, like sim-demo: furniture can't hide the dog.
    cam_model = CameraModel.look_at((1.5, 1.5, 2.4), (1.5, 1.45, 0), size=size, hfov_deg=95)
    look = DogAppearance()
    renderer = OverheadRenderer(world, cam_model, look=look, noise=2, blur=3)
    camera = SimCameraSource(lambda: renderer.render(model.state), time.monotonic)
    tracker = MarkerTracker(cam_model, marker_height=look.height, marker_size=look.marker_size)
    return RobotSession(dog, camera, cam_model, tracker, world, sim_model=model, fps=fps)
