"""Where am I? With the X3 on its back, the dog finds itself from markers on the walls.

Why: a room camera (the X3 on a tripod) sees the dog from outside. The other way round, with
the X3 **on the dog**, the dog sees the room. Tape a few printed ArUco markers to the walls at
known spots, roughly at the camera's height. The 360° camera sees several of them at once,
in every direction, so the dog can find its own (x, y, heading) with no camera in the room.
This is how many real robots localize, using "fiducials" or "landmarks".

Steps:
1. `detect_rays`: cut the 360° image into a ring of ordinary views (`panorama.Reframer`) and
   find markers in each. Turn each marker corner into a *direction* (unit ray) in the 360°
   camera's frame. Directions are all we need: no lens calibration, since reframed views are
   exact.
2. `localize`: find the (x, y, heading) whose predicted directions to the known marker corners
   best match the measured ones. The camera is assumed upright at a known height, which holds
   on a flat floor (the dog's back stays roughly level; walking bobs add a little noise).
   A coarse grid search finds the right neighbourhood, then Gauss-Newton polishes it.

Knowledge level: geometry and code are [Confirmed] in simulation (`sim/render360.py`). Real
performance depends on the X3's webcam resolution and the dog's wobble: [Unknown until the X3
is on the dog, H29 then a follow-up].
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from robodog.camera.panorama import Reframer, VirtualView, rotation
from robodog.sim.render import ARUCO_DICT


@dataclass(frozen=True)
class WallMarker:
    """A printed marker on a wall. (x, y, z) = centre; it faces direction `facing_deg`."""

    id: int
    x: float
    y: float
    z: float
    facing_deg: float  # direction the printed side looks towards (into the room)
    size: float = 0.15  # m, black square edge

    def axes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(normal, right, up) unit vectors in world coordinates, as seen by a viewer in front."""
        a = math.radians(self.facing_deg)
        n = np.array([math.cos(a), math.sin(a), 0.0])
        up = np.array([0.0, 0.0, 1.0])
        right = np.cross(-n, up)
        return n, right, up

    def corners(self) -> np.ndarray:
        """4x3 world corners in ArUco order: top-left, top-right, bottom-right, bottom-left."""
        _, r, u = self.axes()
        c, h = np.array([self.x, self.y, self.z]), self.size / 2
        return np.array(
            [c - h * r + h * u, c + h * r + h * u, c + h * r - h * u, c - h * r - h * u]
        )


def ring_views(n: int = 6, hfov: float = 90.0, size: int = 720) -> list[VirtualView]:
    """Overlapping horizontal views all the way round, so every wall marker is seen whole."""
    return [VirtualView(i * 360 / n, 0.0, hfov, size, size) for i in range(n)]


def detect_rays(
    equirect: np.ndarray, views: list[VirtualView] | None = None
) -> dict[int, np.ndarray]:
    """Marker id -> 4x3 unit rays (360° camera frame) to its corners, TL, TR, BR, BL."""
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(ARUCO_DICT))
    found: dict[int, tuple[float, np.ndarray]] = {}
    for view in views or ring_views():
        img = cv2.cvtColor(Reframer(view)(equirect), cv2.COLOR_BGR2GRAY)
        corners, ids, _ = detector.detectMarkers(img)
        if ids is None:
            continue
        f, cx, cy = view.focal, view.width / 2, view.height / 2
        for mid, c in zip(ids.ravel(), corners, strict=True):
            px = c.reshape(4, 2)
            # Prefer the view where the marker sits nearest the centre (least stretched).
            off = float(np.linalg.norm(px.mean(0) - [cx, cy]))
            if int(mid) in found and found[int(mid)][0] <= off:
                continue
            d = np.column_stack([(px[:, 0] - cx) / f, (px[:, 1] - cy) / f, np.ones(4)])
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            found[int(mid)] = (off, d @ rotation(view.yaw_deg, view.pitch_deg).T)
    return {k: v[1] for k, v in found.items()}


def _cam_axes(yaw: float) -> np.ndarray:
    """Columns = 360° camera x, y, z in world coordinates (upright, facing `yaw` radians)."""
    z = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    y = np.array([0.0, 0.0, -1.0])
    return np.column_stack([np.cross(y, z), y, z])


def _residuals(pose: np.ndarray, pts: np.ndarray, rays: np.ndarray, height: float) -> np.ndarray:
    x, y, yaw = pose
    d = (pts - [x, y, height]) @ _cam_axes(yaw)  # world -> camera frame
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return (d - rays).ravel()


@dataclass(frozen=True)
class SelfPose:
    x: float
    y: float
    heading: float  # radians, world frame
    error_deg: float  # RMS angle between predicted and measured corner directions
    markers: int


def localize(
    rays: dict[int, np.ndarray],
    markers: list[WallMarker],
    height: float,
    room: tuple[float, float],
) -> SelfPose:
    """Camera (x, y, heading) from ≥2 known markers' corner directions."""
    known = {m.id: m for m in markers}
    ids = [i for i in rays if i in known]
    if len(ids) < 2:
        raise ValueError(f"need at least 2 known wall markers in view, saw {sorted(rays)}")
    pts = np.concatenate([known[i].corners() for i in ids])
    meas = np.concatenate([rays[i] for i in ids])

    # 1. coarse grid: 20 cm steps, 15° headings (Gauss-Newton does the fine work)
    best, best_cost = None, math.inf
    for x in np.arange(0.1, room[0], 0.2):
        for y in np.arange(0.1, room[1], 0.2):
            for yaw in np.radians(np.arange(0, 360, 15)):
                cost = float(np.sum(_residuals(np.array([x, y, yaw]), pts, meas, height) ** 2))
                if cost < best_cost:
                    best, best_cost = np.array([x, y, yaw]), cost
    assert best is not None
    # 2. Gauss-Newton with a numerical Jacobian
    p = best
    for _ in range(20):
        r = _residuals(p, pts, meas, height)
        J = np.empty((r.size, 3))
        for k, eps in enumerate((1e-4, 1e-4, 1e-4)):
            dp = np.zeros(3)
            dp[k] = eps
            J[:, k] = (_residuals(p + dp, pts, meas, height) - r) / eps
        step, *_ = np.linalg.lstsq(J, -r, rcond=None)
        p = p + step
        if np.linalg.norm(step) < 1e-7:
            break
    r = _residuals(p, pts, meas, height).reshape(-1, 3)
    err = math.degrees(float(np.sqrt(np.mean(np.sum(r**2, axis=1)))))  # chord ≈ angle
    heading = math.atan2(math.sin(p[2]), math.cos(p[2]))
    return SelfPose(float(p[0]), float(p[1]), heading, err, len(ids))


def load_walls(path) -> list[WallMarker]:
    """Wall marker file: [{"id", "x", "y", "z", "facing_deg", "size"?}, ...] in metres."""
    import json
    from pathlib import Path

    return [
        WallMarker(
            int(m["id"]),
            float(m["x"]),
            float(m["y"]),
            float(m["z"]),
            float(m["facing_deg"]),
            float(m.get("size", 0.15)),
        )
        for m in json.loads(Path(path).read_text())
    ]


def run(
    image_path, walls_path, height: float, room: tuple[float, float], camera: str | None = None
) -> int:
    """`robodog self-locate`: one 360° frame (file or live camera) -> the dog's pose."""
    from robodog.camera.panorama import guess_layout, unstack

    if camera is not None:
        from robodog.camera.source import OpenCVSource

        # Webcams often deliver a few dark frames while starting up: keep the frame that shows
        # the most markers (at most 15 frames, about half a second).
        src = OpenCVSource(int(camera) if camera.isdigit() else camera, size=None)
        best: tuple[int, np.ndarray] | None = None
        try:
            for _ in range(15):
                frame = src.read()
                if frame is None:
                    break
                if guess_layout(frame.image) not in ("equirect", "stacked_equirect"):
                    best = best or (-1, frame.image)
                    continue
                pano = frame.image
                if guess_layout(pano) == "stacked_equirect":
                    pano = unstack(pano)
                n = len(detect_rays(pano))
                if best is None or n > best[0]:
                    best = (n, frame.image)
                if n >= 3:
                    break
        finally:
            src.close()
        if best is None:
            print(f"no frame from camera {camera}")
            return 1
        img = best[1]
    else:
        img = cv2.imread(str(image_path))
        if img is None:
            print(f"can't read {image_path}")
            return 1
    layout = guess_layout(img)
    if layout == "stacked_equirect":
        img = unstack(img)
    elif layout != "equirect":
        print(f"this looks like a {layout} picture; self-locate needs a 360° (equirect) frame")
        return 1
    rays = detect_rays(img)
    print(f"markers seen: {sorted(rays)}")
    try:
        pose = localize(rays, load_walls(walls_path), height, room)
    except ValueError as e:
        print(e)
        return 1
    print(
        f"dog at x={pose.x:.2f} m, y={pose.y:.2f} m, heading {math.degrees(pose.heading):.0f}° "
        f"(from {pose.markers} markers, fit error {pose.error_deg:.2f}°)"
    )
    return 0


class SelfLocator:
    """Pose source for the dashboard when the X3 rides on the dog: `track(frame) -> Pose`.

    Same interface as `MarkerTracker.track`, so `RobotSession` can navigate with it unchanged.
    Frames are full 360° images (equirect or stacked). Fits worse than `max_error_deg` (a
    marker misread, the dog mid-wobble) are rejected rather than trusted.
    """

    marker_height = 0.0

    def __init__(
        self,
        walls: list[WallMarker],
        height: float,
        room: tuple[float, float],
        max_error_deg: float = 2.0,
    ) -> None:
        self.walls, self.height, self.room = walls, height, room
        self.max_error_deg = max_error_deg

    def track(self, img: np.ndarray, t: float = 0.0):
        from robodog.camera.panorama import guess_layout, unstack
        from robodog.vision.aruco_tracker import Pose

        layout = guess_layout(img)
        if layout == "stacked_equirect":
            img = unstack(img)
        elif layout != "equirect":
            return None
        try:
            p = localize(detect_rays(img), self.walls, self.height, self.room)
        except ValueError:
            return None
        if p.error_deg > self.max_error_deg:
            return None
        return Pose(p.x, p.y, p.heading, t)
