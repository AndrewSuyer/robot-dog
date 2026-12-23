"""Spoken phrases → dog actions. Pure data and string matching, no audio here.

Goal (PROJECT.md, added by the owner 2026-12-23): "Listen to voice commands (e.g. 'sit',
'pee', 'shut up!')". The recogniser (`robodog.voice.listen`) is told to expect *only* these
phrases (a "grammar"), which makes a small offline model fast and accurate: it picks the
closest phrase from a short list instead of transcribing free speech.

Trick names follow what the owner saw each trick do (H25, `data/sessions/20261223T201753Z.jsonl`):
coquetry = lies down and waves its legs in the air ("roll over"); blessing = sits back and
paws the air ("beg"). Safety words ("stop", "shut up", "no", ...) always win and also act on
*partial* results, so the dog stops before the speaker has finished the sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

from robodog.dog.commands import Motion, Trick


@dataclass(frozen=True)
class VoiceAction:
    label: str
    trick: Trick | None = None
    motion: Motion | None = None
    seconds: float = 0.0  # how long a motion lasts (the driver's deadman enforces it)
    show: bool = False  # run the demo routine (robodog.demo.show); any new command ends it

    @property
    def is_stop(self) -> bool:
        return self.motion is Motion.STOP


STOP = VoiceAction("stop", motion=Motion.STOP)


def _t(trick: Trick) -> VoiceAction:
    return VoiceAction(trick.value, trick=trick)


def _m(motion: Motion, seconds: float) -> VoiceAction:
    return VoiceAction(f"{motion.value} {seconds:g}s", motion=motion, seconds=seconds)


PHRASES: dict[str, VoiceAction] = {
    # safety first
    "stop": STOP,
    "shut up": STOP,
    "be quiet": STOP,
    "quiet": STOP,
    "stay": STOP,
    "freeze": STOP,
    "no": STOP,
    # tricks
    "sit": _t(Trick.SIT_DOWN),
    "sit down": _t(Trick.SIT_DOWN),
    "lie down": _t(Trick.GET_DOWN),
    "down": _t(Trick.GET_DOWN),
    "pee": _t(Trick.URINATE),
    "go potty": _t(Trick.URINATE),
    "hello": _t(Trick.GREET),
    "say hi": _t(Trick.GREET),
    "wave": _t(Trick.GREET),
    "dance": _t(Trick.DANCE),
    "hand stand": _t(Trick.HANDSTAND),
    "push up": _t(Trick.PUSH_UP),
    "push ups": _t(Trick.PUSH_UP),
    "swim": _t(Trick.SWIM),
    "kung fu": _t(Trick.KUNGFU),
    "patrol": _t(Trick.PATROL),
    "roll over": _t(Trick.COQUETRY),
    "beg": _t(Trick.BLESSING),
    "sing": _t(Trick.MUSIC),
    "music": _t(Trick.MUSIC),
    "lights": _t(Trick.LIGHT),
    # walking (short, so a misheard word can't send the dog far)
    "come here": _m(Motion.FORWARD, 2.0),
    "come": _m(Motion.FORWARD, 2.0),
    "forward": _m(Motion.FORWARD, 2.0),
    "go": _m(Motion.FORWARD, 2.0),
    "back up": _m(Motion.BACKWARD, 1.5),
    "back": _m(Motion.BACKWARD, 1.5),
    "turn left": _m(Motion.TURN_LEFT, 1.0),
    "left": _m(Motion.TURN_LEFT, 1.0),
    "turn right": _m(Motion.TURN_RIGHT, 1.0),
    "right": _m(Motion.TURN_RIGHT, 1.0),
    "spin": _m(Motion.TURN_LEFT, 3.0),
    "show off": VoiceAction("demo show (tricks only)", show=True),
    "do your tricks": VoiceAction("demo show (tricks only)", show=True),
}

UNKNOWN = "[unk]"  # Vosk's "something else was said" token


def grammar(wake: str | None = None) -> list[str]:
    """The phrase list handed to the recogniser (Vosk accepts any sequence of these)."""
    return [*PHRASES, *([wake.lower()] if wake else []), UNKNOWN]


def parse(text: str, wake: str | None = None) -> VoiceAction | None:
    """Best action for a recognised utterance: any stop phrase wins, else the longest phrase.

    Matches whole words only ("go" doesn't fire on "good"); the order phrases are spoken in
    doesn't matter, since an utterance normally holds one command.

    With a `wake` word (e.g. "atlas"), everything except stopping needs it in the same
    utterance ("atlas sit"). That keeps the dog's own music, or a TV, from giving commands.
    Stop phrases never need it: stopping must always be easy.
    """
    words = text.lower().replace(UNKNOWN, " ").split()
    padded = f" {' '.join(words)} "
    found = [p for p in PHRASES if f" {p} " in padded]
    if not found:
        return None
    stops = [p for p in found if PHRASES[p].is_stop]
    if stops:
        return STOP
    if wake and f" {wake.lower()} " not in padded:
        return None
    return PHRASES[max(found, key=len)]


def wants_stop(partial_text: str) -> bool:
    """For partial (still-being-spoken) results: react to safety words immediately."""
    action = parse(partial_text)
    return action is not None and action.is_stop
