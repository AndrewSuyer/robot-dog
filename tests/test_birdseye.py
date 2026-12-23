"""Bird's-eye view: a camera picture of the floor, redrawn from above, matches the floor."""

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.vision.birdseye import birdseye, map_to_world

ROOM = (3.0, 3.0)
PX = 100.0


def _floor_texture():
    """A 300x300 top view: checkerboard plus a red square at x 2.0-2.4 m, y 0.5-0.9 m."""
    yy, xx = np.mgrid[0:300, 0:300]
    img = np.where(((xx // 25) + (yy // 25)) % 2 == 0, 200, 60).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    # world y 0.5-0.9 -> rows (3.0-0.9)*100 .. (3.0-0.5)*100
    img[210:250, 200:240] = (0, 0, 255)
    return img


def _photograph(texture, cam):
    """What `cam` sees of a floor painted with `texture` (the inverse of birdseye)."""
    H = cam.plane_homography(0.0) @ map_to_world(ROOM[1], PX)  # top-down px -> camera px
    return cv2.warpPerspective(texture, H, cam.size, flags=cv2.INTER_LINEAR, borderValue=0)


def test_tilted_camera_round_trip():
    cam = CameraModel.look_at((1.5, -0.8, 2.2), (1.5, 1.5, 0), size=(1280, 720), hfov_deg=90)
    tex = _floor_texture()
    top = birdseye(_photograph(tex, cam), cam, ROOM, PX)
    assert top.shape == (300, 300, 3)
    seen = top.any(axis=2)
    assert seen.mean() > 0.5  # most of the floor is in view
    err = np.abs(top.astype(int) - tex.astype(int)).sum(axis=2)[seen]
    assert np.median(err) < 30
    # the red square lands where it is on the floor
    red = (top[..., 2] > 180) & (top[..., 1] < 80) & (top[..., 0] < 80)
    rows, cols = np.nonzero(red)
    assert abs(cols.mean() - 220) < 4 and abs(rows.mean() - 230) < 4


def test_floor_behind_a_horizontal_camera_stays_black():
    # Camera low and looking along +y: the floor at small y is behind it.
    cam = CameraModel.look_at((1.5, 1.5, 0.5), (1.5, 3.0, 0.3), size=(640, 480), hfov_deg=90)
    top = birdseye(np.full((480, 640, 3), 255, np.uint8), cam, ROOM, PX)
    assert not top[-60:].any()  # rows near y = 0 (behind): nothing mirrored there
    assert top[:100].any()  # in front: floor visible
