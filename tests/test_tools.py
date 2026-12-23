"""Unit tests for the reverse-engineering tools' parsing logic (no hardware, no network)."""

import json

from robodog.tools import ble_scan, bt_discover, cam_probe, wifi

BLUETOOTHCTL_SCAN = """SetDiscoveryFilter success
Discovery started
[\x1b[0;93mCHG\x1b[0m] Controller B0:DC:EF:2E:E9:46 Discovering: yes
[\x1b[0;92mNEW\x1b[0m] Device 4A:5F:B8:64:3D:38 4A-5F-B8-64-3D-38
[\x1b[0;92mNEW\x1b[0m] Device 11:22:33:44:55:66 FENGMA-DOG
"""

BLUETOOTHCTL_INFO = """Device 11:22:33:44:55:66 (public)
\tName: FENGMA-DOG
\tAlias: FENGMA-DOG
\tClass: 0x00240404 (2360324)
\tPaired: no
\tUUID: Serial Port               (00001101-0000-1000-8000-00805f9b34fb)
\tUUID: Audio Sink                (0000110b-0000-1000-8000-00805f9b34fb)
"""


def test_parse_new_devices_strips_colour_codes():
    found = bt_discover.parse_new_devices(BLUETOOTHCTL_SCAN)
    assert found == {"4A:5F:B8:64:3D:38": "4A-5F-B8-64-3D-38", "11:22:33:44:55:66": "FENGMA-DOG"}


def test_parse_info_collects_uuids_and_class():
    info = bt_discover.parse_info(BLUETOOTHCTL_INFO)
    assert info["Name"] == "FENGMA-DOG"
    assert info["Class"].startswith("0x00240404")
    assert len(info["UUIDs"]) == 2


def test_payload_changes_keeps_only_new_payloads(tmp_path):
    lines = [
        {"t": 0.0, "address": "A", "rssi": -50, "name": None, "mfr": {"1100": "07aa"},
         "uuids": [], "sdata": {}},
        {"t": 0.1, "address": "A", "rssi": -51, "name": None, "mfr": {"1100": "07aa"},
         "uuids": [], "sdata": {}},
        {"t": 0.2, "marker": "forward"},
        {"t": 0.3, "address": "A", "rssi": -50, "name": None, "mfr": {"1100": "07bb"},
         "uuids": [], "sdata": {}},
        {"t": 0.4, "address": "B", "rssi": -70, "name": None, "mfr": {}, "uuids": [],
         "sdata": {}},
    ]  # fmt: skip
    path = tmp_path / "rec.jsonl"
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    events, marks = ble_scan.load_record(path)
    assert [m["marker"] for m in marks] == ["forward"]
    changes = ble_scan.payload_changes(events)
    assert [(e["address"], e["t"]) for e in changes] == [("A", 0.0), ("A", 0.3), ("B", 0.4)]
    assert len(ble_scan.payload_changes(events, address="A")) == 2


def test_ctp_message_layout():
    msg = cam_probe.ctp_message("APP_ACCESS", "PUT", {"type": "0", "ver": "25"})
    assert msg[:4] == b"CTP:"
    tlen = int.from_bytes(msg[4:6], "little")
    assert msg[6 : 6 + tlen] == b"APP_ACCESS"
    jlen = int.from_bytes(msg[6 + tlen : 10 + tlen], "little")
    body = json.loads(msg[10 + tlen :])
    assert len(msg) == 10 + tlen + jlen
    assert body == {"errno": 0, "op": "PUT", "param": {"type": "0", "ver": "25"}}


def test_classify_families():
    viidure = {
        "open_ports": [80, 5000],
        "viidure": {"/app/getdeviceattr": {"status": 200, "body": {"result": 0}}},
        "other": {},
    }
    assert cam_probe.classify(viidure) == ["viidure-app-api"]
    assert cam_probe.classify({"open_ports": [3333, 8080], "other": {}}) == ["jieli-ctp"]
    assert cam_probe.classify({"open_ports": [8080, 8081], "other": {}}) == ["generalplus-gpsocket"]
    assert cam_probe.classify({"open_ports": [], "other": {}}) == ["unknown"]


def test_gpsocket_status_request_is_group0_cmd1():
    # Must never be (0, 3), which is power-off in the vendor's code.
    assert cam_probe.GPSOCKET_STATUS[8:] == bytes([0x01, 0x00, 0x00, 0x01])


def test_nmcli_device_parsing_and_routers():
    terse = (
        "wlp170s0:wifi:connected:Home\\:5G\n"
        "enp0s1:ethernet:connected:Wired 1\n"
        "lo:loopback:connected (externally):lo\n"
    )
    devs = wifi.parse_devices(terse)
    assert devs[0].connection == "Home:5G"
    assert devs[1].type == "ethernet"
    assert wifi.parse_routers("DHCP4.OPTION[5]:  routers = 192.168.169.1\n") == "192.168.169.1"
    assert wifi.parse_routers("nothing") is None


def test_wifi_scan_parsing_and_diff():
    from robodog.tools import wifi

    out = (
        "home:AA\\:BB\\:CC\\:DD\\:EE\\:01:6:2437 MHz:74:WPA2\n"
        "XC201:11\\:22\\:33\\:44\\:55\\:66:1:2412 MHz:80:WPA2\n"
        ":AA\\:BB\\:CC\\:DD\\:EE\\:02:11:2462 MHz:35:WEP\n"
    )
    nets = wifi.parse_scan(out)
    assert [n["SSID"] for n in nets] == ["home", "XC201", ""]
    assert nets[1]["BSSID"] == "11:22:33:44:55:66" and nets[1]["SIGNAL"] == 80
    new = wifi.diff_scans(nets[:1], nets)
    assert {n["SSID"] for n in new} == {"XC201", ""}


def test_system_env_strips_loader_path(monkeypatch):
    from robodog.tools.proc import system_env

    monkeypatch.setenv("LD_LIBRARY_PATH", "/nix/store/x/lib")
    env = system_env({"A": "1"})
    assert "LD_LIBRARY_PATH" not in env and env["A"] == "1"
