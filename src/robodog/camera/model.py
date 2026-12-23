"""Pinhole camera model linking room coordinates (metres) and image pixels.

World frame: the floor is z = 0, x/y as in the simulator (top-down, metres), z up.
Camera frame (OpenCV convention): x right, y down, z forward along the optical axis.

The same class serves the simulator (built with `look_at`) and the real cameras (built from
a checkerboard intrinsic calibration plus `solvePnP` on markers at known floor positions).
Lens distortion (`dist`, OpenCV's k1 k2 p1 p2 k3 model) is applied when projecting and
removed when back-projecting, so the cheap cameras' fisheye-ish lenses are handled.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class CameraModel:
    K: np.ndarray  # 3x3 intrinsics
    R: np.ndarray  # 3x3 rotation, world -> camera
    t: np.ndarray  # 3-vector translation, world -> camera
    size: tuple[int, int]  # (width, height) in pixels
    dist: np.ndarray = field(default_factory=lambda: np.zeros(5))

    @classmethod
    def look_at(
        cls,
        position: tuple[float, float, float],
        target: tuple[float, float, float],
        size: tuple[int, int] = (640, 480),
        hfov_deg: float = 90.0,
        up: tuple[float, float, float] = (0.0, 0.0, 1.0),
    ) -> CameraModel:
        """A camera at `position` (metres) looking at `target`, with a horizontal FOV."""
        w, h = size
        f = (w / 2) / np.tan(np.radians(hfov_deg) / 2)
        K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], dtype=float)
        c = np.asarray(position, float)
        z = np.asarray(target, float) - c
        z /= np.linalg.norm(z)
        up_v = np.asarray(up, float)
        if abs(np.dot(z, up_v)) > 0.999:  # looking straight down: pick +y as image "up"
            up_v = np.array([0.0, 1.0, 0.0])
        x = np.cross(z, up_v)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        R = np.stack([x, y, z])  # rows: camera axes expressed in world coords
        return cls(K=K, R=R, t=-R @ c, size=size)

    @property
    def position(self) -> np.ndarray:
        return -self.R.T @ self.t

    def project(self, points: np.ndarray) -> np.ndarray:
        """World points (N,3) -> pixels (N,2), including lens distortion."""
        pts = np.asarray(points, float).reshape(-1, 3)
        rvec, _ = cv2.Rodrigues(self.R)
        px, _ = cv2.projectPoints(pts, rvec, self.t.astype(float), self.K, self.dist)
        return px.reshape(-1, 2)

    def in_front(self, points: np.ndarray) -> np.ndarray:
        cam = (self.R @ np.asarray(points, float).reshape(-1, 3).T).T + self.t
        return cam[:, 2] > 1e-6

    def plane_homography(self, z: float = 0.0) -> np.ndarray:
        """3x3 H mapping (x, y, 1) on the horizontal plane at height z to undistorted pixels."""
        r1, r2, r3 = self.R[:, 0], self.R[:, 1], self.R[:, 2]
        return self.K @ np.column_stack([r1, r2, r3 * z + self.t])

    def pixels_to_plane(self, pixels: np.ndarray, z: float = 0.0) -> np.ndarray:
        """Pixels (N,2) -> points (N,2) on the horizontal plane at height z (metres)."""
        px = np.asarray(pixels, float).reshape(-1, 1, 2)
        if np.any(self.dist):
            px = cv2.undistortPoints(px, self.K, self.dist, P=self.K)
        Hinv = np.linalg.inv(self.plane_homography(z))
        pts = cv2.perspectiveTransform(px, Hinv)
        return pts.reshape(-1, 2)
