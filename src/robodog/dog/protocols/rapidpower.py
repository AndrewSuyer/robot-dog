"""Rapidpower-style BLE GATT protocol: the *first* hypothesis for the Atlas dog.

Status: **SUPERSEDED.** The Atlas doesn't use this; see `fengma.py` and
docs/protocols/fengma-ble.md. Kept because it documents a protocol used by sibling dogs.
Original status: unverified on the Atlas. Taken from GainSec/RapidPower-RoboDog (PROTOCOL.md), which
was tested on a Rapidpower dog whose app has the same five sections and the same eight "feed"
items as the Atlas's FENG MA app. See docs/hardware/atlas-ai-robotic-dog.md section 6.1.

Packet layout, always 7 bytes::

    F0 | TYPE | PARAM_HI | PARAM_LO | ~TYPE | ~PARAM_HI | ~PARAM_LO

The last three bytes are the bitwise complement of the middle three (a cheap integrity check).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

HEADER = 0xF0
PACKET_LEN = 7

# GATT characteristics used by the Rapidpower app. Writes must be *with response*.
WRITE_CHAR_UUID = "b02eaeaa-f6bc-4a7e-bc94-f7b7fc8ded0b"
NOTIFY_CHAR_UUID = "10e2fde2-d7fe-4845-b3f3-a32010ebb095"


class CommandType(IntEnum):
    ACTION = 0x2A
    DANCE = 0x12
    STORY = 0x18
    MUSIC = 0x1E
    SLEEP = 0x24
    FEED = 0x30
    LEG_POSE = 0x36


class Action(IntEnum):
    """PARAM values for CommandType.ACTION.

    Values marked "guess" were guessed by the GainSec author and never observed.
    """

    FORWARD = 0x0001
    BACKWARD = 0x0002  # guess
    TURN_LEFT = 0x0004
    STRAFE_LEFT = 0x0005  # guess
    TURN_RIGHT = 0x0007
    STRAFE_RIGHT = 0x0008  # guess
    STOP = 0x000A
    SWIM = 0x000D
    SIT = 0x0010
    STAND_UP = 0x0011  # guess
    GREET = 0x0013
    GET_DOWN = 0x0016
    ACT_CUTE = 0x0019
    HANDSHAKE = 0x001C
    ATTACK = 0x001F
    SURRENDER = 0x0022
    URINATE = 0x0025
    HANDSTAND = 0x0028
    PATROL = 0x002B
    KUNG_FU = 0x002E
    PUSH_UP = 0x0031


GUESSED_ACTIONS = frozenset(
    {Action.BACKWARD, Action.STRAFE_LEFT, Action.STRAFE_RIGHT, Action.STAND_UP}
)


class Feed(IntEnum):
    WATER = 1
    BONE = 2
    ICE = 3
    GEM = 4
    BATTERY = 5
    SUN = 6
    OIL = 7
    NUCLEUS = 8


# Per-leg pose codes (one hex nibble per leg) mapped from approximate angle in degrees.
FRONT_LEG_CODES: dict[int, int] = {0: 4, 40: 5, 45: 3, 80: 6, 85: 2, 120: 1}
BACK_LEG_CODES: dict[int, int] = {0: 3, 45: 4, 50: 2, 75: 5, 90: 1, 110: 6}


@dataclass(frozen=True)
class Packet:
    type: int
    param: int

    def encode(self) -> bytes:
        if not 0 <= self.type <= 0xFF:
            raise ValueError(f"type out of range: {self.type:#x}")
        if not 0 <= self.param <= 0xFFFF:
            raise ValueError(f"param out of range: {self.param:#x}")
        body = bytes([self.type, self.param >> 8, self.param & 0xFF])
        return bytes([HEADER, *body, *(b ^ 0xFF for b in body)])

    @classmethod
    def decode(cls, data: bytes) -> Packet:
        if len(data) != PACKET_LEN:
            raise ValueError(f"expected {PACKET_LEN} bytes, got {len(data)}")
        if data[0] != HEADER:
            raise ValueError(f"bad header {data[0]:#04x}")
        body, check = data[1:4], data[4:7]
        if any(a ^ b != 0xFF for a, b in zip(body, check, strict=True)):
            raise ValueError(f"complement check failed: {data.hex(' ')}")
        return cls(type=body[0], param=(body[1] << 8) | body[2])


def action(a: Action) -> bytes:
    return Packet(CommandType.ACTION, a).encode()


def feed(item: Feed) -> bytes:
    return Packet(CommandType.FEED, item).encode()


def numbered(kind: CommandType, n: int) -> bytes:
    """Dance / story / music / sleep item n (1-4)."""
    if kind not in (CommandType.DANCE, CommandType.STORY, CommandType.MUSIC, CommandType.SLEEP):
        raise ValueError(f"{kind!r} is not a numbered content type")
    if not 1 <= n <= 4:
        raise ValueError(f"item number must be 1-4, got {n}")
    return Packet(kind, n).encode()


def leg_pose(front_left: int, front_right: int, back_left: int, back_right: int) -> bytes:
    """Per-leg pose from raw nibble codes (see FRONT_LEG_CODES / BACK_LEG_CODES)."""
    codes = (front_left, front_right, back_left, back_right)
    if not all(1 <= c <= 6 for c in codes):
        raise ValueError(f"leg codes must be 1-6, got {codes}")
    param = (front_left << 12) | (front_right << 8) | (back_left << 4) | back_right
    return Packet(CommandType.LEG_POSE, param).encode()


NEUTRAL_POSE = leg_pose(4, 4, 3, 3)
