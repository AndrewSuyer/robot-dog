"""`robodog room-calib`: find where a live camera is in the room, from printed floor markers.

What it's for: once a camera gives live video (the Insta360 X3 in webcam mode, H27), this
turns it into a measuring instrument for the dog's position (goal G7). Steps:

1. Lay the four floor markers (`docs/print/floor-markers-id0-3-150mm.pdf`) flat on the floor.
2. Measure each marker's centre with a tape measure from one corner of the room, and write
   the numbers into a layout file (example: `docs/print/floor-layout.example.json`).
3. Run this command. It reads frames until it sees at least two markers, solves the camera's
   position (`calibration.estimate_extrinsics`), and saves a camera model JSON plus an image
   with the detections drawn on it.

Intrinsics (focal length, lens centre) come from one of two places:
- a 360° camera reframed with `--reframe`: exact, computed from the virtual view, so no
  checkerboard is needed. The reframe settings are saved in the JSON and the dashboard
  re-applies them automatically (`robodog web --calib ...`).
- an ordinary camera: `--intrinsics` names a JSON from the checkerboard calibration.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import asdict
from pathlib import Path

import cv2
import numpy as np

from robodog.camera.model import CameraModel
from robodog.camera.panorama import ReframedSource, VirtualView, rotation
from robodog.sim.render import FloorMarker
from robodog.vision.aruco_tracker import MarkerTracker
from robodog.vision.calibration import estimate_extrinsics, load_model, save_model


def load_layout(path: Path) -> list[FloorMarker]:
    """Layout file: a list of {"id", "x", "y"} (metres), optional "heading_deg", "size" (m)."""
    out = []
    for m in json.loads(Path(path).read_text()):
        out.append(
            FloorMarker(
                int(m["id"]),
                float(m["x"]),
                float(m["y"]),
                size=float(m.get("size", 0.15)),
                heading=np.radians(float(m.get("heading_deg", 90.0))),
            )
        )
    if len(out) < 2:
        raise ValueError(f"{path}: need at least 2 markers")
    return out


def reframe_meta(view: VirtualView, layout: str) -> dict:
    return {"reframe": {"layout": layout, **asdict(view)}}


def view_from_meta(meta: dict) -> tuple[VirtualView, str] | None:
    r = meta.get("reframe")
    if not r:
        return None
    r = dict(r)
    layout = r.pop("layout")
    return VirtualView(**r), layout


def calibrate(
    source,
    K: np.ndarray,
    dist: np.ndarray,
    size: tuple[int, int],
    layout: list[FloorMarker],
    max_frames: int = 60,
) -> tuple[CameraModel, float, np.ndarray, dict]:
    """Read frames until ≥2 known markers are seen; return (model, error px, image, detections)."""
    probe = MarkerTracker(CameraModel(K=K, R=np.eye(3), t=np.zeros(3), size=size, dist=dist))
    known = {m.id for m in layout}
    best: tuple[np.ndarray, dict] | None = None
    for _ in range(max_frames):
        frame = source.read()
        if frame is None:
            break
        det = {k: v for k, v in probe.detect(frame.image).items() if k in known}
        if best is None or len(det) > len(best[1]):
            best = (frame.image, det)
        if len(det) == len(known):
            break
    if best is None or len(best[1]) < 2:
        seen = sorted(best[1]) if best else []
        raise RuntimeError(f"saw markers {seen}; need at least 2 of {sorted(known)}")
    image, det = best
    model, err = estimate_extrinsics(K, dist, det, layout, size)
    return model, err, image, det


def run(
    camera: str,
    layout_path: Path,
    out: Path,
    view: VirtualView | None = None,
    reframe_layout: str = "equirect",
    intrinsics: Path | None = None,
    capture_size: tuple[int, int] | None = None,
    aim: bool = False,
) -> int:
    from robodog.camera.source import OpenCVSource

    target: int | str = int(camera) if camera.isdigit() else camera
    source = OpenCVSource(target, size=capture_size)
    meta: dict = {"camera": camera, "calibrated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        if view is not None and aim:  # look around for the markers first
            first = source.read()
            if first is None:
                print("no frame from the camera")
                return 1
            view = auto_aim(first.image, load_layout(layout_path), view.width, view.height)
            print(f"auto-aim: yaw {view.yaw_deg}°, pitch {view.pitch_deg}°, fov {view.hfov_deg}°")
        if view is not None:
            source = ReframedSource(source, view, reframe_layout)
            K, dist, size = view.intrinsics(), np.zeros(5), (view.width, view.height)
        elif intrinsics is not None:
            m = load_model(intrinsics)
            K, dist, size = m.K, m.dist, m.size
        else:
            print("Need --reframe (360° camera) or --intrinsics (checkerboard result).")
            return 2
        layout = load_layout(layout_path)
        model, err, image, det = calibrate(source, K, dist, size, layout)
    finally:
        source.close()
    if view is not None:  # "auto" is now resolved to the layout actually seen
        meta |= reframe_meta(view, source.reframer.layout)
    meta |= {"reprojection_error_px": round(err, 2), "markers_seen": sorted(det)}
    save_model(model, out, meta)
    shown = image.copy()
    for mid, corners in det.items():
        cv2.polylines(shown, [corners.astype(np.int32)], True, (0, 0, 255), 2)
        cv2.putText(shown, str(mid), tuple(corners[0].astype(int)), 0, 1.0, (0, 0, 255), 2)
    cv2.imwrite(str(out.with_suffix(".jpg")), shown)
    x, y, z = model.position
    print(f"markers seen: {sorted(det)}; reprojection error {err:.2f} px")
    print(f"camera at x={x:.2f} m, y={y:.2f} m, height {z:.2f} m  ->  saved {out}")
    if err > 3:
        print("WARNING: large error. Re-measure the marker positions or check the layout file.")
    return 0


def auto_aim(
    pano: np.ndarray, layout: list[FloorMarker], width: int = 1280, height: int = 960
) -> VirtualView:
    """Point the virtual view at the floor markers, however the 360° camera is mounted.

    Looks around (8 directions x 4 tilts), finds the floor markers, then aims at their middle
    with a field of view wide enough for all of them (plus a margin).
    """
    from robodog.camera.panorama import Reframer, guess_layout, unstack

    if guess_layout(pano) == "stacked_equirect":
        pano = unstack(pano)
    known = {m.id for m in layout}
    rays = []
    for pitch in (-90, -60, -35, -10):
        for yaw in range(0, 360, 45):
            view = VirtualView(yaw, pitch, 90, 800, 800)
            probe = MarkerTracker(
                CameraModel(K=view.intrinsics(), R=np.eye(3), t=np.zeros(3), size=(800, 800))
            )
            for mid, c in probe.detect(Reframer(view)(pano)).items():
                if mid in known:
                    u, v = c.mean(axis=0)
                    d = np.array([(u - 400) / view.focal, (v - 400) / view.focal, 1.0])
                    d = rotation(view.yaw_deg, view.pitch_deg) @ (d / np.linalg.norm(d))
                    rays.append(d)
    if not rays:
        raise RuntimeError("auto-aim: no floor markers found in any direction")
    centre = np.mean(rays, axis=0)
    centre /= np.linalg.norm(centre)
    yaw = math.degrees(math.atan2(centre[0], centre[2]))
    pitch = math.degrees(math.asin(-centre[1]))
    spread = max(math.degrees(math.acos(np.clip(r @ centre, -1, 1))) for r in rays)
    # the shorter (vertical) side must cover every marker, plus ~12 degrees of margin
    half_v = math.radians(min(70.0, spread + 12.0))
    hfov = math.degrees(2 * math.atan(math.tan(half_v) * width / height))
    hfov = float(min(150.0, max(60.0, hfov)))
    return VirtualView(round(yaw, 1), round(pitch, 1), round(hfov, 1), width, height)
