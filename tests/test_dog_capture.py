import json
import struct

from robodog.dog.protocols import fengma as fm
from robodog.tools import dog_capture as dc

APP = bytes([0x11, 0x22, 0x33, 0x44])


def _pkt(action=fm.Action.FORWARD, ch=39, off=13):
    return fm.encode_packet(APP, fm.CMD_DATA, fm.ButtonState(action=action).fields(), ch, off)


def test_uuid_bytes_16_and_128_bit():
    assert dc.uuid_bytes("0000feaa-0000-1000-8000-00805f9b34fb") == bytes([0xAA, 0xFE])
    u = "12345678-9abc-def0-1122-334455667788"
    assert dc.uuid_bytes(u) == bytes.fromhex("8877665544332211f0debc9a78563412")


def test_finds_packet_hidden_in_16_bit_service_uuids(tmp_path):
    # iPhone-style guess: Flags (3 bytes) then the 22 bytes as eleven 16-bit UUIDs -> offset 13
    pkt = _pkt(off=13)
    uuids = [
        f"0000{int.from_bytes(pkt[i : i + 2], 'little'):04x}{dc._BASE_UUID_TAIL}"
        for i in range(0, 22, 2)
    ]
    rec = tmp_path / "r.jsonl"
    rec.write_text(json.dumps({"t": 1.0, "address": "AA", "uuids": uuids}) + "\n")
    hits = dc.analyze(rec)
    assert hits and all(h["source"] == "uuids" and h["app_id"] == APP for h in hits)
    s = dc.summarize(hits)
    assert s["app_ids"] == [APP.hex()] and s["commands"][0]["action"] == fm.Action.FORWARD


def test_finds_packet_in_btsnoop(tmp_path):
    pkt = _pkt(action=fm.Action.TURN_LEFT)
    hci = (
        bytes([0x04, 0x3E, 0x2B, 0x02, 0x01, 0x03, 0x01])
        + bytes(6)
        + bytes([30, 26, 0xFF, 6, 0])
        + b"\0"
        + pkt
    )
    out = tmp_path / "c.btsnoop"
    rec = struct.pack(">IIIIq", len(hci), len(hci), 3, 0, 0) + hci
    out.write_bytes(b"btsnoop\0" + struct.pack(">II", 1, 1002) + rec)
    hits = dc.analyze(out)
    assert hits and hits[0]["fields"][4] == fm.Action.TURN_LEFT


def test_real_iphone_capture_matches_encoder():
    """Owner's iPhone FENG MA app (2026-12-23), recorded by the laptop while driving the dog.

    The app packs the 22 bytes into 16-bit service UUIDs (iOS can't send manufacturer data):
    payload at PDU offset 16, whitened for channel 39. The buttons pressed, in order, were
    forward, (release), left, greet; our encoder reproduces each of them exactly.
    """
    from pathlib import Path

    path = Path(__file__).parent / "data" / "iphone-app-capture.jsonl"
    hits = dc.analyze(path)
    assert hits and {(h["pdu_offset"], h["channel"]) for h in hits} >= {(16, 39)}
    assert {h["cmd"] for h in hits} == {fm.CMD_PAIR}
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    cmds = dc.commands_in_accumulated_uuids(entries)
    actions = [c["action"] for c in cmds]
    assert actions == [fm.Action.FORWARD, fm.Action.NONE, fm.Action.TURN_LEFT, fm.Action.GREET]
    assert all(c["flags"] == 0 and c["data2"] == 0 for c in cmds)


def test_ios_layout_matches_the_capture():
    """The iPhone app's very first advertisement: pairing, as 13 service UUIDs, in order."""
    from pathlib import Path

    path = Path(__file__).parent / "data" / "iphone-app-capture.jsonl"
    first = next(e for e in map(json.loads, path.read_text().splitlines()) if e.get("uuids"))
    seen = [u[4:8].upper() for u in first["uuids"]]
    app_id = bytes([0x58, 0x28, 0x6B, 0xE7])
    assert fm.ios_service_uuids(app_id, fm.CMD_PAIR) == seen


def test_protocol_vectors_file_is_up_to_date():
    from robodog.dog.protocols import vectors

    assert vectors.PATH.read_text() == vectors.text(), "run `just protocol-vectors`"
