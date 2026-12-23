"""Classic + LE Bluetooth discovery via BlueZ's `bluetoothctl`.

`bleak` (used by ble_scan) only sees Bluetooth *Low Energy*. Many toys built on Bluetooth
audio chips (e.g. Jieli AC69xx, found in a sibling dog) are *classic* (BR/EDR) devices,
which only show up in an inquiry scan. BlueZ's default discovery does both, so we drive
`bluetoothctl` and then ask it for details (name, class, address type) of every device found.
"""

from __future__ import annotations

import re
import subprocess

ANSI = re.compile(r"\x1b\[[0-9;]*m")
NEW_DEVICE = re.compile(r"\[NEW\] Device ([0-9A-F:]{17}) ?(.*)")


def _run(args: list[str], timeout: float) -> str:
    proc = subprocess.run(
        ["bluetoothctl", *args], capture_output=True, text=True, timeout=timeout, check=False
    )
    return ANSI.sub("", proc.stdout)


def parse_new_devices(output: str) -> dict[str, str]:
    found = {}
    for line in ANSI.sub("", output).splitlines():
        m = NEW_DEVICE.search(line)
        if m:
            found[m.group(1)] = m.group(2).strip()
    return found


def parse_info(output: str) -> dict[str, object]:
    """Parse `bluetoothctl info <addr>` output into a dict (UUIDs collected into a list)."""
    info: dict[str, object] = {"UUIDs": []}
    for raw in ANSI.sub("", output).splitlines():
        line = raw.strip()
        if ":" not in line or line.startswith("Device "):
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key == "UUID":
            info["UUIDs"].append(value)  # type: ignore[union-attr]
        elif key and key not in info:
            info[key] = value
    return info


def discover(seconds: int = 25) -> list[dict[str, object]]:
    """Run a discovery and return details for every device it reported as new."""
    out = _run(["--timeout", str(seconds), "scan", "on"], timeout=seconds + 15)
    devices = []
    for address, label in parse_new_devices(out).items():
        info = parse_info(_run(["info", address], timeout=10))
        info["address"] = address
        info["label"] = label
        # BR/EDR (classic) devices have a Class of Device; LE-only ones usually don't.
        info["classic_likely"] = "Class" in info
        devices.append(info)
    return devices
