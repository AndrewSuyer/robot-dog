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
