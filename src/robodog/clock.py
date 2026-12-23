"""Time source abstraction so the same control code runs in real time or simulated time.

Control code never calls `time.time()` or `asyncio.sleep()` directly; it asks a `Clock`.
- `RealClock` is wall time.
- `SimClock` is virtual time. `sleep(dt)` advances it instantly and runs every registered
  `on_advance` callback (the world simulator) over the elapsed interval in fixed steps.
  A 30-second manoeuvre is tested in milliseconds, deterministically.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Protocol


class Clock(Protocol):
    def now(self) -> float: ...

    async def sleep(self, dt: float) -> None: ...


class RealClock:
    def now(self) -> float:
        return time.monotonic()

    async def sleep(self, dt: float) -> None:
        await asyncio.sleep(max(0.0, dt))


class SimClock:
    def __init__(self, step: float = 0.01, start: float = 0.0) -> None:
        self.step = step
        self._t = start
        self._listeners: list[Callable[[float], None]] = []

    def now(self) -> float:
        return self._t

    def on_advance(self, fn: Callable[[float], None]) -> None:
        """Register fn(dt), called for every simulation step."""
        self._listeners.append(fn)

    def advance(self, dt: float) -> None:
        remaining = dt
        while remaining > 1e-12:
            h = min(self.step, remaining)
            self._t += h
            remaining -= h
            for fn in self._listeners:
                fn(h)

    async def sleep(self, dt: float) -> None:
        self.advance(max(0.0, dt))
        await asyncio.sleep(0)  # let other coroutines run, as a real sleep would
