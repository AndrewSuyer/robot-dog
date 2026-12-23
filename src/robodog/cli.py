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
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"{stamp}-{args.address.replace(':', '')}.json"
    path.write_text(text + "\n")
    print(f"saved to {path}", file=sys.stderr)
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
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
