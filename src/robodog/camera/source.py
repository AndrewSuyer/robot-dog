"""Frame sources: one interface for every camera, real or simulated.

A `CameraSource` yields timestamped `Frame`s. Real backends wrap OpenCV's VideoCapture (USB
webcams, video files, RTSP/HTTP streams); `SimCameraSource` renders the simulated world.
Network-camera protocols that OpenCV can't open directly (Jieli CTP, Viidure) will get their
own backends once the dash cam probe (H11) says which one applies.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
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


class OpenCVSource:
    """USB webcam (`0`, `/dev/video2`), video file, or stream URL via cv2.VideoCapture."""

    def __init__(
        self,
        target: int | str,
        size: tuple[int, int] | None = None,
        fourcc: str | None = "MJPG",
        name: str | None = None,
    ) -> None:
        import cv2

        self.name = name or str(target)
        self.cap = cv2.VideoCapture(target)
        if not self.cap.isOpened():
            raise RuntimeError(f"cannot open camera source {target!r}")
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
