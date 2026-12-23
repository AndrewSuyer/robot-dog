from pathlib import Path

import pytest

from robodog.dog.protocols import fengma as fm

VECTORS = [
    line.split()
    for line in (Path(__file__).parent / "data" / "fengma_vectors.txt").read_text().splitlines()
    if line and not line.startswith("#")
]


@pytest.mark.parametrize(("app_id", "cmd", "fields", "channel", "expected"), VECTORS)
def test_matches_vendor_java_byte_for_byte(app_id, cmd, fields, channel, expected):
    out = fm.encode_packet(
        bytes.fromhex(app_id), int(cmd, 16), tuple(bytes.fromhex(fields)), channel=int(channel)
    )
    assert out.hex() == expected


@pytest.mark.parametrize("channel", [37, 38, 39])
def test_keystream_reproduces_vendor_xor_tables(channel):
    # The app hard-codes these three tables (AdvData.d/e/f); they are BLE whitening at offset 13.
    tables = {
        37: "77f8e346e9abd09e5333d8ba980824cb3bfc71a3f455",
        38: "4ecd60eb6222902ceff0c78dd257a13da766b0753111",
        39: "59dee18f1ba5af427b4ecd60eb6222902ceff0c78dd2",
    }
    assert fm.whitening_keystream(channel, 22, offset=13).hex() == tables[channel]


def test_decode_roundtrip_and_crc():
    app_id = bytes([0xA1, 0xB2, 0xC3, 0xD4])
    state = fm.ButtonState(action=fm.Action.FORWARD, flags=fm.Flag.LIGHT)
    pkt = fm.command_payload(app_id, state)[1:]
    d = fm.decode_packet(pkt)
    assert d["address"] == fm.SYNC_ADDRESS
    assert d["app_id"] == app_id
    assert d["cmd"] == fm.CMD_DATA
    assert d["fields"] == (0, 0, 0, fm.Flag.LIGHT, fm.Action.FORWARD)
    assert d["checksum_ok"] and d["crc_ok"]


def test_decode_detects_corruption():
    pkt = bytearray(fm.encode_packet(b"\x01\x02\x03\x04", fm.CMD_DATA, (0, 0, 0, 0, 2)))
    pkt[16] ^= 0x10
    assert not fm.decode_packet(bytes(pkt))["crc_ok"]


def test_other_pdu_offset_still_decodes_consistently():
    # If a stack inserts a 3-byte Flags AD, the payload starts at PDU offset 16.
    pkt = fm.encode_packet(b"\x01\x02\x03\x04", fm.CMD_DATA, (0, 0, 0, 0, 2), pdu_offset=16)
    assert fm.decode_packet(pkt, pdu_offset=16)["crc_ok"]
    assert not fm.decode_packet(pkt, pdu_offset=13)["crc_ok"]


def test_payload_wrapper_and_legs():
    payload = fm.pair_payload(b"\x12\x34\x56\x78")
    assert len(payload) == 23 and payload[0] == 0
    assert fm.ButtonState(legs=(1, 2, 3, 4)).fields()[:2] == (0x21, 0x43)
    with pytest.raises(ValueError):
        fm.ButtonState(legs=(16, 0, 0, 0)).fields()


def test_crc16_ccitt_standard_check_value():
    # CRC-16/CCITT-FALSE check value for "123456789" is 0x29B1.
    assert fm.crc16_ccitt(b"123456789") == 0x29B1


def test_search_finds_packet_at_any_layout():
    """A packet embedded with an unknown offset/channel (e.g. iPhone layout) is found."""
    from robodog.dog.protocols import fengma as fm

    app_id = bytes([9, 8, 7, 6])
    state = fm.ButtonState(action=fm.Action.FORWARD)
    pkt = fm.encode_packet(app_id, fm.CMD_DATA, state.fields(), channel=38, pdu_offset=16)
    noise = bytes(range(5))
    hits = fm.search_packets(noise + pkt + noise)
    # BLE whitening is one 127-bit sequence and the channel only picks the start, so several
    # (channel, offset) pairs give the same keystream: all must point at the same packet.
    assert (5, 16, 38) in {(h["start"], h["pdu_offset"], h["channel"]) for h in hits}
    for h in hits:
        assert h["start"] == 5
        assert h["app_id"] == app_id and h["fields"][4] == fm.Action.FORWARD
    assert fm.search_packets(bytes(40)) == []


def test_leg_code_snaps_to_app_angles():
    assert [fm.leg_code(a) for a in (0, 30, 60, 90, 120, -60)] == [1, 2, 3, 4, 5, 6]
    assert fm.leg_code(300) == 6  # the app draws -60 deg as a 300 deg rotation
    assert fm.leg_code(14) == 1 and fm.leg_code(16) == 2
    assert fm.leg_code(179) == 5  # nearest of the six (120 is 59 away, -60 is 121)
