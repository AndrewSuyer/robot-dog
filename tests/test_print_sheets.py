"""The printable sheets must be detectable and at the stated physical size."""

import cv2
import numpy as np

from robodog.tools import print_sheets as ps
from robodog.vision.calibration import find_checkerboard


def _detect(img: np.ndarray) -> dict[int, np.ndarray]:
    det = cv2.aruco.ArucoDetector(
        cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), cv2.aruco.DetectorParameters()
    )
    corners, ids, _ = det.detectMarkers(img)
    if ids is None:
        return {}
    return {int(i): c.reshape(4, 2) for i, c in zip(ids.ravel(), corners, strict=True)}


def test_dog_marker_sheet_scale_and_id():
    img = np.array(ps.dog_marker_sheet(marker_id=7, side_mm=120))
    small = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    found = _detect(small)
    assert set(found) == {7}
    side_px = np.linalg.norm(found[7][0] - found[7][1]) / 0.25
    assert abs(side_px / ps.DPI * 25.4 - 120) < 1.5  # mm


def test_floor_marker_sheets_have_distinct_ids():
    for i in range(4):
        img = np.array(ps.floor_marker_sheet(i))
        assert set(_detect(cv2.resize(img, None, fx=0.2, fy=0.2))) == {i}


def test_checkerboard_sheet_is_detectable():
    img = np.array(ps.checkerboard_sheet((9, 6), 20))
    small = cv2.resize(img, None, fx=0.3, fy=0.3, interpolation=cv2.INTER_AREA)
    corners = find_checkerboard(small, (9, 6))
    assert corners is not None and len(corners) == 54
