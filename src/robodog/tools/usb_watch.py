"""Watch USB plug events and grab whatever a camera offers, the moment it offers it.

Why this exists: the owner's cameras never showed up over USB (H3/H12), and there's no way to
tell by eye whether a micro-USB cable carries data. Cheap action cams are also known to show up
as a webcam only after you pick "camera mode" on their screen, and to **drop out again unless
something keeps reading the video device** (Linux write-up, logbook 004). So this tool:

- polls `/sys/bus/usb/devices` every 0.1 s (no root) and reports every device that appears or
  disappears, with its vendor/product IDs, strings and interface classes, and for how long it
  stayed (a camera that appears for 2 s then vanishes is a clue in itself);
- for a **video** interface (UVC, class 0x0e): lists the formats (`v4l2-ctl`), then keeps
  reading frames continuously, saving snapshots and measuring the frame rate;
- for **mass storage** (class 0x08): reports the disk and its size. It never mounts or writes;
- for **vendor-specific** interfaces (class 0xff, e.g. a proprietary "PC camera" protocol):
  saves the full descriptor dump (`lsusb -v`) so it can be researched;
- saves everything under `data/usb-probes/<time>-<label>/`, plus the kernel log lines.
"""

from __future__ import annotations

import contextlib
import json
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from robodog.tools.proc import run

SYSFS_USB = Path("/sys/bus/usb/devices")
SYSFS_V4L = Path("/sys/class/video4linux")
SYSFS_BLOCK = Path("/sys/block")

CLASS_NAMES = {
    0x01: "audio",
    0x02: "cdc-comm",
    0x03: "hid",
    0x06: "still-image (PTP)",
    0x08: "mass-storage",
    0x09: "hub",
    0x0A: "cdc-data",
    0x0E: "video (UVC webcam)",
    0xE0: "wireless",
    0xEF: "misc",
    0xFE: "application-specific",
    0xFF: "vendor-specific",
}


def _read(p: Path) -> str | None:
    try:
        return p.read_text().strip()
    except OSError:
        return None


@dataclass
class Interface:
    name: str  # e.g. 3-1:1.0
    cls: int
    subclass: int
    protocol: int
    driver: str | None

    @property
    def kind(self) -> str:
        return CLASS_NAMES.get(self.cls, f"class 0x{self.cls:02x}")


@dataclass
class UsbDevice:
    busid: str  # e.g. 3-1
    vid: str
    pid: str
    manufacturer: str | None = None
    product: str | None = None
    serial: str | None = None
    speed_mbps: str | None = None
    interfaces: list[Interface] = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"{self.vid}:{self.pid}"

    def kinds(self) -> set[str]:
        return {i.kind for i in self.interfaces}

    def describe(self) -> str:
        name = " ".join(x for x in (self.manufacturer, self.product) if x) or "(no name)"
        ifs = ", ".join(sorted(self.kinds())) or "no interfaces yet"
        return f"{self.busid}  {self.id}  {name}  [{ifs}]  {self.speed_mbps or '?'} Mb/s"


def read_device(path: Path) -> UsbDevice | None:
    vid, pid = _read(path / "idVendor"), _read(path / "idProduct")
    if not vid or not pid:
        return None
    dev = UsbDevice(
        busid=path.name,
        vid=vid,
        pid=pid,
        manufacturer=_read(path / "manufacturer"),
        product=_read(path / "product"),
        serial=_read(path / "serial"),
        speed_mbps=_read(path / "speed"),
    )
    for ifp in sorted(path.parent.glob(f"{path.name}:*")):
        cls = _read(ifp / "bInterfaceClass")
        if cls is None:
            continue
        drv = ifp / "driver"
        dev.interfaces.append(
            Interface(
                name=ifp.name,
                cls=int(cls, 16),
                subclass=int(_read(ifp / "bInterfaceSubClass") or "0", 16),
                protocol=int(_read(ifp / "bInterfaceProtocol") or "0", 16),
                driver=drv.resolve().name if drv.exists() else None,
            )
        )
    return dev


def snapshot(root: Path = SYSFS_USB) -> dict[str, UsbDevice]:
    """All real devices (not root hubs, not interfaces), keyed by bus id."""
    out = {}
    for p in root.iterdir() if root.exists() else []:
        if ":" in p.name or p.name.startswith("usb"):
            continue
        d = read_device(p)
        if d is not None:
            out[d.busid] = d
    return out


def nodes_for(busid: str, cls_root: Path, pattern: str) -> list[str]:
    """Device nodes (video*/sd*) whose sysfs path passes through this USB device."""
    found = []
    for p in sorted(cls_root.glob(pattern)) if cls_root.exists() else []:
        with contextlib.suppress(OSError):
            resolved = str((p / "device").resolve()) + "/"
            if f"/{busid}/" in resolved or f"/{busid}:" in resolved:
                found.append(p.name)
    return found


def capture_nodes(video_nodes: list[str]) -> list[str]:
    """Of a device's /dev/video* nodes, the ones that can capture (UVC also makes metadata
    nodes that can't)."""
    good = []
    for n in video_nodes:
        out = run(["v4l2-ctl", "-d", f"/dev/{n}", "--all"], timeout=10).stdout
        if "Video Capture" in out and "Metadata Capture" not in out.split("Device Caps")[-1]:
            good.append(n)
    return good or video_nodes[:1]


class FrameKeeper(threading.Thread):
    """Keeps reading a video node (so the camera stays in webcam mode), saves snapshots."""

    def __init__(self, node: str, out_dir: Path, snapshot_every: float = 5.0) -> None:
        super().__init__(daemon=True)
        self.node = node
        self.out_dir = out_dir
        self.snapshot_every = snapshot_every
        self.frames = 0
        self.size: tuple[int, int] | None = None
        self.fourcc: str | None = None
        self.error: str | None = None
        self.started_at = time.monotonic()
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    @property
    def fps(self) -> float:
        dt = time.monotonic() - self.started_at
        return self.frames / dt if dt > 0 else 0.0

    def run(self) -> None:
        import cv2

        if "/" in self.node:  # a file (tests, replays)
            cap = cv2.VideoCapture(self.node)
        else:
            cap = cv2.VideoCapture(f"/dev/{self.node}", cv2.CAP_V4L2)
        if not cap.isOpened():
            self.error = "could not open"
            return
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        last_snap = 0.0
        fails = 0
        try:
            while not self._stop.is_set():
                ok, img = cap.read()
                if not ok:
                    fails += 1
                    if fails > 50:
                        self.error = "stopped delivering frames"
                        return
                    time.sleep(0.02)
                    continue
                fails = 0
                self.frames += 1
                if self.size is None:
                    self.size = (img.shape[1], img.shape[0])
                    code = int(cap.get(cv2.CAP_PROP_FOURCC))
                    self.fourcc = "".join(chr((code >> 8 * i) & 0xFF) for i in range(4))
                now = time.monotonic()
                if now - last_snap >= self.snapshot_every:
                    last_snap = now
                    name = Path(self.node).name
                    cv2.imwrite(str(self.out_dir / f"{name}-{self.frames:06d}.jpg"), img)
        finally:
            cap.release()


class UsbWatcher:
    def __init__(self, out_dir: Path, poll: float = 0.1) -> None:
        self.out_dir = out_dir
        self.poll = poll
        out_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = out_dir / "events.jsonl"
        self.known = snapshot()
        self.appeared_at: dict[str, float] = {}
        self.keepers: dict[str, FrameKeeper] = {}
        self.events = 0

    def log(self, kind: str, **data) -> None:
        self.events += 1
        rec = {"utc": datetime.now(UTC).isoformat(), "event": kind, **data}
        with self.log_path.open("a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    def _kernel_lines(self) -> list[str]:
        out = run(["journalctl", "-k", "--since", "-15s", "--no-pager", "-o", "short"], 10)
        return [ln for ln in out.stdout.splitlines() if "usb" in ln.lower() or "uvc" in ln]

    def on_added(self, d: UsbDevice) -> None:
        self.appeared_at[d.busid] = time.monotonic()
        print(f"\a\n+++ NEW USB DEVICE: {d.describe()}")
        self.log("added", device=asdict(d))
        time.sleep(1.0)  # let drivers bind and device nodes appear
        d = read_device(SYSFS_USB / d.busid) or d
        for i in d.interfaces:
            print(f"      interface {i.name}: {i.kind} (driver: {i.driver or 'none'})")
        descr = run(["lsusb", "-v", "-d", d.id], timeout=20).stdout
        (self.out_dir / f"lsusb-{d.vid}-{d.pid}.txt").write_text(descr)
        kernel = self._kernel_lines()
        self.log("details", busid=d.busid, device=asdict(d), kernel=kernel)
        for line in kernel[-6:]:
            print(f"      kernel: {line}")
        if any(i.cls == 0x0E for i in d.interfaces):
            self._start_video(d)
        if any(i.cls == 0x08 for i in d.interfaces):
            self._report_storage(d)
        if any(i.cls == 0xFF for i in d.interfaces):
            print("      vendor-specific interface: descriptors saved for research.")
        if not d.interfaces:
            print("      (no interfaces: the device may still be choosing a mode)")

    def _start_video(self, d: UsbDevice) -> None:
        nodes = nodes_for(d.busid, SYSFS_V4L, "video*")
        print(f"      WEBCAM MODE! video nodes: {nodes}")
        for n in nodes:
            fmts = run(["v4l2-ctl", "-d", f"/dev/{n}", "--list-formats-ext"], timeout=10).stdout
            (self.out_dir / f"{n}-formats.txt").write_text(fmts)
        for n in capture_nodes(nodes):
            k = FrameKeeper(n, self.out_dir)
            k.start()
            self.keepers[n] = k
            print(f"      reading /dev/{n} continuously (keeps the camera in webcam mode)")
            self.log("video", busid=d.busid, node=n)

    def _report_storage(self, d: UsbDevice) -> None:
        time.sleep(1.5)
        disks = nodes_for(d.busid, SYSFS_BLOCK, "sd*")
        for disk in disks:
            sectors = _read(SYSFS_BLOCK / disk / "size") or "0"
            gb = int(sectors) * 512 / 1e9
            print(f"      MASS STORAGE: /dev/{disk}, {gb:.2f} GB (not mounted, not touched)")
            self.log("storage", busid=d.busid, disk=disk, gb=round(gb, 3))
        if not disks:
            print("      mass-storage interface but no disk yet (no memory card inside?)")
            self.log("storage", busid=d.busid, disk=None)

    def on_removed(self, d: UsbDevice) -> None:
        stayed = time.monotonic() - self.appeared_at.pop(d.busid, time.monotonic())
        print(f"\n--- REMOVED: {d.describe()} (was present {stayed:.1f} s)")
        self.log("removed", busid=d.busid, id=d.id, seconds=round(stayed, 2))
        for node, k in list(self.keepers.items()):
            if k.error or not k.is_alive():
                self._report_keeper(node, k)
                del self.keepers[node]

    def _report_keeper(self, node: str, k: FrameKeeper) -> None:
        msg = (
            f"/dev/{node}: {k.frames} frames, {k.fps:.1f} fps, size {k.size}, "
            f"format {k.fourcc}, error {k.error}"
        )
        print(f"      {msg}")
        self.log(
            "video-summary",
            node=node,
            frames=k.frames,
            fps=round(k.fps, 2),
            size=k.size,
            fourcc=k.fourcc,
            error=k.error,
        )

    def step(self) -> None:
        now = snapshot()
        for busid in now.keys() - self.known.keys():
            self.on_added(now[busid])
        for busid in self.known.keys() - now.keys():
            self.on_removed(self.known[busid])
        self.known = now

    def status_line(self) -> str:
        parts = [f"{n}: {k.frames} frames {k.fps:.1f} fps" for n, k in self.keepers.items()]
        return "  |  ".join(parts)

    def run(self) -> None:
        print(
            "Watching USB. Plug in the camera now (and switch it on / pick a mode on its "
            "screen).\nType a note + Enter any time. Ctrl-C to finish."
        )
        import select
        import sys

        last_status = 0.0
        hinted = False
        start = time.monotonic()
        try:
            while True:
                self.step()
                if select.select([sys.stdin], [], [], 0)[0]:
                    note = sys.stdin.readline().strip()
                    if note:
                        self.log("note", text=note)
                        print(f"(noted: {note})")
                if self.keepers and time.monotonic() - last_status > 2:
                    last_status = time.monotonic()
                    print(f"\r{self.status_line()}", end="", flush=True)
                if not hinted and self.events == 0 and time.monotonic() - start > 45:
                    hinted = True
                    print(
                        "\nNothing has appeared in 45 s. If the camera is plugged in and "
                        "charging, the cable may be charge-only, or the camera may need a "
                        "memory card or a menu choice. See docs/hardware-questions.md."
                    )
                time.sleep(self.poll)
        except KeyboardInterrupt:
            pass
        finally:
            for node, k in self.keepers.items():
                k.stop()
                k.join(timeout=2)
                self._report_keeper(node, k)
            print(f"\nsaved to {self.out_dir}")
