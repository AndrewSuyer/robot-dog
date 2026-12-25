"""Frame sources: one interface for every camera, real or simulated.

A `CameraSource` yields timestamped `Frame`s. Real backends wrap OpenCV's VideoCapture (USB
webcams, video files, RTSP/HTTP streams); `SimCameraSource` renders the simulated world.
Network-camera protocols that OpenCV can't open directly (Jieli CTP, Viidure) will get their
own backends once the dash cam probe (H11) says which one applies.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np


@dataclass
class Frame:
    image: np.ndarray  # BGR uint8, (h, w, 3)
    t: float  # capture time on the source's clock (s)
    seq: int
    source: str


class CameraSource(Protocol):
    name: str

    def read(self) -> Frame | None:
        """Next frame, or None at end of stream / on failure."""
        ...

    def close(self) -> None: ...


SYSFS_V4L = Path("/sys/class/video4linux")
X3_VENDOR = "2e1a"  # Arashi Vision (Insta360). Webcam mode is product 00c1 (H27, 2026-12-24)

# The X3's webcam picture (H27 frames, 2026-12-24): 16:9, the two lenses' views stacked: the
# back lens (facing the user) on top, the front lens below. Not the 1:2 shape reviews
# described, so `guess_layout` calls it an ordinary picture. With `--camera x3`, `--reframe
# auto` uses this layout instead. [Inferred from one blurry 640x360 frame. Each strip covering
# 180 deg of longitude, and which yaw is "straight ahead", are Unknown until H42.]
X3_WEBCAM_SIZE = (1920, 1080)  # its largest mode (MJPG, 30 fps)
X3_WEBCAM_LAYOUT = "stacked_equirect"

NOT_IN_WEBCAM_MODE = (
    "The Insta360 X3 is not showing up as a webcam. Unplug the USB cable, wake the camera "
    "(press the power button once so the screen is on), plug it back in, and choose "
    "'Webcam' / 'USB webcam' if the camera asks. Then run the command again."
)


@dataclass(frozen=True)
class VideoNode:
    path: str  # /dev/videoN
    name: str  # the driver's name for it, e.g. "Insta360 X3"
    index: int  # 0 = the picture stream; 1 = metadata (UVC cameras make two nodes)
    usb: str  # the USB device's sysfs path, shared by all nodes of one camera
    vendor: str  # USB vendor id, e.g. "2e1a"


def video_nodes(root: Path = SYSFS_V4L) -> list[VideoNode]:
    """Every /dev/videoN, read from sysfs (no camera access, so it never disturbs one)."""
    out = []
    for d in sorted(root.glob("video*"), key=lambda p: int(re.sub(r"\D", "", p.name) or 0)):

        def read(name: str, base: Path = d) -> str:
            try:
                return (base / name).read_text().strip()
            except OSError:
                return ""

        usb = (d / "device").resolve().parent  # the USB interface's parent is the device
        out.append(
            VideoNode(
                path=f"/dev/{d.name}",
                name=read("name"),
                index=int(read("index") or 0),
                usb=str(usb),
                vendor=read("idVendor", usb),
            )
        )
    return out


def resolve_camera(target: int | str, root: Path = SYSFS_V4L) -> int | str:
    """Turn what the owner typed into something OpenCV can open.

    * ``x3``: the Insta360 X3's picture node (raises with plain advice if it isn't plugged
      in in webcam mode);
    * ``auto``: the first webcam's picture node;
    * a node that carries no pictures (``/dev/video1`` of a UVC camera is its metadata
      stream: OpenCV can't open it, the owner's H27 traceback) is swapped for its picture
      sibling, with a note;
    * anything else (an index, a file, a URL) is passed through.
    """
    nodes = video_nodes(root)
    pictures = [n for n in nodes if n.index == 0]
    if target in ("x3", "auto"):
        found = [n for n in pictures if target == "auto" or n.vendor == X3_VENDOR]
        if not found:
            if target == "x3":
                raise RuntimeError(NOT_IN_WEBCAM_MODE)
            raise RuntimeError("No webcam is plugged in (no /dev/video* picture stream).")
        return found[0].path
    path = f"/dev/video{target}" if isinstance(target, int) else target
    node = next((n for n in nodes if n.path == path), None)
    if node is not None and node.index != 0:
        sibling = next((n for n in pictures if n.usb == node.usb), None)
        if sibling is not None:
            print(
                f"note: {path} is {node.name}'s metadata stream, not its picture; "
                f"using {sibling.path}",
                flush=True,
            )
            return sibling.path
    return target


class OpenCVSource:
    """USB webcam (`0`, `/dev/video2`, `x3`, `auto`), video file, or stream URL via OpenCV."""

    def __init__(
        self,
        target: int | str,
        size: tuple[int, int] | None = None,
        fourcc: str | None = "MJPG",
        name: str | None = None,
    ) -> None:
        import cv2

        asked, target = target, resolve_camera(target)
        self.name = name or str(target)
        self.cap = cv2.VideoCapture(target)
        if not self.cap.isOpened():
            hint = " " + NOT_IN_WEBCAM_MODE if asked == "x3" else ""
            raise RuntimeError(f"cannot open camera source {target!r}.{hint}")
        if fourcc:  # must be set before the size for UVC cameras (dossier §5.3)
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*fourcc))
        if size:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        self.seq = 0

    @property
    def size(self) -> tuple[int, int]:
        import cv2

        return (
            int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )

    def read(self) -> Frame | None:
        ok, img = self.cap.read()
        if not ok:
            return None
        self.seq += 1
        return Frame(img, time.monotonic(), self.seq, self.name)

    def close(self) -> None:
        self.cap.release()


class SimCameraSource:
    """Renders the current state of a simulated dog each time a frame is read."""

    def __init__(self, render: Callable[[], np.ndarray], now: Callable[[], float], name="sim"):
        self.name = name
        self._render = render
        self._now = now
        self.seq = 0

    def read(self) -> Frame | None:
        self.seq += 1
        return Frame(self._render(), self._now(), self.seq, self.name)

    def close(self) -> None:
        pass
