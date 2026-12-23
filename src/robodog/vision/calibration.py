"""Camera calibration: lens (intrinsics) from a checkerboard, room pose from floor markers.

Two steps, done once per camera placement:

1. **Intrinsics** (focal length, centre, lens distortion): photograph a printed checkerboard
   from ~15 angles; `calibrate_intrinsics` fits the pinhole + distortion model. These cheap
   wide-angle lenses have strong barrel distortion, so this matters.
2. **Extrinsics** (where the camera is in the room): lay 4 printed ArUco markers flat on the
   floor and measure their centres with a tape measure; `estimate_extrinsics` solves the
   camera's rotation and position from one image (`solvePnP` on all 16 corners).

The result is a `CameraModel` that `MarkerTracker` uses to turn pixels into metres.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.sim.render import FloorMarker


@dataclass
class IntrinsicsResult:
    K: np.ndarray
    dist: np.ndarray
    rms: float  # reprojection error, pixels; < 1 is good
    size: tuple[int, int]
    n_views: int


def checkerboard_points(pattern: tuple[int, int], square: float) -> np.ndarray:
    """3D corner positions (z=0) of a board with `pattern` inner corners (cols, rows)."""
    cols, rows = pattern
    grid = np.zeros((rows * cols, 3), np.float32)
    grid[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square
    return grid


def find_checkerboard(image: np.ndarray, pattern: tuple[int, int]) -> np.ndarray | None:
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    ok, corners = cv2.findChessboardCorners(gray, pattern)
    if not ok:
        return None
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1e-3)
    return cv2.cornerSubPix(gray, corners, (5, 5), (-1, -1), crit).reshape(-1, 2)


def calibrate_from_corners(
    corner_sets: list[np.ndarray],
    pattern: tuple[int, int],
    square: float,
    size: tuple[int, int],
) -> IntrinsicsResult:
    obj = checkerboard_points(pattern, square)
    objs = [obj] * len(corner_sets)
    imgs = [c.reshape(-1, 1, 2).astype(np.float32) for c in corner_sets]
    rms, K, dist, _, _ = cv2.calibrateCamera(objs, imgs, size, None, None)
    return IntrinsicsResult(K, dist.ravel(), float(rms), size, len(corner_sets))


def calibrate_intrinsics(
    images: list[np.ndarray], pattern: tuple[int, int] = (9, 6), square: float = 0.020
) -> IntrinsicsResult:
    found = [c for c in (find_checkerboard(im, pattern) for im in images) if c is not None]
    if len(found) < 5:
        raise ValueError(f"checkerboard found in only {len(found)} images; need at least 5")
    h, w = images[0].shape[:2]
    return calibrate_from_corners(found, pattern, square, (w, h))


def estimate_extrinsics(
    K: np.ndarray,
    dist: np.ndarray,
    detections: dict[int, np.ndarray],
    layout: list[FloorMarker],
    size: tuple[int, int],
) -> tuple[CameraModel, float]:
    """Camera pose from floor markers. Returns (model, mean reprojection error in pixels)."""
    obj, img = [], []
    for m in layout:
        if m.id in detections:
            obj.append(m.corners(0.0))
            img.append(detections[m.id])
    if len(obj) < 2:
        raise ValueError(f"need at least 2 floor markers visible, got {len(obj)}")
    obj_a = np.concatenate(obj).astype(np.float64)
    img_a = np.concatenate(img).astype(np.float64)
    ok, rvec, tvec = cv2.solvePnP(obj_a, img_a, K, dist, flags=cv2.SOLVEPNP_IPPE)
    if not ok:
        raise RuntimeError("solvePnP failed")
    rvec, tvec = cv2.solvePnPRefineLM(obj_a, img_a, K, dist, rvec, tvec)
    R, _ = cv2.Rodrigues(rvec)
    model = CameraModel(K=K, R=R, t=tvec.ravel(), size=size, dist=np.asarray(dist, float))
    err = np.linalg.norm(model.project(obj_a) - img_a, axis=1).mean()
    return model, float(err)


def save_model(model: CameraModel, path: Path, meta: dict | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "K": model.K.tolist(),
                "dist": np.asarray(model.dist).ravel().tolist(),
                "R": model.R.tolist(),
                "t": model.t.tolist(),
                "size": list(model.size),
                **(meta or {}),
            },
            indent=2,
        )
        + "\n"
    )


def load_model(path: Path) -> CameraModel:
    d = json.loads(Path(path).read_text())
    return CameraModel(
        K=np.array(d["K"]),
        R=np.array(d["R"]),
        t=np.array(d["t"]),
        size=tuple(d["size"]),
        dist=np.array(d["dist"]),
    )
