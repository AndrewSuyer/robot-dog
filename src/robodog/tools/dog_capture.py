"""Look for FENG MA dog packets in Bluetooth captures from any sender.

Main use: record the owner's **iPhone** running the FENG MA app (which does control the dog)
with the laptop, then find the packets in that capture. iOS doesn't let apps send
manufacturer data, so the iPhone app must pack the same 22 bytes somewhere else in its
advertisement (service UUIDs are the usual trick). Finding them confirms the encoder against a
known-working sender and shows a second packet layout the laptop could imitate.

Inputs:
- `robodog ble-record` JSONL (parsed by BlueZ: manufacturer data, UUIDs, service data);
- a raw `btmon -w` btsnoop file (`just ble-sniff`), which has every byte of every report.
"""

from __future__ import annotations

import json
import struct
import uuid as uuidlib
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from robodog.dog.protocols import fengma as fm

_BASE_UUID_TAIL = "-0000-1000-8000-00805f9b34fb"


def uuid_bytes(u: str) -> bytes:
    """A service UUID as it appears on air (little-endian; 2 bytes for 16-bit SIG UUIDs)."""
    u = u.lower()
    if u.endswith(_BASE_UUID_TAIL) and u.startswith("0000"):
        return int(u[4:8], 16).to_bytes(2, "little")
    return uuidlib.UUID(u).bytes[::-1]


def record_candidates(entry: dict) -> Iterator[tuple[str, bytes]]:
    """Byte strings worth searching from one ble-record line."""
    for cid, data in entry.get("mfr", {}).items():
        yield f"mfr {cid}", int(cid, 16).to_bytes(2, "little") + bytes.fromhex(data)
    uuids = entry.get("uuids", [])
    if uuids:
        yield "uuids", b"".join(uuid_bytes(u) for u in uuids)
    for u, data in entry.get("sdata", {}).items():
        yield f"sdata {u}", uuid_bytes(u) + bytes.fromhex(data)
    for t, data in entry.get("raw", {}).items():
        yield f"raw {t}", bytes.fromhex(data)


def read_btsnoop(path: Path) -> Iterator[tuple[int, bytes]]:
    """(timestamp_us, packet) for each record of a btsnoop file (RFC 1761-style, as btmon -w)."""
    data = Path(path).read_bytes()
    if data[:8] != b"btsnoop\0":
        raise ValueError(f"{path} is not a btsnoop file")
    pos = 16
    while pos + 24 <= len(data):
        _orig, incl, _flags, _drops, ts = struct.unpack(">IIIIq", data[pos : pos + 24])
        pos += 24
        yield ts, data[pos : pos + incl]
        pos += incl


def summarize(hits: list[dict]) -> dict:
    """Group hits into what matters: app ids, commands seen, layouts used."""
    layouts = Counter((h["source"], h["pdu_offset"], h["channel"]) for h in hits)
    commands = Counter((h["cmd"], h["fields"]) for h in hits)
    return {
        "packets": len(hits),
        "app_ids": sorted({h["app_id"].hex() for h in hits}),
        "layouts": [
            {"source": s, "pdu_offset": o, "channel": c, "count": n}
            for (s, o, c), n in layouts.most_common()
        ],
        "commands": [
            {"cmd": f"{c:02x}", "fields": list(f), "action": f[4], "count": n}
            for (c, f), n in commands.most_common()
        ],
    }


def analyze(path: Path) -> list[dict]:
    path = Path(path)
    hits: list[dict] = []
    if path.suffix == ".jsonl":
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            if "address" not in entry:
                continue
            for source, blob in record_candidates(entry):
                for h in fm.search_packets(blob):
                    hits.append({"t": entry["t"], "from": entry["address"], "source": source, **h})
    else:
        for ts, pkt in read_btsnoop(path):
            for h in fm.search_packets(pkt):
                hits.append({"t": ts, "from": "?", "source": "hci", **h})
    return hits


def commands_in_accumulated_uuids(entries: list[dict]) -> list[dict]:
    """Recover which button commands an iOS sender transmitted, from BlueZ's UUID set.

    BlueZ reports a device's service UUIDs as a growing, de-duplicated set, so after the first
    packet only never-before-seen 2-byte chunks are added and later packets can't be read
    directly. Instead: take the first packet found (its position gives the layout and the
    bytes around it), then encode every candidate command in that layout and keep those whose
    chunks are *all* in the set, with the time the last of them first appeared.
    """
    first_seen: dict[bytes, float] = {}
    base = None
    for e in entries:
        if not e.get("uuids"):
            continue
        for u in e["uuids"]:
            first_seen.setdefault(uuid_bytes(u), e["t"])
        if base is None:
            blob = b"".join(uuid_bytes(u) for u in e["uuids"])
            hits = fm.search_packets(blob)
            if hits:
                base = (blob, hits[0])
    if base is None:
        return []
    blob, h = base
    prefix, suffix = blob[: h["start"]], blob[h["start"] + 22 :]
    found = []
    for action in range(26):
        for flags in (0x00, 0x01, 0x02, 0x10, 0x20, 0x80):
            for data2 in (0, 4):
                st = fm.ButtonState(action=action, flags=flags, data2=data2)
                pkt = fm.encode_packet(
                    h["app_id"], fm.CMD_DATA, st.fields(), h["channel"], h["pdu_offset"]
                )
                b = prefix + pkt + suffix
                chunks = [b[i : i + 2] for i in range(0, len(b), 2)]
                if all(c in first_seen for c in chunks):
                    t = max(first_seen[c] for c in chunks)
                    found.append({"t": t, "action": action, "flags": flags, "data2": data2})
    return sorted(found, key=lambda f: f["t"])
