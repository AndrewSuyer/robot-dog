"""Bird's-eye view: turn a calibrated camera's picture into a top-down photo of the floor.

Why: the dashboard map is a top view of the room. With a calibrated room camera we can paint
the *real* floor onto it, so you see your actual furniture on the map and can draw it in as
obstacles with the mouse, instead of measuring every box with a tape measure.

How: every point on the flat floor (z = 0) appears in the image through one fixed 3x3
"homography" (`CameraModel.plane_homography`). Chain that with the map's own scale (pixels
per metre, y pointing up) and OpenCV's `warpPerspective` redraws the whole frame from above.
Anything that isn't flat on the floor (a chair, the dog) gets smeared away from the camera.
That's expected: only the floor is mapped exactly. The footprints you draw should follow where
furniture *touches* the floor.
"""

from __future__ import annotations

import cv2
import numpy as np

from robodog.camera.model import CameraModel


def map_to_world(room_h: float, px_per_m: float) -> np.ndarray:
    """3x3: top-down image pixel (u, v, 1) -> floor point (x, y, 1). Image up = world +y."""
    s = 1.0 / px_per_m
    return np.array([[s, 0, 0], [0, -s, room_h], [0, 0, 1.0]])


def birdseye(
    image: np.ndarray,
    cam: CameraModel,
    room: tuple[float, float],
    px_per_m: float = 100.0,
) -> np.ndarray:
    """Top-down image of the room's floor, (room_h * px_per_m) x (room_w * px_per_m) pixels.

    Floor not seen by the camera stays black.
    """
    if np.any(cam.dist):
        image = cv2.undistort(image, cam.K, cam.dist)
    w, h = round(room[0] * px_per_m), round(room[1] * px_per_m)
    H = cam.plane_homography(0.0) @ map_to_world(room[1], px_per_m)  # top-down px -> camera px
    top = cv2.warpPerspective(
        image, H, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0
    )
    # Floor points *behind* the camera also satisfy the homography (mirrored): blank them.
    u, v = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    behind = (H[2, 0] * u + H[2, 1] * v + H[2, 2]) <= 0
    top[behind] = 0
    return top
