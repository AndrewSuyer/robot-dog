# /// script
# requires-python = ">=3.10"
# dependencies = ["insta360==0.1.26"]
# ///
"""Record the Insta360 X3's live Wi-Fi preview to a file (helper for `robodog x3-probe`).

Why a separate script: the third-party `insta360` package (GPL-3.0, reverse-engineered from
the Insta360 Android app; https://pypi.org/project/insta360/) pins `opencv-python<5`, which
clashes with this project's OpenCV 5. `uv run --script` gives it its own isolated environment
with the exact version pinned above, so the main project stays untouched.

Usage notes:
- It is written against the package's README only. **[Unverified]** It has never run against
  a camera, and Claude was not allowed to run the package. The owner's run (H28) is the test.
- The laptop must already be on the camera's Wi-Fi (SSID "X3 XXXXXX.OSC", default password
  88888888, camera at 192.168.42.1, TCP port 6666). `robodog x3-probe` handles that.
- Read-only towards the camera's storage: it starts and stops the *preview* only. It never
  records, deletes, formats or updates firmware.

    uv run --script tools/x3_preview.py --check            # just install/import (needs internet)
    uv run --script tools/x3_preview.py --seconds 10 --out data/x3/preview.h264
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="only verify the package imports")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--out", type=Path, default=Path("preview.h264"))
    args = ap.parse_args()

    from insta360.rtmp import Client  # README: "from insta360.rtmp import Client"

    if args.check:
        print("insta360 package OK")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    stats = {"chunks": 0, "bytes": 0, "first_chunk_s": None}
    t0 = time.monotonic()
    out = args.out.open("wb")

    client = Client()  # README: defaults to the camera's address on its own Wi-Fi

    @client.on_video_stream(wait=True)  # README: called with each piece of video data
    async def on_video(data, **kwargs):
        if stats["first_chunk_s"] is None:
            stats["first_chunk_s"] = round(time.monotonic() - t0, 2)
        stats["chunks"] += 1
        stats["bytes"] += len(data)
        out.write(data)

    try:
        client.open()
        print("connected; starting preview", flush=True)
        client.start_preview_stream()
        time.sleep(args.seconds)
        client.stop_preview_stream()
        time.sleep(0.5)
    finally:
        try:
            client.close()
        finally:
            out.close()
    stats["seconds"] = args.seconds
    print(json.dumps(stats))
    args.out.with_suffix(".json").write_text(json.dumps(stats, indent=2) + "\n")
    return 0 if stats["bytes"] else 1


if __name__ == "__main__":
    sys.exit(main())
