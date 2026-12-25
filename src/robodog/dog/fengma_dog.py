"""FengmaDog: drive the real Atlas dog from the laptop's own Bluetooth radio.

Protocol: robodog.dog.protocols.fengma (decoded from the FENG MA app). Transport: BlueZ
broadcast advertisements (robodog.dog.transports.bluez_adv). One-way: there is no feedback,
so we cannot know whether the dog heard us. Watch it.

Button semantics mirror the app:
* motions (arrows) stay "held" until the driver releases them (on stop, a new command, or the
  deadman timer);
* tricks and toggles (light, music, ...) are momentary presses: held for 0.5 s, then released;
* Stop is a momentary press of the pause button.

Pairing: the app broadcasts a "match code" packet for ~3 s before sending commands. When the
dog accepts it (probably only shortly after power-on, like the remote) is not yet known; see
docs/hardware-questions.md.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
from dataclasses import replace
from pathlib import Path

from robodog.clock import Clock
from robodog.dog.commands import Command, LegPose, Motion, Trick
from robodog.dog.driver import DogDriver
from robodog.dog.protocols import fengma as fm
from robodog.dog.transports.bluez_adv import BlueZBroadcaster

CONFIG_PATH = Path.home() / ".config" / "robodog" / "fengma.json"

MOTION_ACTIONS = {
    Motion.STOP: fm.Action.STOP,
    Motion.FORWARD: fm.Action.FORWARD,
    Motion.BACKWARD: fm.Action.BACKWARD,
    Motion.TURN_LEFT: fm.Action.TURN_LEFT,
    Motion.TURN_RIGHT: fm.Action.TURN_RIGHT,
}

TRICK_STATES: dict[Trick, fm.ButtonState] = {
    Trick.DANCE: fm.ButtonState(action=fm.Action.DANCE),
    Trick.SWIM: fm.ButtonState(action=fm.Action.SWIM),
    Trick.PATROL: fm.ButtonState(action=fm.Action.PATROL),
    Trick.URINATE: fm.ButtonState(action=fm.Action.URINATE),
    Trick.GREET: fm.ButtonState(action=fm.Action.GREET),
    Trick.COQUETRY: fm.ButtonState(action=fm.Action.COQUETRY),
    Trick.BLESSING: fm.ButtonState(action=fm.Action.BLESSING),
    Trick.KUNGFU: fm.ButtonState(action=fm.Action.KUNGFU),
    Trick.SIT_DOWN: fm.ButtonState(action=fm.Action.SIT_DOWN),
    Trick.GET_DOWN: fm.ButtonState(action=fm.Action.GET_DOWN),
    Trick.HANDSTAND: fm.ButtonState(action=fm.Action.HANDSTAND),
    Trick.PUSH_UP: fm.ButtonState(action=fm.Action.PUSH_UP),
    Trick.STUDY: fm.ButtonState(flags=fm.Flag.STUDY),
    Trick.AI: fm.ButtonState(flags=fm.Flag.AI),
    Trick.MUSIC: fm.ButtonState(flags=fm.Flag.MUSIC, data2=fm.MUSIC_DATA2),
    Trick.LIGHT: fm.ButtonState(flags=fm.Flag.LIGHT),
}

PRESS_SECONDS = 0.5  # how long the app holds a momentary button
IDLE = fm.ButtonState()


def load_or_create_app_id(path: Path = CONFIG_PATH) -> bytes:
    """A persistent random 4-byte ID, like the app's (each byte 1-255)."""
    if path.exists():
        return bytes.fromhex(json.loads(path.read_text())["app_id"])
    app_id = bytes(random.randint(1, 255) for _ in range(4))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"app_id": app_id.hex()}) + "\n")
    return app_id


class FengmaDog(DogDriver):
    name = "fengma"

    def __init__(
        self,
        app_id: bytes | None = None,
        broadcaster: BlueZBroadcaster | None = None,
        clock: Clock | None = None,
        deadman: float = 0.7,
        pdu_offset: int = fm.DEFAULT_PDU_OFFSET,
    ) -> None:
        super().__init__(clock=clock, deadman=deadman)
        self.app_id = app_id or load_or_create_app_id()
        self.radio = broadcaster or BlueZBroadcaster()
        self.pdu_offset = pdu_offset
        self.state = IDLE
        self._release_at = math.inf
        self._started = False

    # The radio must be running before DogDriver.connect() sends its initial Stop.
    async def _open(self) -> None:
        await self.radio.start(fm.MANUFACTURER_ID, self._payload(IDLE))
        self._started = True
        profile = getattr(self.radio, "profile", None)
        if profile is not None:  # shown so a slow fallback (see bluez_adv.py) isn't silent
            print(f"Bluetooth: repeating every {profile.name}", flush=True)

    async def set_repeat(self, interval_ms: int) -> str:
        """Change how often the packet repeats (for `dog-test --plan smooth`)."""
        profile = await self.radio.set_interval(interval_ms)
        return profile.name

    async def _close(self) -> None:
        if self._started:
            await self.radio.stop()
            self._started = False

    async def _flush(self) -> None:
        await asyncio.sleep(PRESS_SECONDS)  # let the final Stop repeat a few times
        self._set(IDLE)
        await asyncio.sleep(0.2)

    async def pair(self, seconds: float = 3.0) -> None:
        """Broadcast the match code, as the app does when you tap "connect"."""
        self.radio.update(fm.pair_payload(self.app_id, pdu_offset=self.pdu_offset))
        await asyncio.sleep(seconds)
        self._set(IDLE)

    # ------------------------------------------------------------ on-dog programming
    # The app's Program screen for this dog (Program2Activity, decoded 2026-12-23): the dog
    # *records* a sequence of buttons while flag 0x02 is set, and plays it when the app sends
    # all-zeros ("Execute"). Stop ("Delete") clears it. Which parts the real dog honours is
    # [Unknown]: tested by `dog-test --plan program` (H31).
    PROGRAM_STEP_SECONDS = 0.2  # the app's postDelayed default before returning to 0x02

    async def record_program(self, steps: list[fm.ButtonState], gap: float = 0.8) -> None:
        """Enter programming mode and record `steps` (each like a button tap in the app)."""
        mode = fm.ButtonState(flags=fm.Flag.PROGRAM_MODE)
        self._set(mode)
        await asyncio.sleep(gap)
        for st in steps:
            self._set(replace(st, flags=st.flags | fm.Flag.PROGRAM_MODE))
            await asyncio.sleep(self.PROGRAM_STEP_SECONDS)
            self._set(mode)
            await asyncio.sleep(gap)

    def run_program(self) -> None:
        """'Execute': leave programming mode; the dog should play what it recorded."""
        self._set(IDLE)

    def send_raw(self, state: fm.ButtonState, press: float | None = None) -> None:
        """Expert/experimental: broadcast any button state (e.g. leg nibbles)."""
        self._set(state, press)

    # ---------------------------------------------------------------- DogDriver hooks
    def _send(self, cmd: Command) -> None:
        kind = cmd.kind
        if isinstance(kind, Motion):
            action = MOTION_ACTIONS[kind]
            press = PRESS_SECONDS if kind is Motion.STOP else None
            self._set(IDLE.with_action(action), press)
        elif isinstance(kind, Trick):
            self._set(TRICK_STATES[kind], PRESS_SECONDS)
        elif isinstance(kind, LegPose):
            # Like the app's Program screen: hold the pose codes for 3 s, then release.
            fl, fr, bl, br = (fm.leg_code(a) for a in kind.as_tuple())
            self._set(fm.ButtonState(legs=(fl, fr, bl, br)), fm.LEG_HOLD_SECONDS)

    def _poll_backend(self) -> None:
        if self.clock.now() >= self._release_at:
            self._set(IDLE)

    def _set(self, state: fm.ButtonState, press: float | None = None) -> None:
        self.state = state
        self._release_at = self.clock.now() + press if press is not None else math.inf
        self.radio.update(self._payload(state))

    def _payload(self, state: fm.ButtonState) -> bytes:
        return fm.command_payload(self.app_id, state, pdu_offset=self.pdu_offset)
