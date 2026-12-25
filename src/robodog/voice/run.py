"""Drive the dog by voice: turn what the recogniser hears into dog commands.

Kept separate from the microphone so it can be tested with a scripted list of `Heard`
results and the simulator (tests/test_voice.py).

Safety:
- Stop phrases act on *partial* results, before the speaker has finished.
- Walking commands are short (≤ 3 s, `commands.PHRASES`), and the driver's deadman ends them.
- The dog driver itself sends Stop on connect, on exit and on Ctrl-C.
- The dog's own sounds (music, "ahhh") can reach the microphone. The fixed phrase list turns
  most of that into "[unk]", which does nothing.
- "Show off" runs the demo routine without its walking steps (the speaker may be close by).
  Routines ("shake buttocks", "good boy", "fetch") are short step lists from
  `commands.ROUTINES`. Any command, above all "stop", cancels a running show or routine first.
"""

from __future__ import annotations

import asyncio
import contextlib
import math
from collections.abc import AsyncIterator, Awaitable, Callable

from robodog.dog.driver import DogDriver
from robodog.voice.commands import ROUTINES, VoiceAction, parse, parse_alternatives, wants_stop
from robodog.voice.listen import Heard


def execute(dog: DogDriver, action: VoiceAction) -> None:
    if action.is_stop:
        dog.stop(source="voice")
    elif action.trick is not None:
        dog.trick(action.trick, source="voice")
    elif action.motion is not None:
        dog.move(action.motion, hold=action.seconds, source="voice")


async def run_routine(dog: DogDriver, name: str, source: str = "voice") -> None:
    """Play one of `commands.ROUTINES`; the dog is stopped at the end (or when cancelled)."""
    try:
        for step in ROUTINES[name]:
            if step[0] == "move":
                _, motion, seconds = step
                dog.move(motion, hold=seconds + 0.5, source=source)  # deadman as a backstop
                await dog.clock.sleep(seconds)
            elif step[0] == "trick":
                _, trick, seconds = step
                dog.trick(trick, source=source)
                await dog.clock.sleep(seconds)
            else:
                await dog.clock.sleep(step[1])
    finally:
        dog.stop(source=source)


# The owner's H32 (2026-12-24): the always-on microphone "sometimes picked up on its own
# dialog/music and interpreted that as a new command". After a trick (most play sounds) or a
# routine, only stop words are obeyed for this long. A microphone on the dog (the X3's) sits
# right next to its speaker, so this matters even more there.
ECHO_GUARD_SECONDS = 8.0


async def run_voice(
    dog: DogDriver,
    heard: AsyncIterator[Heard],
    say: Callable[[str], None] = print,
    wake: str | None = None,
    before_action: Callable[[], Awaitable[None]] | None = None,
    on_task: Callable[[asyncio.Task], None] | None = None,
    echo_guard: float = 0.0,
) -> None:
    """Act on everything heard until the stream ends (or Ctrl-C). `dog` must be connected.

    `before_action` runs before each command: the dashboard uses it to cancel its own
    navigation or show, so voice and dashboard never drive the dog at the same time.
    `on_task` is told about every show or routine started here, so the dashboard's STOP button
    (and anything else) can cancel it too.
    `echo_guard`: seconds after a trick, show or routine during which only "stop" is obeyed
    (for always-on microphones; see ECHO_GUARD_SECONDS). Push-to-talk passes 0.
    """
    deaf_until = -math.inf
    stopped_early = False  # this utterance already stopped the dog from a partial result
    show: asyncio.Task | None = None

    async def end_show() -> None:
        nonlocal show
        if show is not None and not show.done():
            show.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await show
        show = None

    async def run_show() -> None:
        from robodog.demo.show import perform

        try:
            await perform(dog, dog.clock, walk=False, say=lambda t: say(f"  show: {t}"))
        finally:
            dog.stop(source="voice")

    try:
        async for h in heard:
            if not h.final:
                if not stopped_early and wants_stop(h.text):
                    await end_show()
                    if before_action is not None:
                        await before_action()
                    dog.stop(source="voice")
                    stopped_early = True
                    say(f"  ... '{h.text}' -> STOP (early)")
                continue
            action = parse_alternatives(list(h.alternatives) or [h.text], wake)
            if action is not None and not action.is_stop and dog.clock.now() < deaf_until:
                say(f"heard '{h.text}': ignored while the dog performs (say 'stop' first)")
                stopped_early = False
                continue
            if action is None:
                hint = f" (start with '{wake}')" if wake and parse(h.text) else ""
                say(f"heard '{h.text}': not a command{hint}")
            elif action.is_stop and stopped_early:
                say(f"heard '{h.text}' -> stop (already stopped)")
            else:
                await end_show()
                if before_action is not None:
                    await before_action()
                if action.show:
                    show = asyncio.create_task(run_show())
                elif action.routine is not None:
                    show = asyncio.create_task(run_routine(dog, action.routine))
                if show is not None and on_task is not None:
                    on_task(show)
                if not (action.show or action.routine is not None):
                    execute(dog, action)
                noisy = action.show or action.routine is not None or action.trick is not None
                deaf_until = dog.clock.now() + echo_guard if noisy else -math.inf
                say(f"heard '{h.text}' -> {action.label}")
            stopped_early = False
    finally:
        await end_show()
