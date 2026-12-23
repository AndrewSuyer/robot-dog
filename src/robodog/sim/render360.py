"""Simulated 360° camera: what an Insta360 X3 would see of the room floor, as an equirect image.

Why: so the whole X3 pipeline can be tested without the camera:
1. render the floor (with its printed markers) as seen by a 360° camera at a known spot;
2. `ReframedSource` turns that into a normal pinhole view;
3. the marker detector and `estimate_extrinsics` must find the camera's true position.

This keeps the model deliberately simple. The floor plane is drawn (white, plus the ArUco
markers and the dog's back marker), plus optional markers on the walls
(`vision.self_localize.WallMarker`, for the X3-on-the-dog case). The walls and ceiling
themselves stay grey.

Frame conventions: world x/y on the floor, z up (metres). The 360° camera's own frame is
OpenCV-like (x right, y down, z forward), with "forward" = world heading `yaw_deg` and "down" =
world -z, i.e. the camera stands upright like the X3 on a tripod.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from robodog.sim.render import ARUCO_DICT, FloorMarker


def floor_texture(
    width_m: float,
    height_m: float,
    markers: list[FloorMarker],
    px_per_m: float = 400,
    dog_marker: tuple[float, float, float, int, float] | None = None,
) -> np.ndarray:
    """Top-down image of the floor: white, with each ArUco marker drawn to scale.

    `dog_marker` = (x, y, heading, id, size): a marker lying flat, drawn on the floor plane
    (good enough to test detection; the real one is ~20 cm higher, on the dog's back).
    """
    w, h = int(width_m * px_per_m), int(height_m * px_per_m)
    img = np.full((h, w), 255, np.uint8)
    d = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    items = [(m.x, m.y, m.heading, m.id, m.size) for m in markers]
    if dog_marker is not None:
        items.append(dog_marker)
    for x, y, heading, mid, size in items:
        side = round(size * px_per_m)
        tile = cv2.aruco.generateImageMarker(d, mid, side, borderBits=1)
        # Rotate the tile so its top edge faces `heading` (image up = world +y at 90°).
        pad = int(side * 0.75)
        canvas = np.full((side + 2 * pad, side + 2 * pad), 255, np.uint8)
        canvas[pad : pad + side, pad : pad + side] = tile
        rot = cv2.getRotationMatrix2D(
            (canvas.shape[1] / 2, canvas.shape[0] / 2), math.degrees(heading) - 90, 1.0
        )
        canvas = cv2.warpAffine(canvas, rot, canvas.shape[::-1], borderValue=255)
        cx, cy = round(x * px_per_m), round((height_m - y) * px_per_m)
        y0, x0 = cy - canvas.shape[0] // 2, cx - canvas.shape[1] // 2
        ys, xs = (
            slice(max(y0, 0), min(y0 + canvas.shape[0], h)),
            slice(max(x0, 0), min(x0 + canvas.shape[1], w)),
        )
        img[ys, xs] = np.minimum(
            img[ys, xs], canvas[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0]
        )
    return img


def camera_axes(yaw_deg: float) -> np.ndarray:
    """Columns = the 360° camera's x, y, z axes in world coordinates (upright, facing yaw)."""
    yaw = math.radians(yaw_deg)
    z = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    y = np.array([0.0, 0.0, -1.0])
    x = np.cross(y, z)
    return np.column_stack([x, y, z])


def render_equirect(
    texture: np.ndarray,
    width_m: float,
    height_m: float,
    position: tuple[float, float, float],
    yaw_deg: float = 0.0,
    size: tuple[int, int] = (4096, 2048),
    px_per_m: float = 400,
    wall_markers: list | None = None,
) -> np.ndarray:
    """Equirect (BGR) image of the textured floor (and wall markers) seen from `position`."""
    w, h = size
    lon = ((np.arange(w) + 0.5) / w - 0.5) * 2 * math.pi
    lat = (0.5 - (np.arange(h) + 0.5) / h) * math.pi
    lon, lat = np.meshgrid(lon, lat)
    ray_cam = np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    ray = ray_cam @ camera_axes(yaw_deg).T
    cz = position[2]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(ray[..., 2] < -1e-6, -cz / ray[..., 2], np.nan)
    px = position[0] + t * ray[..., 0]
    py = position[1] + t * ray[..., 1]
    u = (px * px_per_m - 0.5).astype(np.float32)
    v = ((height_m - py) * px_per_m - 0.5).astype(np.float32)
    u[np.isnan(u)] = -1e4
    v[np.isnan(v)] = -1e4
    gray = cv2.remap(
        texture, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=128
    )
    for m in wall_markers or []:
        _draw_wall_marker(gray, m, np.asarray(position, float), ray, t)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def _draw_wall_marker(gray, m, cam: np.ndarray, ray: np.ndarray, floor_t: np.ndarray) -> None:
    """Paint marker `m` (a WallMarker, printed with a white margin) where rays hit it."""
    n, right, up = m.axes()
    c = np.array([m.x, m.y, m.z])
    denom = ray @ n
    with np.errstate(divide="ignore", invalid="ignore"):
        t = ((c - cam) @ n) / denom
    hit = cam + t[..., None] * ray
    lu = (hit - c) @ right
    lv = -((hit - c) @ up)  # image down
    paper = m.size * 1.5  # the printed square with its white margin
    ok = (denom < -1e-6) & (t > 0) & (np.abs(lu) < paper / 2) & (np.abs(lv) < paper / 2)
    ok &= ~(floor_t < t)  # a floor point in front would hide it (never, for markers above it)
    if not ok.any():
        return
    n_px = 300
    side = round(n_px / 1.5)
    tile = np.full((n_px, n_px), 255, np.uint8)
    d = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    off = (n_px - side) // 2
    tile[off : off + side, off : off + side] = cv2.aruco.generateImageMarker(
        d, m.id, side, borderBits=1
    )
    tu = ((lu / paper + 0.5) * n_px - 0.5).astype(np.float32)
    tv = ((lv / paper + 0.5) * n_px - 0.5).astype(np.float32)
    vals = cv2.remap(tile, tu, tv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    gray[ok] = vals[ok]
