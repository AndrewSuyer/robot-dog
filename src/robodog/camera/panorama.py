"""Turn 360° camera images into ordinary ("pinhole") views that the rest of the code understands.

Why: the Insta360 X3 (docs/hardware/insta360-x3.md) sees in every direction at once. Its
images come in one of two layouts:

* **equirectangular** ("equirect"): the whole sphere unrolled like a world map. Image x is
  longitude (-180°..180°, centre = straight ahead), image y is latitude (+90° at the top).
  The X3's stitched exports look like this.
* **stacked equirect**: the same world map cut into a left and a right half, with the halves
  stacked (left on top). Reviews describe the X3 webcam's 360° view this way
  **[Sibling, unverified]**. We just put the halves back side by side.
* **dual fisheye**: two round images side by side, one per lens, each seeing a bit more than
  a half-sphere (about 200°). The raw Wi-Fi preview (1440x720) is probably this layout
  **[Unknown until H27]**.

`guess_layout` tells them apart from one frame, so `--reframe auto` works on the first try.

Every tracker, detector and calibration routine in this project expects a normal camera:
straight lines stay straight and a pixel corresponds to one ray through a pinhole. So we make
*virtual cameras*: pick a direction (yaw, pitch) and a field of view, compute for every output
pixel which ray it sees, and look that ray up in the 360° image (`cv2.remap`). This is the same
maths a "reframe" feature in the Insta360 app does.

Conventions (camera frame, like OpenCV): x right, y down, z forward. Yaw turns left/right
(positive = right), pitch looks up/down (positive = up).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class VirtualView:
    """A pinhole camera pointing somewhere on the sphere."""

    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    hfov_deg: float = 90.0
    width: int = 640
    height: int = 480

    @property
    def focal(self) -> float:
        return (self.width / 2) / math.tan(math.radians(self.hfov_deg) / 2)

    def intrinsics(self) -> np.ndarray:
        """3x3 camera matrix K, so the view plugs into CameraModel / solvePnP directly."""
        f = self.focal
        return np.array([[f, 0, self.width / 2], [0, f, self.height / 2], [0, 0, 1.0]])

    def rays(self) -> np.ndarray:
        """Unit ray (x, y, z) in the 360° camera's frame for every output pixel: (H, W, 3)."""
        u, v = np.meshgrid(np.arange(self.width) + 0.5, np.arange(self.height) + 0.5)
        d = np.stack(
            [
                (u - self.width / 2) / self.focal,
                (v - self.height / 2) / self.focal,
                np.ones_like(u),
            ],
            axis=-1,
        )
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        return d @ rotation(self.yaw_deg, self.pitch_deg).T


def rotation(yaw_deg: float, pitch_deg: float) -> np.ndarray:
    """Rotation taking view-frame rays to 360°-camera-frame rays (pitch first, then yaw)."""
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    r_yaw = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    # y points down, so looking up means the forward ray gets a negative y component.
    r_pitch = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    return r_yaw @ r_pitch


def equirect_maps(view: VirtualView, src_w: int, src_h: int) -> tuple[np.ndarray, np.ndarray]:
    """cv2.remap lookup tables from an equirect image of size (src_w, src_h) to `view`."""
    d = view.rays()
    lon = np.arctan2(d[..., 0], d[..., 2])  # 0 = straight ahead, + = right
    lat = np.arcsin(np.clip(-d[..., 1], -1, 1))  # + = up
    map_x = (lon / (2 * math.pi) + 0.5) * src_w - 0.5
    map_y = (0.5 - lat / math.pi) * src_h - 0.5
    return map_x.astype(np.float32), map_y.astype(np.float32)


@dataclass(frozen=True)
class DualFisheye:
    """Layout of a side-by-side dual-fisheye frame. Defaults are guesses for the X3 preview.

    Each lens is modelled as *equidistant* (distance from the circle centre is proportional to
    the angle from the lens axis), the usual first approximation for 360° cameras. The real
    centre, radius and field of view come from calibration once we have frames. **[Unknown]**
    """

    fov_deg: float = 200.0
    radius_frac: float = 0.5  # circle radius / half of one lens' image width
    back_flipped: bool = True  # back lens looks along -z; its image is mirrored left-right

    def maps(self, view: VirtualView, src_w: int, src_h: int) -> tuple[np.ndarray, np.ndarray]:
        d = view.rays()
        half_w = src_w / 2
        radius = self.radius_frac * min(half_w, src_h)
        front = d[..., 2] >= 0
        # In each lens' own frame, z points out of the lens.
        x = np.where(front, d[..., 0], -d[..., 0] if self.back_flipped else d[..., 0])
        y = d[..., 1]
        z = np.abs(d[..., 2])
        theta = np.arctan2(np.hypot(x, y), z)  # angle from the lens axis
        r = theta / math.radians(self.fov_deg / 2) * radius
        phi = np.arctan2(y, x)
        cx = np.where(front, half_w / 2, half_w * 1.5)
        map_x = cx + r * np.cos(phi) - 0.5
        map_y = src_h / 2 + r * np.sin(phi) - 0.5
        return map_x.astype(np.float32), map_y.astype(np.float32)


LAYOUTS = ("equirect", "stacked_equirect", "dual_fisheye")


def unstack(frame: np.ndarray) -> np.ndarray:
    """Stacked equirect (left half on top, right half below) -> ordinary equirect."""
    h = frame.shape[0] // 2
    return np.hstack([frame[:h], frame[h : 2 * h]])


def _dark_corners(img: np.ndarray) -> bool:
    """Fisheye circles leave the corners of their square black."""
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    c = max(2, min(h, w) // 20)
    corners = [g[:c, :c], g[:c, -c:], g[-c:, :c], g[-c:, -c:]]
    return all(float(x.mean()) < 25 for x in corners) and float(g.mean()) > 40


def guess_layout(img: np.ndarray) -> str:
    """'equirect', 'stacked_equirect', 'dual_fisheye', or 'pinhole' (an ordinary picture)."""
    h, w = img.shape[:2]
    aspect = w / h
    if abs(aspect - 2.0) < 0.1:
        halves = (img[:, : w // 2], img[:, w // 2 :])
        return "dual_fisheye" if all(_dark_corners(x) for x in halves) else "equirect"
    if abs(aspect - 0.5) < 0.05 and not _dark_corners(img):  # two 1:1 halves, one on top
        return "stacked_equirect"
    return "pinhole"


class Reframer:
    """Caches the lookup tables: building them is slow, applying them is fast (~1 ms).

    `layout="auto"` decides from the first frame (`guess_layout`).
    """

    def __init__(
        self, view: VirtualView, layout: str = "equirect", fisheye: DualFisheye | None = None
    ):
        if layout not in (*LAYOUTS, "auto"):
            raise ValueError(f"unknown layout {layout!r}")
        self.view, self.layout, self.fisheye = view, layout, fisheye or DualFisheye()
        self._maps: tuple[np.ndarray, np.ndarray] | None = None
        self._src_size: tuple[int, int] | None = None

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        if self.layout == "auto":
            guess = guess_layout(frame)
            if guess == "pinhole":
                raise ValueError(
                    "this doesn't look like a 360° picture (pick the 360 view on the camera, "
                    "or drop --reframe)"
                )
            self.layout = guess
        if self.layout == "stacked_equirect":
            frame = unstack(frame)
        h, w = frame.shape[:2]
        if self._src_size != (w, h):
            if self.layout in ("equirect", "stacked_equirect"):
                self._maps = equirect_maps(self.view, w, h)
            else:
                self._maps = self.fisheye.maps(self.view, w, h)
            self._src_size = (w, h)
        assert self._maps is not None
        wrap = self.layout in ("equirect", "stacked_equirect")
        border = cv2.BORDER_WRAP if wrap else cv2.BORDER_CONSTANT
        return cv2.remap(frame, *self._maps, cv2.INTER_LINEAR, borderMode=border)


class ReframedSource:
    """Wrap any `CameraSource` delivering 360° frames; read() returns the virtual pinhole view.

    The view's intrinsics are exact for equirect input (`view.intrinsics()`, no distortion),
    so a reframed X3 plugs straight into `estimate_extrinsics` and `MarkerTracker` without a
    checkerboard calibration. For dual-fisheye input they're only as good as `DualFisheye`'s
    lens parameters. **[Unknown until calibrated]**
    """

    def __init__(self, inner, view: VirtualView, layout: str = "equirect") -> None:
        self.inner = inner
        self.view = view
        self.reframer = Reframer(view, layout)
        self.name = f"{inner.name}:{layout}@yaw{view.yaw_deg:g},pitch{view.pitch_deg:g}"

    def read(self):
        from robodog.camera.source import Frame

        f = self.inner.read()
        if f is None:
            return None
        return Frame(self.reframer(f.image), f.t, f.seq, self.name)

    def close(self) -> None:
        self.inner.close()
