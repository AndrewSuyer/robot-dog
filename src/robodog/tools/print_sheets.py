"""Generate exact-scale printable PDFs: dog marker, floor markers, calibration checkerboard.

Print at **100% / "Actual size"** (not "Fit to page"). Every sheet has a 10 cm scale bar: measure
it after printing; if it isn't 10.0 cm, the printer scaled the page, and the size printed on the
sheet must be corrected in the configuration.
"""

from __future__ import annotations

from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

from robodog.sim.render import ARUCO_DICT

DPI = 300
LETTER = (2550, 3300)  # 8.5 x 11 in at 300 dpi
OUT_DIR = Path("docs/print")


def mm(x: float) -> int:
    return round(x / 25.4 * DPI)


def _font(size_px: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size_px)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


def _page(landscape: bool = False) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    size = (LETTER[1], LETTER[0]) if landscape else LETTER
    img = Image.new("L", size, 255)
    return img, ImageDraw.Draw(img)


def _scale_bar(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.rectangle([x, y, x + mm(100), y + mm(3)], fill=0)
    for i in range(11):
        draw.line([x + mm(10 * i), y + mm(3), x + mm(10 * i), y + mm(6)], fill=0, width=3)
    draw.text((x, y + mm(8)), "10 cm scale bar: must measure exactly 100 mm", font=_font(40))


def _marker(marker_id: int, side_mm: float) -> Image.Image:
    d = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    arr = cv2.aruco.generateImageMarker(d, marker_id, 600, borderBits=1)
    return Image.fromarray(arr).resize((mm(side_mm), mm(side_mm)), Image.NEAREST)


def _dashed_square(draw, x0, y0, x1, y1, dash: int | None = None) -> None:
    dash = dash or mm(4)
    for a, b in (
        ((x0, y0), (x1, y0)),
        ((x1, y0), (x1, y1)),
        ((x1, y1), (x0, y1)),
        ((x0, y1), (x0, y0)),
    ):
        n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / dash))
        for i in range(0, n, 2):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
            draw.line([p, q], fill=0, width=3)


def dog_marker_sheet(marker_id: int = 7, side_mm: float = 120, quiet_mm: float = 20) -> Image.Image:
    img, draw = _page()
    cx = LETTER[0] // 2
    top = mm(45)
    m = _marker(marker_id, side_mm)
    img.paste(m, (cx - m.width // 2, top))
    q = mm(quiet_mm)
    _dashed_square(draw, cx - m.width // 2 - q, top - q, cx + m.width // 2 + q, top + m.height + q)
    f = _font(55)
    draw.text((cx - mm(45), top - q - mm(12)), "^ this edge points to the dog's HEAD ^", font=f)
    y = top + m.height + q + mm(10)
    lines = [
        f"robodog: dog-back marker, ArUco DICT_4X4_50 id {marker_id}",
        f"black square {side_mm:.0f} mm; cut along the dashed line "
        f"({side_mm + 2 * quiet_mm:.0f} mm)",
        "Keep the white border. Stick it flat on the middle of the dog's back,",
        "centred, with the arrow edge towards the head. Then measure the height",
        "of the marker above the floor and write it down.",
    ]
    for i, line in enumerate(lines):
        draw.text((mm(25), y + i * mm(8)), line, font=f)
    _scale_bar(draw, mm(25), LETTER[1] - mm(28))
    return img


def floor_marker_sheet(marker_id: int, side_mm: float = 150, wall: bool = False) -> Image.Image:
    img, draw = _page()
    cx, cy = LETTER[0] // 2, mm(47) + mm(side_mm) // 2
    m = _marker(marker_id, side_mm)
    img.paste(m, (cx - m.width // 2, cy - m.height // 2))
    half = m.width // 2
    # tick marks on the centre lines, outside the white quiet zone, to help tape measuring
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x0, y0 = cx + sx * (half + mm(27)), cy + sy * (half + mm(27))
        x1, y1 = cx + sx * (half + mm(35)), cy + sy * (half + mm(35))
        draw.line([x0, y0, x1, y1], fill=0, width=5)
    f = _font(45)
    draw.text((cx + mm(8), mm(13)), "<- top edge" + ("" if wall else " (marker heading)"), font=f)
    y = cy + half + mm(41)
    lines = [
        f"robodog floor marker id {marker_id} (ArUco DICT_4X4_50), black square {side_mm:.0f} mm",
        "Lay flat on the floor. The 4 tick marks point at the marker's centre:",
        "measure the centre's position from two walls and note which way the arrow faces.",
    ]
    if wall:
        lines = [
            f"robodog WALL marker id {marker_id} (ArUco DICT_4X4_50), square {side_mm:.0f} mm",
            "Tape flat to a wall, top edge up, centre at the height of the camera on the dog.",
            "Measure: centre's distance along the wall from a corner, and its height.",
        ]
    for i, line in enumerate(lines):
        draw.text((mm(25), y + i * mm(7)), line, font=f)
    _scale_bar(draw, mm(25), LETTER[1] - mm(19))
    return img


def checkerboard_sheet(pattern: tuple[int, int] = (9, 6), square_mm: float = 20) -> Image.Image:
    img, draw = _page(landscape=True)
    cols, rows = pattern[0] + 1, pattern[1] + 1
    s = mm(square_mm)
    x0 = (img.width - cols * s) // 2
    y0 = mm(20)
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                draw.rectangle(
                    [x0 + c * s, y0 + r * s, x0 + (c + 1) * s - 1, y0 + (r + 1) * s - 1], fill=0
                )
    f = _font(50)
    draw.text(
        (mm(20), y0 + rows * s + mm(6)),
        f"robodog calibration checkerboard: {pattern[0]}x{pattern[1]} inner corners, "
        f"{square_mm:.0f} mm squares. Tape it flat to a board.",
        font=f,
    )
    _scale_bar(draw, mm(20), img.height - mm(30))
    return img


def write_all(out_dir: Path = OUT_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    p = out_dir / "dog-marker-id7-120mm.pdf"
    dog_marker_sheet().save(p, resolution=DPI)
    paths.append(p)
    pages = [floor_marker_sheet(i) for i in range(4)]
    p = out_dir / "floor-markers-id0-3-150mm.pdf"
    pages[0].save(p, resolution=DPI, save_all=True, append_images=pages[1:])
    paths.append(p)
    pages = [floor_marker_sheet(i, wall=True) for i in range(10, 15)]
    p = out_dir / "wall-markers-id10-14-150mm.pdf"
    pages[0].save(p, resolution=DPI, save_all=True, append_images=pages[1:])
    paths.append(p)
    p = out_dir / "checkerboard-9x6-20mm.pdf"
    checkerboard_sheet().save(p, resolution=DPI)
    paths.append(p)
    return paths
