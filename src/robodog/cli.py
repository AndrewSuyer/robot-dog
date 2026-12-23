"""`robodog` command-line entry point. Run `uv run robodog --help`."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


def _cmd_ble_scan(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    seen = asyncio.run(ble_scan.scan(args.seconds, passive=args.passive))
    for d in sorted(seen.values(), key=lambda d: -d.rssi_max):
        print(ble_scan.format_device(d))
    path = ble_scan.save_scan(seen, args.label, args.seconds)
    print(f"\n{len(seen)} devices; saved to {path}")
    return 0


def _cmd_ble_diff(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    only = ble_scan.diff_scans(ble_scan.load_scan(args.on), ble_scan.load_scan(args.off))
    print(f"{len(only)} device(s) seen in {args.on} but not in {args.off}:")
    for d in only:
        print(ble_scan.format_device(d))
    return 0


def _cmd_ble_inspect(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    result = asyncio.run(ble_scan.inspect(args.address))
    text = json.dumps(result, indent=2)
    print(text)
    out_dir = Path("data/ble-gatt")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{_stamp()}-{args.address.replace(':', '')}.json"
    path.write_text(text + "\n")
    print(f"saved to {path}", file=sys.stderr)
    return 0


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def _cmd_ble_record(args: argparse.Namespace) -> int:
    from robodog.tools import ble_scan

    path = Path("data/ble-records") / f"{_stamp()}-{args.label}.jsonl"
    print(f"Recording every BLE advertisement for {args.seconds:.0f}s to {path}")
    if not args.no_markers:
        print("Type a note and press Enter at each step (e.g. 'app connect', 'forward').")
    n = asyncio.run(ble_scan.record(args.seconds, path, markers=not args.no_markers))
    print(f"{n} advertisement events saved to {path}")
    return 0


def _cmd_bt_discover(args: argparse.Namespace) -> int:
    from robodog.tools import bt_discover

    print(f"Classic + LE discovery for {args.seconds}s ...")
    found = bt_discover.discover(args.seconds)
    for d in found:
        kind = "CLASSIC?" if d["classic_likely"] else "le"
        print(f"{d['address']}  {kind:8} name={d.get('Name')!r} class={d.get('Class')}")
    out = Path("data/bt-discover") / f"{_stamp()}-{args.label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(found, indent=2) + "\n")
    print(f"{len(found)} devices; saved to {out}")
    return 0


def _cmd_cam_probe(args: argparse.Namespace) -> int:
    from robodog.tools import cam_probe, wifi

    if args.host:
        result = cam_probe.probe(args.host)
    else:
        with wifi.camera_network(args.ssid, args.password) as host:
            print(f"Joined {args.ssid}; camera at {host}; probing (read-only) ...")
            result = cam_probe.probe(host)
        print("Left the camera network and restored the previous Wi-Fi.")
    path = cam_probe.save(result, args.label)
    print(f"open ports: {result['open_ports']}  guesses: {result['guesses']}")
    print(f"saved to {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="robodog", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("ble-scan", help="record BLE advertisements to data/ble-scans/")
    s.add_argument("--seconds", type=float, default=15.0)
    s.add_argument("--label", default="scan", help="tag for the file name, e.g. dog-on")
    s.add_argument("--passive", action="store_true", help="passive scan (no scan requests)")
    s.set_defaults(func=_cmd_ble_scan)

    s = sub.add_parser("ble-diff", help="devices in scan ON that are absent from scan OFF")
    s.add_argument("on", type=Path)
    s.add_argument("off", type=Path)
    s.set_defaults(func=_cmd_ble_diff)

    s = sub.add_parser("ble-inspect", help="connect and dump a device's GATT table")
    s.add_argument("address")
    s.set_defaults(func=_cmd_ble_inspect)

    s = sub.add_parser("ble-record", help="log every BLE advertisement (+ typed markers)")
    s.add_argument("--seconds", type=float, default=120.0)
    s.add_argument("--label", default="record")
    s.add_argument("--no-markers", action="store_true", help="don't read markers from stdin")
    s.set_defaults(func=_cmd_ble_record)

    s = sub.add_parser("bt-discover", help="classic + LE discovery with device details")
    s.add_argument("--seconds", type=int, default=25)
    s.add_argument("--label", default="discover")
    s.set_defaults(func=_cmd_bt_discover)

    s = sub.add_parser("cam-probe", help="identify a Wi-Fi camera (read-only)")
    s.add_argument("--host", help="camera IP if already connected; else join --ssid first")
    s.add_argument("--ssid", default="XC201")
    s.add_argument("--password", default="12345678")
    s.add_argument("--label", default="dashcam")
    s.set_defaults(func=_cmd_cam_probe)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
