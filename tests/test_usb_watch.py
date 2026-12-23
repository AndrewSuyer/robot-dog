"""USB watcher: sysfs parsing against a fake /sys tree."""

from pathlib import Path

from robodog.tools import usb_watch as uw


def _dev(root: Path, busid: str, vid: str, pid: str, product: str, ifaces: list[tuple[int, str]]):
    d = root / busid
    d.mkdir(parents=True)
    (d / "idVendor").write_text(vid + "\n")
    (d / "idProduct").write_text(pid + "\n")
    (d / "product").write_text(product + "\n")
    (d / "speed").write_text("480\n")
    for n, (cls, drv) in enumerate(ifaces):
        i = root / f"{busid}:1.{n}"
        i.mkdir()
        (i / "bInterfaceClass").write_text(f"{cls:02x}\n")
        (i / "bInterfaceSubClass").write_text("01\n")
        (i / "bInterfaceProtocol").write_text("00\n")
        target = root.parent / "drivers" / drv
        target.mkdir(parents=True, exist_ok=True)
        (i / "driver").symlink_to(target)


def test_snapshot_classifies_camera_modes(tmp_path):
    root = tmp_path / "devices"
    _dev(root, "3-1", "1f3a", "100e", "Action Cam", [(0x0E, "uvcvideo"), (0x0E, "uvcvideo")])
    _dev(root, "3-2", "abcd", "0001", "DVR", [(0x08, "usb-storage")])
    _dev(root, "3-4", "1234", "5678", "Odd", [(0xFF, "none")])
    (root / "usb3").mkdir()  # root hub: ignored
    snap = uw.snapshot(root)
    assert set(snap) == {"3-1", "3-2", "3-4"}
    cam = snap["3-1"]
    assert cam.id == "1f3a:100e" and cam.kinds() == {"video (UVC webcam)"}
    assert cam.interfaces[0].driver == "uvcvideo"
    assert snap["3-2"].kinds() == {"mass-storage"}
    assert snap["3-4"].kinds() == {"vendor-specific"}
    assert "Action Cam" in cam.describe()


def test_nodes_for_matches_device_path(tmp_path):
    v4l = tmp_path / "video4linux"
    real = tmp_path / "pci" / "usb3" / "3-1" / "3-1:1.0" / "video4linux" / "video2"
    real.mkdir(parents=True)
    (v4l / "video2").mkdir(parents=True)
    (v4l / "video2" / "device").symlink_to(real.parent.parent)
    other = tmp_path / "pci" / "usb3" / "3-10" / "3-10:1.0"
    other.mkdir(parents=True)
    (v4l / "video0").mkdir()
    (v4l / "video0" / "device").symlink_to(other)
    assert uw.nodes_for("3-1", v4l, "video*") == ["video2"]
    assert uw.nodes_for("3-10", v4l, "video*") == ["video0"]


def test_frame_keeper_reads_and_snapshots(tmp_path):
    import cv2
    import numpy as np

    video = tmp_path / "clip.avi"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter.fourcc(*"MJPG"), 30, (320, 240))
    for i in range(40):
        w.write(np.full((240, 320, 3), i * 5, np.uint8))
    w.release()
    k = uw.FrameKeeper(str(video), tmp_path, snapshot_every=0.0)
    k.run()  # synchronous: ends when the file runs out
    assert k.frames == 40 and k.size == (320, 240)
    assert k.error == "stopped delivering frames"
    assert len(list(tmp_path.glob("clip.avi-*.jpg"))) == 40
