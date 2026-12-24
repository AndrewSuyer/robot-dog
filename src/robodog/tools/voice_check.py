"""`robodog voice-check`: how well does the recogniser understand every voice command?

Speaks each phrase with espeak-ng (a robot voice; US and British English), converts it to
16 kHz mono with ffmpeg, runs it through the real Vosk model with the real phrase list, and
counts how often the right action comes out. Robot voices are harder than people, so treat
the number as a floor, and use the mismatches to spot phrases that sound alike.

What it taught so far (2026-12-24): Vosk matches *word by word* within the phrase list, so
words from different phrases mix ("good dog" heard as "go dog"; "go" then walked the dog).
Using the 5 best guesses, preferring the one whose phrase covers the most words, and dropping
phrases that collide ("potty"/"party", "beg"/"wag", "settle"/"paw") took the sweep from 83 %
to the figure in the logbook.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

from robodog.voice.commands import PHRASES, grammar, parse_alternatives
from robodog.voice.listen import DEFAULT_MODEL, Recognizer

VOICES = (("en-us", 150), ("en-gb", 130))
# `--more`: faster talkers, a higher voice, a Scottish accent (found "stand still" -> "stand tail")
MORE_VOICES = (("en-us", 190), ("en-gb", 180), ("en-us+f3", 150), ("en-sc", 140))


@dataclass(frozen=True)
class Miss:
    phrase: str
    voice: str
    heard: tuple[str, ...]
    got: str | None
    want: str
    unsafe: bool  # a stop phrase came out as something else, or a non-walk came out as a walk


def speak(text: str, voice: str, speed: int, folder: Path) -> Path:
    raw, wav = folder / "raw.wav", folder / "say.wav"
    subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-w", str(raw), text], check=True)
    subprocess.run(
        # 0.4 s of silence before and after, as a real microphone has: without it the
        # recogniser often misses a short first word entirely ("come", "back").
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw),
         "-af", "adelay=400:all=1,apad=pad_dur=0.4", "-ar", "16000", "-ac", "1",
         "-sample_fmt", "s16", str(wav)],
        check=True,
    )  # fmt: skip
    return wav


def hear(rec_factory, wav: Path) -> tuple[str, ...]:
    rec = rec_factory()
    with wave.open(str(wav), "rb") as w:
        pcm = w.readframes(w.getnframes())
    first = rec.feed(pcm)
    last = rec.flush()
    for h in (first, last):
        if h is not None and h.final:
            return h.alternatives or (h.text,)
    return ()


def check(
    phrases: list[str] | None = None,
    model: Path = DEFAULT_MODEL,
    voices: tuple[tuple[str, int], ...] = VOICES,
) -> tuple[int, list[Miss]]:
    """(how many phrase x voice tries, the misses)."""
    phrases = list(PHRASES) if phrases is None else phrases
    g = grammar()

    def factory() -> Recognizer:
        return Recognizer(model, g)

    misses: list[Miss] = []
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for phrase in phrases:
            want = PHRASES[phrase]
            for voice, speed in voices:
                total += 1
                alts = hear(factory, speak(phrase, voice, speed, Path(tmp)))
                got = parse_alternatives(list(alts))
                if got is None or got.label != want.label:
                    unsafe = want.is_stop or (
                        got is not None and got.motion not in (None,) and not got.is_stop
                        and want.motion is None
                    )  # fmt: skip
                    misses.append(
                        Miss(phrase, voice, alts[:3], got and got.label, want.label, unsafe)
                    )
    return total, misses


# Everyday talk near the dog that is *not* a command (`--chatter`): it must never make the
# dog move. Without a wake word it does trigger tricks (harmless, but a reason for --wake).
CHATTER = (
    "how are you today", "what's for dinner", "I'm going to the store", "let me see",
    "can you pass the salt", "where are my keys", "the weather is nice", "turn on the tv",
    "I'll be right back", "did you see that", "it's getting late", "what time is it",
    "call your mother", "that's a good idea", "go to the kitchen", "I don't know",
    "let's watch a movie", "the dog is cute", "where did I put it", "come over tomorrow",
    "good morning everyone", "thank you very much", "what are you doing", "I'm hungry",
    "open the window", "this is so funny", "hello there", "see you later",
    "can you hear me", "walk the line",
)  # fmt: skip


def chatter(wake: str | None = None) -> int:
    """Speak CHATTER; report what the dog would do. Returns how many tries would move it."""
    g = grammar(wake)
    tries = acts = moves = 0
    with tempfile.TemporaryDirectory() as tmp:
        for text in CHATTER:
            for voice, speed in VOICES + MORE_VOICES[:2]:
                tries += 1
                alts = hear(
                    lambda: Recognizer(DEFAULT_MODEL, g), speak(text, voice, speed, Path(tmp))
                )
                got = parse_alternatives(list(alts), wake)
                if got is None:
                    continue
                acts += 1
                moving = (got.motion is not None and not got.is_stop) or got.routine is not None
                moves += moving
                if moving:
                    print(f"MOVES {text!r} ({voice}): heard {list(alts[:2])} -> {got.label}")
    print(f"wake={wake}: {tries} chatter tries -> {acts} actions, {moves} moves")
    return moves


def run(phrases: list[str] | None = None, more: bool = False) -> int:
    for tool in ("espeak-ng", "ffmpeg"):
        if shutil.which(tool) is None:
            print(f"needs {tool} (it's in the nix dev shell)")
            return 1
    if not DEFAULT_MODEL.is_dir():
        print("needs the speech model: run `just voice-model` once")
        return 1
    total, misses = check(phrases, voices=VOICES + MORE_VOICES if more else VOICES)
    for m in misses:
        flag = "UNSAFE " if m.unsafe else ""
        print(f"{flag}{m.phrase!r} ({m.voice}): heard {list(m.heard)} -> {m.got}, wanted {m.want}")
    ok = total - len(misses)
    print(f"{ok}/{total} understood ({100 * ok / max(1, total):.0f} %), "
          f"{sum(m.unsafe for m in misses)} unsafe")  # fmt: skip
    return 0
