"""Render what a fixed room camera would see of the simulated world.

Deliberately simple 2.5D graphics: everything is made of vertical prisms (obstacles, the dog's
body) drawn back-to-front with flat shading. The dog carries an ArUco marker on its back,
rendered with the correct perspective so the real tracker code can be tested on it. Optional
blur and noise roughly imitate a cheap camera.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.sim.dog_model import DogState
from robodog.sim.world import Box, Disc, World

ARUCO_DICT = cv2.aruco.DICT_4X4_50


@dataclass(frozen=True)
class FloorMarker:
    """A printed ArUco marker lying flat on the floor, used to calibrate the camera's pose.

    `size` is the black square's edge (metres). The marker's top edge faces `heading`.
    """

    id: int
    x: float
    y: float
    size: float = 0.15
    heading: float = math.pi / 2  # top edge towards +y by default

    def corners(self, z: float = 0.0) -> np.ndarray:
        """World corners (TL, TR, BR, BL) of the black square, shape (4, 3)."""
        return marker_corners(self.x, self.y, self.heading, self.size / 2, z)


def marker_corners(x: float, y: float, heading: float, half: float, z: float) -> np.ndarray:
    """Corners TL, TR, BR, BL of a square marker lying flat, top edge towards `heading`."""
    c, s = math.cos(heading), math.sin(heading)
    rot = np.array([[c, -s], [s, c]])
    local = np.array([[half, half], [half, -half], [-half, -half], [-half, half]])
    xy = local @ rot.T + np.array([x, y])
    return np.column_stack([xy, np.full(4, z)])


def marker_image(marker_id: int, cell_px: int = 20, dictionary: int = ARUCO_DICT) -> np.ndarray:
    """ArUco marker (4x4 bits + black border) with a one-cell white quiet zone: 8x8 cells."""
    d = cv2.aruco.getPredefinedDictionary(dictionary)
    inner = cv2.aruco.generateImageMarker(d, marker_id, 6 * cell_px, borderBits=1)
    pad = cell_px
    return cv2.copyMakeBorder(inner, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)


@dataclass
class DogAppearance:
    length: float = 0.32  # m (dossier: ~32 x 17 x 20 cm)
    width: float = 0.17
    height: float = 0.20  # top of the back, where the marker sits
    marker_id: int = 7
    marker_size: float = 0.12  # m, black square edge (excluding the white quiet zone)


def _prism(footprint: np.ndarray, z0: float, z1: float) -> list[np.ndarray]:
    """Faces (each (k,3)) of a vertical prism over a 2D footprint polygon."""
    n = len(footprint)
    faces = []
    for i in range(n):
        a, b = footprint[i], footprint[(i + 1) % n]
        faces.append(np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]]))
    faces.append(np.array([[*p, z1] for p in footprint]))
    return faces


def dog_footprint(state: DogState, look: DogAppearance) -> np.ndarray:
    c, s = math.cos(state.heading), math.sin(state.heading)
    hl, hw = look.length / 2, look.width / 2
    local = np.array([[hl, hw], [hl, -hw], [-hl, -hw], [-hl, hw]])
    rot = np.array([[c, -s], [s, c]])
    return local @ rot.T + np.array([state.x, state.y])


class OverheadRenderer:
    def __init__(
        self,
        world: World,
        camera: CameraModel,
        look: DogAppearance | None = None,
        obstacle_height: float = 0.30,
        noise: float = 0.0,
        blur: int = 0,
        seed: int | None = None,
        floor_markers: list[FloorMarker] | None = None,
    ) -> None:
        self.world = world
        self.cam = camera
        self.look = look or DogAppearance()
        self.obstacle_height = obstacle_height
        self.noise = noise
        self.blur = blur
        self.rng = np.random.default_rng(seed)
        self.floor_markers = floor_markers or []
        self._marker_cache: dict[int, np.ndarray] = {}

    # ---------------------------------------------------------------- helpers
    def _poly(self, img: np.ndarray, pts3d: np.ndarray, color, outline=None) -> None:
        if not self.cam.in_front(pts3d).all():
            return
        px = self.cam.project(pts3d)
        poly = np.round(px * 16).astype(np.int32)  # 4 bits of sub-pixel precision
        cv2.fillPoly(img, [poly], color, lineType=cv2.LINE_AA, shift=4)
        if outline is not None:
            cv2.polylines(img, [poly], True, outline, 1, cv2.LINE_AA, shift=4)

    def _draw_prism(self, img, footprint, z0, z1, base_color) -> None:
        cam_pos = self.cam.position
        faces = _prism(footprint, z0, z1)
        # back-to-front within the prism
        faces.sort(key=lambda f: -np.linalg.norm(f.mean(axis=0) - cam_pos))
        for i, f in enumerate(faces):
            top = np.allclose(f[:, 2], z1)
            shade = 1.0 if top else 0.6 + 0.3 * (i % 2)
            color = tuple(int(c * shade) for c in base_color)
            self._poly(img, f, color, outline=(40, 40, 40))

    def _draw_marker(self, img, marker_id, x, y, heading, size, z) -> None:
        """Paint a flat marker (top edge towards `heading`) with its white quiet zone."""
        if marker_id not in self._marker_cache:
            self._marker_cache[marker_id] = marker_image(marker_id)
        mimg = self._marker_cache[marker_id]
        half = size / 2 * 8 / 6  # the image is 8 cells wide; the black square is 6
        pts3d = marker_corners(x, y, heading, half, z + 1e-3)
        if not self.cam.in_front(pts3d).all():
            return
        dst = self.cam.project(pts3d).astype(np.float32)
        h, w = mimg.shape
        src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
        M = cv2.getPerspectiveTransform(src, dst)
        size = (img.shape[1], img.shape[0])
        warped = cv2.warpPerspective(mimg, M, size, flags=cv2.INTER_LINEAR)
        mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, size)
        sel = mask > 127
        img[sel] = np.repeat(warped[sel][:, None], 3, axis=1)

    # ---------------------------------------------------------------- main
    def render(self, state: DogState) -> np.ndarray:
        w, h = self.cam.size
        img = np.full((h, w, 3), (70, 60, 55), np.uint8)  # walls / outside
        W, H = self.world.width, self.world.height
        self._poly(img, np.array([[0, 0, 0], [W, 0, 0], [W, H, 0], [0, H, 0]]), (175, 180, 185))
        for gx in np.arange(0.5, W, 0.5):
            self._poly(
                img,
                np.array(
                    [[gx - 0.004, 0, 0], [gx + 0.004, 0, 0], [gx + 0.004, H, 0], [gx - 0.004, H, 0]]
                ),
                (150, 155, 160),
            )
        for gy in np.arange(0.5, H, 0.5):
            self._poly(
                img,
                np.array(
                    [[0, gy - 0.004, 0], [W, gy - 0.004, 0], [W, gy + 0.004, 0], [0, gy + 0.004, 0]]
                ),
                (150, 155, 160),
            )
        for fm in self.floor_markers:
            self._draw_marker(img, fm.id, fm.x, fm.y, fm.heading, fm.size, 0.0)

        items = []
        for o in self.world.obstacles:
            if isinstance(o, Box):
                fp = np.array([[o.x0, o.y0], [o.x1, o.y0], [o.x1, o.y1], [o.x0, o.y1]])
            elif isinstance(o, Disc):
                a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
                fp = np.column_stack([o.x + o.r * np.cos(a), o.y + o.r * np.sin(a)])
            else:
                continue
            items.append((fp, self.obstacle_height, (60, 110, 200), False))
        items.append((dog_footprint(state, self.look), self.look.height, (235, 235, 235), True))
        cam_pos = self.cam.position
        items.sort(key=lambda it: -np.linalg.norm(np.append(it[0].mean(axis=0), 0) - cam_pos))
        for fp, top, color, is_dog in items:
            self._draw_prism(img, fp, 0.0, top, color)
            if is_dog:
                lk = self.look
                self._draw_marker(
                    img, lk.marker_id, state.x, state.y, state.heading, lk.marker_size, lk.height
                )

        if self.blur:
            img = cv2.GaussianBlur(img, (self.blur | 1, self.blur | 1), 0)
        if self.noise:
            n = self.rng.normal(0, self.noise, img.shape)
            img = np.clip(img.astype(float) + n, 0, 255).astype(np.uint8)
        return img
