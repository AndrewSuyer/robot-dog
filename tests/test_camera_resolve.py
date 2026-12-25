"""Picking the right /dev/videoN (owner's H27: /dev/video1 was the X3's metadata node)."""

from pathlib import Path

import pytest

from robodog.camera.source import resolve_camera, video_nodes


def fake_sysfs(tmp: Path) -> Path:
    """sysfs as the X3 in webcam mode makes it: two nodes on one USB device, plus a laptop cam."""
    root = tmp / "video4linux"
    for usb, vendor, nodes in (
        ("3-4", "2e1a", [("video2", "Insta360 X3", 0), ("video3", "Insta360 X3", 1)]),
        ("3-9", "0c45", [("video0", "Integrated Camera", 0), ("video1", "Integrated Camera", 1)]),
    ):
        dev = tmp / "usb" / usb
        (dev / f"{usb}:1.0").mkdir(parents=True)
        (dev / "idVendor").write_text(vendor + "\n")
        for name, label, index in nodes:
            d = root / name
            d.mkdir(parents=True)
            (d / "name").write_text(label + "\n")
            (d / "index").write_text(f"{index}\n")
            (d / "device").symlink_to(dev / f"{usb}:1.0")
    return root


def test_x3_alias_finds_its_picture_node(tmp_path):
    root = fake_sysfs(tmp_path)
    assert [n.path for n in video_nodes(root)][:2] == ["/dev/video0", "/dev/video1"]
    assert resolve_camera("x3", root) == "/dev/video2"
    assert resolve_camera("auto", root) == "/dev/video0"


def test_metadata_node_is_swapped_for_its_sibling(tmp_path, capsys):
    root = fake_sysfs(tmp_path)
    assert resolve_camera("/dev/video3", root) == "/dev/video2"
    assert "metadata" in capsys.readouterr().out
    assert resolve_camera(1, root) == "/dev/video0"
    assert resolve_camera("/dev/video2", root) == "/dev/video2"
    assert resolve_camera("rtsp://cam/live", root) == "rtsp://cam/live"


def test_x3_missing_gives_plain_advice(tmp_path):
    with pytest.raises(RuntimeError, match="Webcam"):
        resolve_camera("x3", tmp_path / "none")
