"""Insta360 X3 probe: hotspot recognition and the offline analysis of a recorded clip."""

import shutil
import subprocess

import pytest

from robodog.tools import wifi
from robodog.tools.x3_probe import analyse, find_x3_networks


def test_find_x3_networks_prefers_x3_and_strong_signal():
    nets = [
        {"SSID": "HomeWifi", "SIGNAL": 90},
        {"SSID": "ONE RS 1A2B3C.OSC", "SIGNAL": 80},
        {"SSID": "X3 4F5E6D.OSC", "SIGNAL": 40},
        {"SSID": "X3 999999.OSC", "SIGNAL": 70},
    ]
    assert [n["SSID"] for n in find_x3_networks(nets)] == [
        "X3 999999.OSC",
        "X3 4F5E6D.OSC",
        "ONE RS 1A2B3C.OSC",
    ]


def test_camera_network_refuses_without_uplink_unless_allowed(monkeypatch):
    devs = [wifi.Device("wlan0", "wifi", "connected", "Home")]
    monkeypatch.setattr(wifi, "devices", lambda: devs)
    with pytest.raises(wifi.WifiError), wifi.camera_network("X3 1.OSC", "88888888"):
        pass


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_analyse_synthetic_preview_clip(tmp_path):
    clip = tmp_path / "preview.h264"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1440x720:rate=30",
         "-t", "1", "-c:v", "libx264", "-f", "h264", str(clip)],
        check=True,
    )  # fmt: skip
    info = analyse(clip, tmp_path)
    assert info["frame"] == {"width": 1440, "height": 720}
    assert (tmp_path / "front-if-equirect.jpg").exists()
    assert (tmp_path / "front-if-dual_fisheye.jpg").exists()
