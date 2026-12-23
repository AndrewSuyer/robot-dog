"""SimDog: a DogDriver backed by the kinematic model, for tests, development and demos."""

from __future__ import annotations

import asyncio
import contextlib
import time

from robodog.clock import Clock, SimClock
from robodog.dog.commands import Command
from robodog.dog.driver import DogDriver
from robodog.sim.dog_model import DogModel


class SimDog(DogDriver):
    name = "sim"

    def __init__(
        self, model: DogModel | None = None, clock: Clock | None = None, deadman: float = 0.7
    ) -> None:
        super().__init__(clock=clock, deadman=deadman)
        self.model = model or DogModel()
        self._stepper: asyncio.Task | None = None

    async def _open(self) -> None:
        if isinstance(self.clock, SimClock):
            self.clock.on_advance(self.model.step)
        else:
            self._stepper = asyncio.create_task(self._realtime_loop())

    async def _close(self) -> None:
        if self._stepper:
            self._stepper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._stepper

    async def _realtime_loop(self, period: float = 0.02) -> None:
        last = time.monotonic()
        while True:
            await asyncio.sleep(period)
            now = time.monotonic()
            self.model.step(now - last)
            last = now

    def _send(self, cmd: Command) -> None:
        self.model.apply(cmd)
