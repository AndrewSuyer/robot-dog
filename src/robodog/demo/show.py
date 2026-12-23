"""`robodog show`: a short narrated routine for the real dog (or the simulator).

The first "demo" for the owner. It uses only commands confirmed on the real Atlas (H16, H25):
light, greet, walking, turning, sit, dance, push-up, stop. Each step is printed as it runs,
so the show doubles as a lesson in what the laptop is sending.

Timing: the dog gives no feedback, so the laptop can't tell when a trick has finished.
Waits are generous guesses ([Inferred] from the owner's descriptions). H22 measures the
real durations. With `--step`, Enter starts each step, so a person sets the pace.

Safety: walking steps are short and use the driver's deadman. `--no-walk` skips them (use it
on a table). Ctrl-C, or any error, ends the show and the driver sends Stop.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from robodog.clock import Clock
from robodog.dog.commands import Motion, Trick
from robodog.dog.driver import DogDriver


@dataclass(frozen=True)
class Step:
    say: str
    trick: Trick | None = None
    motion: Motion | None = None
    seconds: float = 0.0  # motion length, or how long to wait for a trick to finish
    walks: bool = False  # skipped with --no-walk


SHOW: list[Step] = [
    Step("Lights on.", trick=Trick.LIGHT, seconds=1.5),
    Step("Say hello: the greet trick (waves a front paw).", trick=Trick.GREET, seconds=6),
    Step("Walk forward for 2 seconds.", motion=Motion.FORWARD, seconds=2, walks=True),
    Step("Turn left for 2 seconds.", motion=Motion.TURN_LEFT, seconds=2, walks=True),
    Step("Walk forward again.", motion=Motion.FORWARD, seconds=2, walks=True),
    Step("Turn right to face the audience.", motion=Motion.TURN_RIGHT, seconds=2, walks=True),
    Step("Sit.", trick=Trick.SIT_DOWN, seconds=6),
    Step("Dance! (with music)", trick=Trick.DANCE, seconds=20),
    Step("Push-ups.", trick=Trick.PUSH_UP, seconds=10),
    Step("Stop and take a bow (lights off).", trick=Trick.LIGHT, seconds=1.5),
]


async def perform(
    dog: DogDriver,
    clock: Clock,
    walk: bool = True,
    say: Callable[[str], None] = print,
    before_step: Callable[[int, Step], Awaitable[None]] | None = None,
    pause: float = 1.0,
) -> list[Step]:
    """Run the show on a connected dog. Returns the steps that were performed."""
    done = []
    steps = [s for s in SHOW if walk or not s.walks]
    for i, step in enumerate(steps, 1):
        if before_step is not None:
            await before_step(i, step)
        say(f"[{i}/{len(steps)}] {step.say}")
        if step.motion is not None:
            dog.move(step.motion, hold=step.seconds, source="show")
            await clock.sleep(step.seconds + 0.3)
            dog.stop(source="show")
        elif step.trick is not None:
            dog.trick(step.trick, source="show")
            await clock.sleep(step.seconds)
        done.append(step)
        await clock.sleep(pause)
    dog.stop(source="show")
    say("The end. (Stop sent.)")
    return done


async def countdown(clock: Clock, say: Callable[[str], None] = print, n: int = 3) -> None:
    for k in range(n, 0, -1):
        say(f"Starting in {k} ...")
        await clock.sleep(1)


def enter_to_continue() -> Callable[[int, Step], Awaitable[None]]:
    async def wait(i: int, step: Step) -> None:
        await asyncio.to_thread(input, f"Enter = step {i}: {step.say} ")

    return wait
