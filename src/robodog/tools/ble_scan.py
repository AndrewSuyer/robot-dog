"""Bluetooth LE reconnaissance: record advertisements, diff two scans, dump a device's GATT table.

Typical use to find the dog (docs/hardware-questions.md, task H1):

    robodog ble-scan --seconds 20 --label dog-on     # dog switched on
    robodog ble-scan --seconds 20 --label dog-off    # dog switched off
    robodog ble-diff data/ble-scans/*dog-on.json data/ble-scans/*dog-off.json
    robodog ble-inspect <ADDRESS>                    # GATT services/characteristics

Scans are saved as JSON under data/ble-scans/ so they become part of the project record.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

SCAN_DIR = Path("data/ble-scans")


@dataclass
class SeenDevice:
    address: str
    name: str | None = None
    rssi_max: int = -999
    count: int = 0
    manufacturer_data: dict[str, str] = field(default_factory=dict)  # company id hex -> data hex
    service_uuids: list[str] = field(default_factory=list)
    service_data: dict[str, str] = field(default_factory=dict)
    tx_power: int | None = None
    first_seen: float = 0.0
    last_seen: float = 0.0


async def scan(seconds: float, passive: bool = False) -> dict[str, SeenDevice]:
    from bleak import BleakScanner  # imported lazily so the rest of the package works without BLE

    seen: dict[str, SeenDevice] = {}
    t0 = time.monotonic()

    def on_adv(device, adv) -> None:
        now = time.monotonic() - t0
        d = seen.setdefault(device.address, SeenDevice(address=device.address, first_seen=now))
        d.count += 1
        d.last_seen = now
        d.rssi_max = max(d.rssi_max, adv.rssi)
        d.name = adv.local_name or device.name or d.name
        d.tx_power = adv.tx_power if adv.tx_power is not None else d.tx_power
        for cid, data in adv.manufacturer_data.items():
            d.manufacturer_data[f"{cid:04x}"] = data.hex()
        for uuid in adv.service_uuids:
            if uuid not in d.service_uuids:
                d.service_uuids.append(uuid)
        for uuid, data in adv.service_data.items():
            d.service_data[uuid] = data.hex()

    async with BleakScanner(on_adv, scanning_mode="passive" if passive else "active"):
        await asyncio.sleep(seconds)
    return seen


def save_scan(seen: dict[str, SeenDevice], label: str, seconds: float) -> Path:
    SCAN_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = SCAN_DIR / f"{stamp}-{label}.json"
    payload = {
        "label": label,
        "utc": stamp,
        "seconds": seconds,
        "devices": [asdict(d) for d in sorted(seen.values(), key=lambda d: -d.rssi_max)],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return path


def load_scan(path: Path) -> dict[str, dict]:
    return {d["address"]: d for d in json.loads(Path(path).read_text())["devices"]}


def diff_scans(with_target: dict[str, dict], without_target: dict[str, dict]) -> list[dict]:
    """Devices present in the first scan but absent from the second, strongest signal first."""
    only = [d for addr, d in with_target.items() if addr not in without_target]
    return sorted(only, key=lambda d: -d["rssi_max"])


def format_device(d: dict | SeenDevice) -> str:
    if isinstance(d, SeenDevice):
        d = asdict(d)
    parts = [f"{d['address']}  rssi={d['rssi_max']:>4}  n={d['count']:<4} name={d['name']!r}"]
    if d["manufacturer_data"]:
        parts.append(f"    mfr: {d['manufacturer_data']}")
    if d["service_uuids"]:
        parts.append(f"    services: {d['service_uuids']}")
    if d["service_data"]:
        parts.append(f"    service data: {d['service_data']}")
    return "\n".join(parts)


async def inspect(address: str, timeout: float = 20.0) -> dict:
    """Connect and enumerate every service, characteristic and descriptor; read what is readable."""
    from bleak import BleakClient

    out: dict = {"address": address, "services": []}
    async with BleakClient(address, timeout=timeout) as client:
        for service in client.services:
            s = {"uuid": service.uuid, "description": service.description, "chars": []}
            for char in service.characteristics:
                c = {
                    "uuid": char.uuid,
                    "handle": char.handle,
                    "properties": list(char.properties),
                    "description": char.description,
                    "descriptors": [desc.uuid for desc in char.descriptors],
                }
                if "read" in char.properties:
                    try:
                        c["value"] = (await client.read_gatt_char(char)).hex()
                    except Exception as e:  # report, don't abort the dump
                        c["read_error"] = repr(e)
                s["chars"].append(c)
            out["services"].append(s)
    return out


def _raw_ad(adv) -> dict[str, str]:
    """BlueZ's `AdvertisingData` (AD types it doesn't parse itself), if present: type -> hex."""
    try:
        props = adv.platform_data[1]
        raw = props.get("AdvertisingData", {})
        return {f"{int(k):02x}": bytes(v).hex() for k, v in raw.items()}
    except Exception:
        return {}


async def record(seconds: float, out_path: Path, markers: bool = True) -> int:
    """Log *every* advertisement event (not just one summary per device) as JSON lines.

    Used while a phone app talks to the dog: if the dog uses a broadcast protocol (dossier
    §6.2), the phone's commands are themselves advertisements and land in this log. If
    `markers` is set, each line typed on stdin (e.g. "pressed forward") is logged too, so
    packets can be matched to button presses afterwards.
    """
    import sys

    from bleak import BleakScanner

    out_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    n = 0
    with out_path.open("w") as f:

        def write(obj: dict) -> None:
            f.write(json.dumps(obj) + "\n")
            f.flush()

        def on_adv(device, adv) -> None:
            nonlocal n
            n += 1
            write(
                {
                    "t": round(time.monotonic() - t0, 4),
                    "address": device.address,
                    "rssi": adv.rssi,
                    "name": adv.local_name,
                    "mfr": {f"{k:04x}": v.hex() for k, v in adv.manufacturer_data.items()},
                    "uuids": list(adv.service_uuids),
                    "sdata": {k: v.hex() for k, v in adv.service_data.items()},
                    "raw": _raw_ad(adv),
                }
            )

        loop = asyncio.get_running_loop()

        async def read_markers() -> None:
            while True:
                line = await loop.run_in_executor(None, sys.stdin.readline)
                if not line:
                    return
                text = line.strip() or "(enter)"
                write({"t": round(time.monotonic() - t0, 4), "marker": text})
                print(f"  marker @ {time.monotonic() - t0:6.1f}s: {text}")

        async with BleakScanner(on_adv):
            task = asyncio.create_task(read_markers()) if markers else None
            await asyncio.sleep(seconds)
            if task:
                task.cancel()
    return n


def load_record(path: Path) -> tuple[list[dict], list[dict]]:
    """Split a ble-record JSONL file into (advertisement events, markers)."""
    events, marks = [], []
    for line in Path(path).read_text().splitlines():
        obj = json.loads(line)
        (marks if "marker" in obj else events).append(obj)
    return events, marks


def payload_changes(events: list[dict], address: str | None = None) -> list[dict]:
    """Events where a device's manufacturer/service data differs from its previous event.

    Broadcast-style protocols encode each command as a new advertisement payload, so the
    changes, not the repeats, are what matter.
    """
    last: dict[str, tuple] = {}
    out = []
    for e in events:
        if address and e["address"] != address:
            continue
        key = (json.dumps(e["mfr"], sort_keys=True), json.dumps(e["sdata"], sort_keys=True))
        if last.get(e["address"]) != key:
            out.append(e)
            last[e["address"]] = key
    return out
