"""The DogDriver interface: what every dog backend (real or simulated) must provide.

Safety lives here, once, for every backend:

* **Stop on connect and on close**, including when the `async with` block exits through an
  exception or Ctrl-C.
* **Deadman timer:** every motion command has a hold time (default `deadman` seconds). If no
  newer command arrives before it expires, the driver stops the dog itself. A crashed planner
  or a frozen UI therefore can't leave the dog walking.
* **Listeners:** every command issued, including automatic ones, is passed to listeners
  (e.g. the session recorder), so the log is complete.

Sending is deliberately *synchronous and non-blocking* (`_send`). This lets the deadman fire
from either a real-time watchdog task or the simulated clock, with identical behaviour.
"""

from __future__ import annotations

import asyncio
import contextlib
import math
from abc import ABC, abstractmethod
from collections.abc import Callable

from robodog.clock import Clock, RealClock, SimClock
from robodog.dog.commands import Command, LegPose, Motion, Trick

Listener = Callable[[Command], None]

# Tricks that roll or tip the dog: refused while a camera rides on it (`--camera-on-dog`,
# docs/hardware/x3-mount.md). The X3's lenses scratch easily.
TIPPING_TRICKS = frozenset({Trick.HANDSTAND, Trick.PUSH_UP, Trick.SWIM, Trick.KUNGFU, Trick.DANCE})


class DogDriver(ABC):
    #: short backend name used in logs and the CLI
    name = "abstract"

    def __init__(self, clock: Clock | None = None, deadman: float = 0.7) -> None:
        self.clock: Clock = clock or RealClock()
        self.deadman = deadman
        self.connected = False
        self.motion: Motion = Motion.STOP
        self._motion_deadline = math.inf
        self._listeners: list[Listener] = []
        self._watchdog: asyncio.Task | None = None
        self.blocked_tricks: frozenset[Trick] = frozenset()  # e.g. TIPPING_TRICKS

    # ---------------------------------------------------------------- lifecycle
    async def connect(self) -> None:
        await self._open()
        self.connected = True
        self.stop(source="connect")
        if isinstance(self.clock, SimClock):
            self.clock.on_advance(lambda _dt: self.poll())
        else:
            self._watchdog = asyncio.create_task(self._watchdog_loop())

    async def close(self) -> None:
        if self._watchdog:
            self._watchdog.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watchdog
            self._watchdog = None
        try:
            if self.connected:
                self.stop(source="close")
                await self._flush()
        finally:
            self.connected = False
            await self._close()

    async def __aenter__(self) -> DogDriver:
        await self.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    # ---------------------------------------------------------------- commands
    def add_listener(self, fn: Listener) -> None:
        self._listeners.append(fn)

    def move(self, motion: Motion, hold: float | None = None, source: str = "api") -> None:
        """Start (or keep) moving. The motion ends after `hold` seconds unless renewed."""
        if motion is Motion.STOP:
            self.stop(source=source)
            return
        hold = self.deadman if hold is None else hold
        self.motion = motion
        self._motion_deadline = self.clock.now() + hold
        self._issue(Command(motion, t=self.clock.now(), source=source, hold=hold))

    def stop(self, source: str = "api") -> None:
        self.motion = Motion.STOP
        self._motion_deadline = math.inf
        self._issue(Command(Motion.STOP, t=self.clock.now(), source=source))

    def trick(self, trick: Trick, source: str = "api") -> None:
        if trick in self.blocked_tricks:  # refused: stop instead, and say why
            import logging

            logging.getLogger(__name__).warning("trick %s refused (camera on the dog)", trick)
            print(f"'{trick.value}' refused: the camera is on the dog (--camera-on-dog)")
            self.stop(source=source)
            return
        self.motion = Motion.STOP
        self._motion_deadline = math.inf
        self._issue(Command(trick, t=self.clock.now(), source=source))

    def leg_pose(self, pose: LegPose, source: str = "api") -> None:
        self._issue(Command(pose, t=self.clock.now(), source=source))

    def poll(self) -> None:
        """Enforce timers. Called by the watchdog (real time) or every sim step."""
        if self.motion is not Motion.STOP and self.clock.now() >= self._motion_deadline:
            self.stop(source="deadman")
        self._poll_backend()

    # ---------------------------------------------------------------- internals
    def _issue(self, cmd: Command) -> None:
        if not self.connected:
            raise RuntimeError(f"{self.name} driver is not connected")
        self._send(cmd)
        for fn in self._listeners:
            fn(cmd)

    async def _watchdog_loop(self, period: float = 0.05) -> None:
        while True:
            await asyncio.sleep(period)
            try:
                self.poll()
            except Exception:  # never let the safety loop die silently
                import logging

                logging.getLogger(__name__).exception("watchdog poll failed")

    # ---------------------------------------------------------------- backend hooks
    @abstractmethod
    def _send(self, cmd: Command) -> None:
        """Apply a command. Must not block."""

    async def _open(self) -> None:  # noqa: B027 - optional hook
        pass

    async def _close(self) -> None:  # noqa: B027 - optional hook
        pass

    async def _flush(self) -> None:  # noqa: B027 - optional hook
        """Wait until the last command has really gone out (e.g. radio repeats)."""

    def _poll_backend(self) -> None:  # noqa: B027 - optional hook
        """Backend-specific timers (e.g. releasing a momentary button)."""
