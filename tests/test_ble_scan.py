import json

from robodog.tools import ble_scan


def _write(path, devices):
    path.write_text(json.dumps({"devices": devices}))
    return path


def _dev(addr, rssi):
    return {
        "address": addr,
        "name": None,
        "rssi_max": rssi,
        "count": 1,
        "manufacturer_data": {},
        "service_uuids": [],
        "service_data": {},
    }


def test_diff_finds_device_that_disappeared(tmp_path):
    on = _write(tmp_path / "on.json", [_dev("AA", -50), _dev("BB", -70), _dev("CC", -40)])
    off = _write(tmp_path / "off.json", [_dev("BB", -71)])
    only = ble_scan.diff_scans(ble_scan.load_scan(on), ble_scan.load_scan(off))
    assert [d["address"] for d in only] == ["CC", "AA"]  # strongest first
