"""Track the dog's position and heading from an ArUco marker on its back (goal G7).

A marker of known size is fixed flat on the dog's back at a known height, with the marker's
top edge towards the dog's head. Given a calibrated `CameraModel`, the four detected corners
are back-projected onto the horizontal plane at the marker's height. Their centre is the dog's
position, and the direction to the top edge's midpoint is its heading.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from robodog.camera.model import CameraModel

DEFAULT_DICT = cv2.aruco.DICT_4X4_50


@dataclass(frozen=True)
class Pose:
    x: float
    y: float
    heading: float  # radians, CCW from +x
    t: float = 0.0
    error: float = 0.0  # m, how far the back-projected square is from the expected size


class MarkerTracker:
    def __init__(
        self,
        camera: CameraModel,
        marker_id: int = 7,
        marker_height: float = 0.20,
        marker_size: float = 0.12,
        dictionary: int = DEFAULT_DICT,
    ) -> None:
        self.cam = camera
        self.marker_id = marker_id
        self.marker_height = marker_height
        self.marker_size = marker_size
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self.detector = cv2.aruco.ArucoDetector(
            cv2.aruco.getPredefinedDictionary(dictionary), params
        )

    def detect(self, image: np.ndarray) -> dict[int, np.ndarray]:
        """All markers in the image: id -> 4x2 pixel corners (TL, TR, BR, BL)."""
        gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = self.detector.detectMarkers(gray)
        if ids is None:
            return {}
        return {int(i): c.reshape(4, 2) for i, c in zip(ids.ravel(), corners, strict=True)}

    def pose_from_corners(self, corners_px: np.ndarray, t: float = 0.0) -> Pose:
        world = self.cam.pixels_to_plane(corners_px, z=self.marker_height)
        centre = world.mean(axis=0)
        front = world[:2].mean(axis=0)
        heading = math.atan2(front[1] - centre[1], front[0] - centre[0])
        sides = np.linalg.norm(world - np.roll(world, -1, axis=0), axis=1)
        error = float(np.abs(sides - self.marker_size).max())
        return Pose(float(centre[0]), float(centre[1]), heading, t, error)

    def track(self, image: np.ndarray, t: float = 0.0) -> Pose | None:
        found = self.detect(image)
        if self.marker_id not in found:
            return None
        return self.pose_from_corners(found[self.marker_id], t)
