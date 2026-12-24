"""Draw the phone app's icons (a paw print) next to the page.

Run: `python -m robodog.web.make_icons`.

Drawn in code rather than downloaded, so the repository holds no third-party artwork.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import cv2
import numpy as np

BG = (26, 22, 20)  # BGR of #14161a
PAW = (58, 122, 224)  # BGR of #e07a3a


def paw_icon(size: int) -> np.ndarray:
    s = 4  # draw 4x larger, then shrink: smooth edges
    n = size * s
    img = np.full((n, n, 3), BG, np.uint8)
    c = n / 2

    def ellipse(x: float, y: float, rx: float, ry: float, angle: float) -> None:
        cv2.ellipse(img, (int(c + x * n), int(c + y * n)), (int(rx * n), int(ry * n)), angle,
                    0, 360, PAW, -1, cv2.LINE_AA)  # fmt: skip

    ellipse(0.0, 0.12, 0.17, 0.14, 0)  # pad
    for x, y, a in ((-0.2, -0.08, -20), (-0.075, -0.19, -5), (0.075, -0.19, 5), (0.2, -0.08, 20)):
        ellipse(x, y, 0.065, 0.085, a)  # toes
    return cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)


def main() -> None:
    folder = Path(str(resources.files("robodog.web").joinpath("static")))
    for size in (192, 512):
        cv2.imwrite(str(folder / f"icon-{size}.png"), paw_icon(size))
        print(folder / f"icon-{size}.png")


if __name__ == "__main__":
    main()
