"""360° reprojection: checked with synthetic panoramas whose geometry we know exactly."""

import math

import cv2
import numpy as np
import pytest

from robodog.camera.panorama import DualFisheye, Reframer, VirtualView, equirect_maps


def longitude_image(w=720, h=360):
    """Equirect where each pixel stores its own longitude (deg) and latitude (deg)."""
    lon = ((np.arange(w) + 0.5) / w - 0.5) * 360
    lat = (0.5 - (np.arange(h) + 0.5) / h) * 180
    return np.stack(np.meshgrid(lon, lat), axis=-1).astype(np.float32)


@pytest.mark.parametrize(
    ("yaw", "pitch", "lon", "lat"), [(0, 0, 0, 0), (90, 0, 90, 0), (-90, 0, -90, 0), (0, 45, 0, 45)]
)
def test_view_centre_looks_where_asked(yaw, pitch, lon, lat):
    img = longitude_image()
    out = Reframer(VirtualView(yaw, pitch, 60, 64, 48))(img)
    c = out[24, 32]
    assert c[0] == pytest.approx(lon, abs=1.0)
    assert c[1] == pytest.approx(lat, abs=1.0)


def test_right_of_image_is_right_and_top_is_up():
    out = Reframer(VirtualView(0, 0, 90, 64, 48))(longitude_image())
    assert out[24, 60, 0] > 30  # right edge: positive longitude
    assert out[2, 32, 1] > 20  # top edge: positive latitude


def test_behind_the_camera_wraps_around():
    out = Reframer(VirtualView(180, 0, 40, 64, 48))(longitude_image())
    left, right = out[24, 5, 0], out[24, 58, 0]
    assert left > 150 and right < -150  # seam at ±180 handled by BORDER_WRAP


def checkerboard(w=320, h=240, sq=20):
    yy, xx = np.mgrid[0:h, 0:w]
    return (((xx // sq + yy // sq) % 2) * 255).astype(np.uint8)


def test_equirect_round_trip_preserves_a_pinhole_image():
    """Paint a pinhole image onto the sphere, then reframe it back: nearly identical."""
    view = VirtualView(30, -10, 70, 320, 240)
    src = checkerboard()
    w, h = 2048, 1024
    lon = ((np.arange(w) + 0.5) / w - 0.5) * 2 * math.pi
    lat = (0.5 - (np.arange(h) + 0.5) / h) * math.pi
    lon, lat = np.meshgrid(lon, lat)
    ray = np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    from robodog.camera.panorama import rotation

    cam = ray @ rotation(view.yaw_deg, view.pitch_deg)  # into the view's frame
    k = view.intrinsics()
    with np.errstate(divide="ignore", invalid="ignore"):
        u = k[0, 0] * cam[..., 0] / cam[..., 2] + k[0, 2] - 0.5
        v = k[1, 1] * cam[..., 1] / cam[..., 2] + k[1, 2] - 0.5
    u[cam[..., 2] <= 0] = -1e4
    pano = cv2.remap(src, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR)
    back = Reframer(view)(pano)
    inner = (slice(10, -10), slice(10, -10))
    assert np.mean(np.abs(back[inner].astype(int) - src[inner].astype(int))) < 12


def test_equirect_maps_are_float32_and_shaped():
    mx, my = equirect_maps(VirtualView(width=32, height=24), 100, 50)
    assert mx.shape == (24, 32) and mx.dtype == np.float32 and my.dtype == np.float32


def test_dual_fisheye_front_and_back_lens():
    """Straight ahead samples the left circle's centre; straight behind, the right one's."""
    w, h = 1440, 720
    frame = np.zeros((h, w), np.float32)
    frame[:, : w // 2] = 1.0  # front lens = left half
    frame[:, w // 2 :] = 2.0
    front = Reframer(VirtualView(0, 0, 60, 32, 24), "dual_fisheye")(frame)
    back = Reframer(VirtualView(180, 0, 60, 32, 24), "dual_fisheye")(frame)
    assert np.all(front == 1.0) and np.all(back == 2.0)
    mx, my = DualFisheye().maps(VirtualView(0, 0, 10, 2, 2), w, h)
    assert np.allclose(mx.mean(), w / 4 - 0.5, atol=2) and np.allclose(
        my.mean(), h / 2 - 0.5, atol=2
    )
    # 80° to the right lands at radius 80/100 of the circle, right of the centre.
    mx, my = DualFisheye().maps(VirtualView(80, 0, 1, 2, 2), w, h)
    assert mx.mean() == pytest.approx(w / 4 + 0.8 * 360 - 0.5, abs=3)


def test_unknown_layout_rejected():
    with pytest.raises(ValueError):
        Reframer(VirtualView(), "cubemap")


def test_x3_on_the_ceiling_finds_its_own_position():
    """Whole X3 room-camera pipeline in simulation.

    A 360° camera 2.4 m above the floor sees four printed floor markers. Reframing straight
    down gives a pinhole view with *known* intrinsics; floor-marker calibration must then
    recover where the camera hangs, without any checkerboard calibration.
    """
    from robodog.camera.model import CameraModel
    from robodog.camera.panorama import ReframedSource
    from robodog.camera.source import Frame
    from robodog.sim.render import FloorMarker
    from robodog.sim.render360 import floor_texture, render_equirect
    from robodog.vision.aruco_tracker import MarkerTracker
    from robodog.vision.calibration import estimate_extrinsics

    layout = [
        FloorMarker(0, 0.7, 0.7),
        FloorMarker(1, 2.3, 0.6),
        FloorMarker(2, 2.4, 2.3),
        FloorMarker(3, 0.6, 2.4),
    ]
    tex = floor_texture(3.0, 3.0, layout)
    cam_pos = (1.45, 1.55, 2.4)
    pano = render_equirect(tex, 3.0, 3.0, cam_pos, yaw_deg=30)

    class OneFrame:
        name = "x3-sim"

        def read(self):
            return Frame(pano, 0.0, 1, self.name)

        def close(self):
            pass

    view = VirtualView(yaw_deg=0, pitch_deg=-90, hfov_deg=100, width=1600, height=1200)
    src = ReframedSource(OneFrame(), view)
    frame = src.read()
    assert frame.image.shape == (1200, 1600, 3) and "equirect" in src.name
    k = view.intrinsics()
    probe = CameraModel(K=k, R=np.eye(3), t=np.zeros(3), size=(1600, 1200))
    detections = MarkerTracker(probe).detect(frame.image)
    assert {0, 1, 2, 3} <= set(detections)
    est, err = estimate_extrinsics(k, np.zeros(5), detections, layout, (1600, 1200))
    assert err < 2.0
    assert np.allclose(est.position, cam_pos, atol=0.03)


def _checker_equirect(w=1024, h=512):
    yy, xx = np.mgrid[0:h, 0:w]
    img = (((xx // 32) + (yy // 32)) % 2 * 200 + 30).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    img[:, : w // 4, 2] = 255  # a red quarter, so the halves are distinguishable
    return img


def test_guess_layout():
    from robodog.camera.panorama import guess_layout

    eq = _checker_equirect()
    assert guess_layout(eq) == "equirect"
    stacked = np.vstack([eq[:, :512], eq[:, 512:]])
    assert guess_layout(stacked) == "stacked_equirect"
    fisheye = np.zeros((720, 1440, 3), np.uint8)
    for cx in (360, 1080):
        cv2.circle(fisheye, (cx, 360), 350, (180, 160, 140), -1)
    assert guess_layout(fisheye) == "dual_fisheye"
    assert guess_layout(np.full((720, 1280, 3), 120, np.uint8)) == "pinhole"


def test_auto_layout_reframes_stacked_like_the_original():
    from robodog.camera.panorama import Reframer, unstack

    eq = _checker_equirect()
    stacked = np.vstack([eq[:, :512], eq[:, 512:]])
    assert np.array_equal(unstack(stacked), eq)
    view = VirtualView(-120, 10, 90, 320, 240)
    auto = Reframer(view, "auto")
    out = auto(stacked)
    assert auto.layout == "stacked_equirect"
    assert np.array_equal(out, Reframer(view, "equirect")(eq))
    with pytest.raises(ValueError, match="360"):
        Reframer(view, "auto")(np.full((720, 1280, 3), 120, np.uint8))
