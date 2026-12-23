"""`robodog x3-probe`: get one live preview clip from the Insta360 X3 over its Wi-Fi.

The owner runs this; Claude never does (it cuts the laptop's internet for ~30 s, and it
installs a third-party package, see tools/x3_preview.py). Steps:

1. Read-only Wi-Fi scan for the X3's hotspot ("X3 XXXXXX.OSC", per the `insta360` package
   README). **[Sibling]**
2. While the internet still works: prepare the helper's isolated environment (`--check`).
3. Join the hotspot (password 88888888 by default), record `--seconds` of preview with the
   helper, then leave the hotspot and reconnect to the previous network, even on errors.
4. Offline analysis: ffprobe the clip, save the first frame, and save a "front view" through
   both 360° layouts we might be getting (`robodog.camera.panorama`), so one look at the two
   images tells us which layout the X3 sends.

Everything lands in `data/x3/<timestamp>/`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from robodog.tools import wifi

HELPER = Path(__file__).resolve().parents[3] / "tools" / "x3_preview.py"
DEFAULT_PASSWORD = "88888888"  # Insta360 X3 default hotspot password (insta360 README) [Sibling]
_X3_SSID = re.compile(r"\bX3\b.*\.OSC$|\.OSC$", re.IGNORECASE)


def find_x3_networks(nets: list[dict]) -> list[dict]:
    """Hotspots that look like an Insta360 (ends in ".OSC"), X3 first, strongest first."""
    hits = [n for n in nets if _X3_SSID.search(n.get("SSID", ""))]
    return sorted(hits, key=lambda n: ("x3" not in n["SSID"].lower(), -int(n.get("SIGNAL", 0))))


def _helper(*args: str, timeout: float) -> subprocess.CompletedProcess:
    # Keep the dev-shell environment (LD_LIBRARY_PATH): the helper's OpenCV wheel needs it.
    return subprocess.run(
        ["uv", "run", "--script", str(HELPER), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=os.environ.copy(),
        check=False,
    )


def analyse(clip: Path, outdir: Path) -> dict:
    """Offline: frame size, first frame, and front views under both layout guesses."""
    import cv2

    from robodog.camera.panorama import Reframer, VirtualView

    info: dict = {}
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(clip)],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        info["ffprobe"] = json.loads(probe.stdout)["streams"]
    except (ValueError, KeyError):
        info["ffprobe_error"] = probe.stderr.strip()[-500:]
    first = outdir / "frame-first.jpg"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-frames:v", "1", str(first)],
        check=False,
    )
    img = cv2.imread(str(first))
    if img is None:
        info["frame"] = None
        return info
    info["frame"] = {"width": img.shape[1], "height": img.shape[0]}
    view = VirtualView(0, 0, 100, 800, 600)
    for layout in ("equirect", "dual_fisheye"):
        cv2.imwrite(str(outdir / f"front-if-{layout}.jpg"), Reframer(view, layout)(img))
    return info


def run(seconds: float = 10.0, password: str = DEFAULT_PASSWORD, ssid: str | None = None) -> int:
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    outdir = Path("data/x3") / stamp
    outdir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"stamp": stamp}

    if ssid is None:
        print("Scanning Wi-Fi (read-only) ...")
        found = find_x3_networks(wifi.scan())
        summary["found"] = found
        if not found:
            print(
                "No Insta360 hotspot found. On the X3: swipe down from the top of the screen and"
                " turn Wi-Fi on (or open the Insta360 phone app once), then run this again."
            )
            (outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
            return 1
        ssid = found[0]["SSID"]
    print(f"Camera hotspot: {ssid}")

    print("Preparing the helper (downloads a pinned package once; needs internet) ...")
    check = _helper("--check", timeout=600)
    summary["helper_check"] = (check.stdout + check.stderr)[-2000:]
    if check.returncode != 0:
        print("Helper could not be prepared:\n" + check.stderr[-1500:])
        (outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        return 1

    clip = outdir / "preview.h264"
    print(f"Joining {ssid}: the internet is off for about {seconds + 20:.0f} s ...")
    try:
        with wifi.camera_network(ssid, password, allow_offline=True) as camera_ip:
            summary["camera_ip"] = camera_ip
            rec = _helper("--seconds", str(seconds), "--out", str(clip), timeout=seconds + 60)
            summary["helper_returncode"] = rec.returncode
            summary["helper_log"] = (rec.stdout + rec.stderr)[-4000:]
    except (wifi.WifiError, subprocess.TimeoutExpired) as e:
        summary["error"] = str(e)
    print("Back on the normal network.")

    if clip.exists() and clip.stat().st_size:
        summary.update(analyse(clip, outdir))
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    ok = bool(summary.get("frame"))
    print(json.dumps({k: summary.get(k) for k in ("camera_ip", "helper_returncode", "frame")}))
    print(("SUCCESS: " if ok else "No video this time. ") + f"Results in {outdir}/")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run())
