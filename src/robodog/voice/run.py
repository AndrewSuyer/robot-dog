"""Drive the dog by voice: turn what the recogniser hears into dog commands.

Kept separate from the microphone so it can be tested with a scripted list of `Heard`
results and the simulator (tests/test_voice.py).

Safety:
- Stop phrases act on *partial* results, before the speaker has finished.
- Walking commands are short (≤ 3 s, `commands.PHRASES`), and the driver's deadman ends them.
- The dog driver itself sends Stop on connect, on exit and on Ctrl-C.
- The dog's own sounds (music, "ahhh") can reach the microphone. The fixed phrase list turns
  most of that into "[unk]", which does nothing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from robodog.dog.driver import DogDriver
from robodog.voice.commands import VoiceAction, parse, wants_stop
from robodog.voice.listen import Heard


def execute(dog: DogDriver, action: VoiceAction) -> None:
    if action.is_stop:
        dog.stop(source="voice")
    elif action.trick is not None:
        dog.trick(action.trick, source="voice")
    elif action.motion is not None:
        dog.move(action.motion, hold=action.seconds, source="voice")


async def run_voice(
    dog: DogDriver,
    heard: AsyncIterator[Heard],
    say: Callable[[str], None] = print,
    wake: str | None = None,
) -> None:
    """Act on everything heard until the stream ends (or Ctrl-C). `dog` must be connected."""
    stopped_early = False  # this utterance already stopped the dog from a partial result
    async for h in heard:
        if not h.final:
            if not stopped_early and wants_stop(h.text):
                dog.stop(source="voice")
                stopped_early = True
                say(f"  ... '{h.text}' -> STOP (early)")
            continue
        action = parse(h.text, wake)
        if action is None:
            hint = f" (start with '{wake}')" if wake and parse(h.text) else ""
            say(f"heard '{h.text}': not a command{hint}")
        elif action.is_stop and stopped_early:
            say(f"heard '{h.text}' -> stop (already stopped)")
        else:
            execute(dog, action)
            say(f"heard '{h.text}' -> {action.label}")
        stopped_early = False
