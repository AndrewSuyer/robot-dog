"""Spoken phrases → dog actions. Pure data and string matching, no audio here.

Goal (PROJECT.md, from the owner): "Listen to voice commands (e.g. 'sit', 'pee', 'shut up!',
'guard', 'shake buttocks')", plus "many common things you would say to a dog".

The recogniser (`robodog.voice.listen`) is told to expect *only* these phrases (a "grammar"),
which makes a small offline model fast and accurate: it picks the closest phrase from a list
instead of transcribing free speech.

Trick names follow what the owner saw each trick do (H25, `data/sessions/20261223T201753Z.jsonl`):
coquetry = lies down and waves its legs in the air ("roll over"); blessing = sits back and
paws the air ("beg"); patrol = walks and looks around ("guard"). The dog has no wiggle
button, so "shake buttocks" is a *routine*: quick alternating turns that swing its back end.
Safety words ("stop", "shut up", "no", ...) always win and also act on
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
    routine: str | None = None  # a short sequence from ROUTINES; any new command ends it

    @property
    def is_stop(self) -> bool:
        return self.motion is Motion.STOP


STOP = VoiceAction("stop", motion=Motion.STOP)

# A routine step: ("move", Motion, seconds) | ("trick", Trick, seconds to let it play) |
# ("wait", seconds). Routines stitch the dog's own moves into things it has no button for.
Step = tuple
_L, _R = Motion.TURN_LEFT, Motion.TURN_RIGHT
ROUTINES: dict[str, tuple[Step, ...]] = {
    # Quick left-right turns swing the dog's back end: the closest it gets to a wiggle.
    "wiggle": (("move", _L, 0.35), ("move", _R, 0.35)) * 4,
    # Praise: a short happy wiggle, then a wave of the paw.
    "happy": (("move", _L, 0.3), ("move", _R, 0.3)) * 2 + (("trick", Trick.GREET, 4.0),),
    # Walk out, turn around (about 180°, [Inferred] until H22 measures the turn rate), come back
    # and sit. Each walk is short, as for every voice command.
    "fetch": (
        ("move", Motion.FORWARD, 1.5),
        ("wait", 0.5),
        ("move", _L, 2.0),
        ("move", Motion.FORWARD, 1.5),
        ("trick", Trick.SIT_DOWN, 3.0),
    ),
}


def _t(trick: Trick) -> VoiceAction:
    return VoiceAction(trick.value, trick=trick)


def _m(motion: Motion, seconds: float) -> VoiceAction:
    return VoiceAction(f"{motion.value} {seconds:g}s", motion=motion, seconds=seconds)


def _r(name: str) -> VoiceAction:
    return VoiceAction(name, routine=name)


def _many(action: VoiceAction, *phrases: str) -> dict[str, VoiceAction]:
    return dict.fromkeys(phrases, action)


SHOW = VoiceAction("demo show (tricks only)", show=True)

# Everything someone might say to a dog, grouped by what the Atlas can actually do. Several
# phrases share one action. The owner's own examples (PROJECT.md) are "sit", "pee",
# "shut up", "guard" and "shake buttocks".
PHRASES: dict[str, VoiceAction] = {
    # safety first: any of these stops everything, even mid-sentence
    **_many(
        STOP,
        "stop",
        "shut up",
        "be quiet",
        "quiet",
        "hush",
        "stay",
        "freeze",
        "no",
        "wait",
        "leave it",
        "drop it",
    ),
    # (not "stand up": "up" alone then swallows "back up"; not "do a trick": "do a" then
    # turns "who's a good boy" into "do a good boy"; not "stand still": a fast voice became
    # "stand tail", which stops nothing. `robodog voice-check` found all three.)
    # sitting and lying
    # (not "take a seat": the recogniser then hears "sit" as "seat")
    **_many(_t(Trick.SIT_DOWN), "sit", "sit down"),
    **_many(
        _t(Trick.GET_DOWN),
        "lie down",
        "lay down",
        "down",
        "get down",
        "play dead",
        "go to sleep",
        "sleep",
        "bed time",
        "go to bed",
        "good night",
        "take a nap",
        "rest",
        "relax",
        "bad boy",
        "bad girl",
    ),
    # toilet
    **_many(
        _t(Trick.URINATE),
        "pee",
        "go pee",
        "potty",
        "go potty",
        "do your business",
        "lift your leg",
    ),
    # paw and greetings (the dog waves its front-left paw)
    **_many(
        _t(Trick.GREET),
        "hello",
        "hi",
        "say hi",
        "say hello",
        "wave",
        "shake",
        "paw",
        "give me your paw",
        "give me paw",
        "high five",
        "give me five",
        "good morning",
        "goodbye",
        "bye bye",
    ),
    # fun
    **_many(_t(Trick.DANCE), "dance", "boogie"),
    **_many(_t(Trick.HANDSTAND), "hand stand", "do a hand stand"),
    **_many(_t(Trick.PUSH_UP), "push up", "push ups", "do push ups", "exercise", "stretch"),
    **_many(_t(Trick.SWIM), "swim", "go swimming", "swimming"),
    **_many(_t(Trick.KUNGFU), "kung fu", "karate", "fight", "attack"),
    **_many(
        _t(Trick.PATROL),
        "patrol",
        "guard",
        "keep watch",
        "protect",
        "go for a walk",
    ),
    **_many(_t(Trick.COQUETRY), "roll over", "belly rub", "act cute", "be cute", "give me a kiss"),
    **_many(
        _t(Trick.BLESSING),
        "beg",
        "sit pretty",
        "say please",
        "pretty please",
        "pray",
        "treat",
        "want a treat",
        "are you hungry",
        "dinner time",
    ),
    **_many(_t(Trick.MUSIC), "sing", "sing a song", "music", "play music"),
    **_many(_t(Trick.AI), "speak", "talk to me"),
    **_many(_t(Trick.STUDY), "study", "teach me", "lesson", "school"),
    **_many(_t(Trick.LIGHT), "lights", "light", "lights on", "lights off"),
    # routines (several of the dog's moves in a row)
    **_many(
        _r("wiggle"),
        "shake buttocks",
        "shake your buttocks",
        "shake your butt",
        "shake your bottom",
        "wiggle",
        "wag your tail",
    ),
    **_many(
        _r("happy"),
        "good boy",
        "good girl",
        "who's a good boy",
        "well done",
        "celebrate",
    ),
    **_many(_r("fetch"), "fetch", "go fetch"),
    # walking (short, so a misheard word can't send the dog far)
    **_many(
        _m(Motion.FORWARD, 2.0),
        "come here",
        "come",
        "come on",
        "here boy",
        "here girl",
        "forward",
        "go",
        "walk",
        "let's go",
        "heel",
        "follow me",
    ),
    **_many(_m(Motion.BACKWARD, 1.5), "back up", "back", "go back", "backwards", "go away"),
    **_many(_m(Motion.TURN_LEFT, 1.0), "turn left", "left"),
    **_many(_m(Motion.TURN_RIGHT, 1.0), "turn right", "right"),
    **_many(_m(Motion.TURN_LEFT, 2.0), "turn around"),
    **_many(_m(Motion.TURN_LEFT, 3.0), "spin", "spin around", "chase your tail"),
    **_many(SHOW, "show off", "do your tricks", "show me what you can do"),
}

UNKNOWN = "[unk]"  # Vosk's "something else was said" token


def grammar(wake: str | None = None) -> list[str]:
    """The phrase list handed to the recogniser (Vosk accepts any sequence of these)."""
    return [*PHRASES, *([wake.lower()] if wake else []), UNKNOWN]


def match(text: str, wake: str | None = None) -> str | None:
    """The phrase a recognised utterance stands for (see `parse`), or None."""
    words = text.lower().replace(UNKNOWN, " ").split()
    padded = f" {' '.join(words)} "
    found = [p for p in PHRASES if f" {p} " in padded]
    if not found:
        return None
    stops = [p for p in found if PHRASES[p].is_stop]
    if stops:
        return max(stops, key=len)
    if wake and f" {wake.lower()} " not in padded:
        return None
    return max(found, key=len)


def parse_alternatives(alternatives: list[str], wake: str | None = None) -> VoiceAction | None:
    """Pick from the recogniser's best guesses (most likely first).

    Vosk recognises word by word, so a guess can mix words of different phrases: "good dog"
    may come out as "go dog", where only "go" is a phrase. Prefer the guess whose phrase
    covers the most of what was heard ("good boy" over "go boy"), ties going to the more
    likely guess. A stop in either of the top two guesses wins: stopping must be easy, and
    a needless stop is harmless. Moving (walks, turns, routines) needs the top guess *and* a
    phrase covering every word heard: a less likely or half-matched guess may pick a trick,
    but never moves the dog ("let's dance" once came out as "left", "good dog" as "go dog").
    Nor may anything in it be unrecognised (`[unk]`): chatter like "let's watch a movie" came
    out as "left [unk]" (the robot-voice chatter sweep, logbook 011).
    """
    best: tuple[float, int, str] | None = None
    for rank, text in enumerate(alternatives):
        phrase = match(text, wake)
        if phrase is None:
            continue
        if rank <= 1 and PHRASES[phrase].is_stop:
            return STOP
        heard = [w for w in text.lower().split() if w not in (UNKNOWN, (wake or "").lower())]
        coverage = len(phrase.split()) / max(1, len(heard))
        moves = PHRASES[phrase].motion is not None or PHRASES[phrase].routine is not None
        if moves and (rank > 0 or coverage < 1 or UNKNOWN in text.lower().split()):
            continue
        if best is None or coverage > best[0]:
            best = (coverage, rank, phrase)
    return PHRASES[best[2]] if best else None


def parse(text: str, wake: str | None = None) -> VoiceAction | None:
    """Best action for a recognised utterance: any stop phrase wins, else the longest phrase.

    Matches whole words only ("go" doesn't fire on "good"); the order phrases are spoken in
    doesn't matter, since an utterance normally holds one command.

    With a `wake` word (e.g. "atlas"), everything except stopping needs it in the same
    utterance ("atlas sit"). That keeps the dog's own music, or a TV, from giving commands.
    Stop phrases never need it: stopping must always be easy.
    """
    phrase = match(text, wake)
    return None if phrase is None else PHRASES[phrase]


def wants_stop(partial_text: str) -> bool:
    """For partial (still-being-spoken) results: react to safety words immediately."""
    action = parse(partial_text)
    return action is not None and action.is_stop


def cheat_sheet() -> str:
    """Markdown list of every phrase, grouped by what the dog does (docs/voice-commands.md)."""
    groups: dict[str, list[str]] = {}
    for phrase, action in PHRASES.items():
        groups.setdefault(action.label, []).append(f'"{phrase}"')
    lines = [
        "# Voice commands",
        "",
        "Generated from `src/robodog/voice/commands.py` (`just voice-sheet`); a test keeps it",
        "in sync. Say any phrase on the right. Stop phrases work at any time, even without the",
        "wake word and even mid-sentence. Walks are short (at most 3 s).",
        "",
        'Say walking and turning commands **on their own** ("come here", not "can you come',
        'here please"): to keep chatter from moving the dog, those need a clean phrase.',
        'Tricks are more forgiving ("please sit down" works).',
        "",
        "| The dog does | You say |",
        "|---|---|",
    ]
    lines += [f"| {label} | {', '.join(ps)} |" for label, ps in groups.items()]
    return "\n".join(lines) + "\n"
