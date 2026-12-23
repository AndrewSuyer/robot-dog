import pytest

from robodog.dog.protocols import rapidpower as rp


def test_forward_matches_published_example():
    # Example from GainSec PROTOCOL.md: forward = F0 2A 00 01 D5 FF FE
    assert rp.action(rp.Action.FORWARD) == bytes.fromhex("F02A0001D5FFFE")


def test_neutral_pose_matches_published_example():
    assert rp.NEUTRAL_POSE == bytes.fromhex("F0364433C9BBCC")


@pytest.mark.parametrize("a", list(rp.Action))
def test_roundtrip_all_actions(a):
    pkt = rp.Packet.decode(rp.action(a))
    assert pkt == rp.Packet(rp.CommandType.ACTION, a)


def test_decode_rejects_bad_complement():
    data = bytearray(rp.action(rp.Action.STOP))
    data[-1] ^= 0x01
    with pytest.raises(ValueError, match="complement"):
        rp.Packet.decode(bytes(data))


def test_numbered_and_feed_ranges():
    assert rp.numbered(rp.CommandType.DANCE, 1)[1] == rp.CommandType.DANCE
    with pytest.raises(ValueError):
        rp.numbered(rp.CommandType.DANCE, 5)
    with pytest.raises(ValueError):
        rp.numbered(rp.CommandType.ACTION, 1)
    assert rp.Packet.decode(rp.feed(rp.Feed.NUCLEUS)).param == 8


def test_leg_pose_validates_codes():
    with pytest.raises(ValueError):
        rp.leg_pose(0, 4, 3, 3)
