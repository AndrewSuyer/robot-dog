"""Voice commands: phrase parsing (pure) and, if the model is installed, real recognition.

The recognition test speaks with espeak-ng (a robot voice, US English) into a WAV file and runs
the real Vosk model on it: an end-to-end check without a microphone. It is skipped until
`just voice-model` has downloaded the model.
"""

import asyncio
import shutil
import subprocess

import pytest

from robodog.dog.commands import Motion, Trick
from robodog.voice.commands import (
    PHRASES,
    STOP,
    grammar,
    parse,
    parse_alternatives,
    wants_stop,
)
from robodog.voice.listen import DEFAULT_MODEL


def test_owner_examples():
    assert parse("sit").trick is Trick.SIT_DOWN
    assert parse("pee").trick is Trick.URINATE
    assert parse("shut up") is STOP


def test_stop_always_wins_and_longest_phrase_otherwise():
    assert parse("dance no") is STOP
    assert parse("sit down").trick is Trick.SIT_DOWN
    assert parse("turn left").motion is Motion.TURN_LEFT
    assert parse("[unk] lie down").trick is Trick.GET_DOWN


def test_whole_words_only_and_unknown_is_nothing():
    assert parse("good") is None  # contains "go" but isn't "go"
    assert parse("[unk]") is None
    assert parse("") is None


def test_motions_are_short_and_safe():
    for action in PHRASES.values():
        if action.motion not in (None, Motion.STOP):
            assert 0 < action.seconds <= 3.0


def test_partial_results_trigger_stop_early():
    assert wants_stop("shut") is False
    assert wants_stop("shut up")
    assert not wants_stop("sit")


def test_grammar_lists_every_phrase_plus_unknown():
    g = grammar()
    assert g[-1] == "[unk]" and set(g[:-1]) == set(PHRASES)


needs_model = pytest.mark.skipif(
    not DEFAULT_MODEL.is_dir()
    or shutil.which("espeak-ng") is None
    or shutil.which("ffmpeg") is None,
    reason="needs `just voice-model`, espeak-ng and ffmpeg",
)


@needs_model
@pytest.mark.parametrize(
    ("spoken", "label"),
    [("sit", "sit_down"), ("pee", "urinate"), ("shut up", "stop"), ("come here", "forward 2s"),
     ("guard", "patrol"), ("roll over", "coquetry"), ("good boy", "happy")],
)  # fmt: skip
def test_spoken_command_end_to_end(tmp_path, spoken, label):
    """Robot voice -> real Vosk model (5 best guesses) -> the same choice the live runner makes."""
    from robodog.tools.voice_check import hear, speak
    from robodog.voice.listen import Recognizer

    alts = hear(lambda: Recognizer(DEFAULT_MODEL, grammar()), speak(spoken, "en-us", 150, tmp_path))
    action = parse_alternatives(list(alts))
    assert action is not None and action.label == label


@needs_model
def test_voice_check_reports_accuracy(capsys):
    from robodog.tools.voice_check import run

    assert run(["sit", "shut up"]) == 0
    assert "4/4 understood (100 %), 0 unsafe" in capsys.readouterr().out


def test_choosing_between_the_recognisers_guesses():
    # the guess whose phrase covers everything heard beats a partial match
    assert parse_alternatives(["hi it", "fight"]).trick is Trick.KUNGFU
    # a half-heard walk ("go" + "dog") doesn't walk
    assert parse_alternatives(["go dog", "good boy"]) is None
    # a stop in the top two guesses wins, and stopping never waits for better guesses
    assert parse_alternatives(["[unk]", "[unk] no", "dance"]) is STOP
    # walking only from the top guess; tricks may come from lower ones
    assert parse_alternatives(["[unk]", "left"]) is None
    assert parse_alternatives(["[unk]", "beg"]).trick is Trick.BLESSING
    assert parse_alternatives(["left"]).motion is Motion.TURN_LEFT
    assert parse_alternatives([]) is None


async def test_run_voice_drives_the_sim_dog():
    """Scripted 'speech' through the real runner into the simulator."""
    from robodog.clock import SimClock
    from robodog.sim.dog_model import DogModel
    from robodog.sim.sim_dog import SimDog
    from robodog.voice.listen import Heard
    from robodog.voice.run import run_voice

    clock = SimClock()
    dog = SimDog(model=DogModel(), clock=clock)
    issued, said = [], []
    dog.add_listener(issued.append)

    async def speech():
        yield Heard("come", final=False)
        yield Heard("come here", final=True)
        await clock.sleep(0.5)
        assert dog.motion is Motion.FORWARD
        yield Heard("shut", final=False)
        yield Heard("shut up", final=False)  # partial: stops immediately
        assert dog.motion is Motion.STOP
        yield Heard("shut up", final=True)  # no second stop
        yield Heard("[unk]", final=True)
        yield Heard("sit", final=True)

    async with dog:
        await run_voice(dog, speech(), say=said.append)
    voice = [c for c in issued if c.source == "voice"]
    assert [getattr(c.kind, "value", c.kind) for c in voice] == ["forward", "stop", "sit_down"]
    assert voice[0].hold == 2.0
    assert any("not a command" in s for s in said)


async def test_echo_guard_ignores_the_dogs_own_sounds_but_not_stop():
    """H32: after a trick, its music must not be taken as the next command; 'stop' still is."""
    from robodog.clock import SimClock
    from robodog.sim.dog_model import DogModel
    from robodog.sim.sim_dog import SimDog
    from robodog.voice.listen import Heard
    from robodog.voice.run import run_voice

    clock = SimClock()
    dog = SimDog(model=DogModel(), clock=clock)
    issued, said = [], []
    dog.add_listener(issued.append)

    async def speech():
        yield Heard("dance", final=True)
        await clock.sleep(2.0)
        yield Heard("come here", final=True)  # the dog's music, misheard: ignored
        yield Heard("stop", final=True)  # always obeyed
        yield Heard("come here", final=True)  # stop ended the guard
        await clock.sleep(0.5)
        yield Heard("sit", final=True)
        await clock.sleep(9.0)
        yield Heard("come here", final=True)  # guard over

    async with dog:
        await run_voice(dog, speech(), say=said.append, echo_guard=8.0)
    voice = [getattr(c.kind, "value", c.kind) for c in issued if c.source == "voice"]
    assert voice == ["dance", "stop", "forward", "sit_down", "forward"]
    assert sum("ignored while the dog performs" in s for s in said) == 1


def test_wake_word_gates_everything_but_stop():
    assert parse("sit", wake="atlas") is None
    assert parse("atlas sit", wake="atlas").trick is Trick.SIT_DOWN
    assert parse("shut up", wake="atlas") is STOP  # stopping never needs the wake word
    assert grammar("Atlas")[-2:] == ["atlas", "[unk]"]


@needs_model
def test_wake_word_end_to_end(tmp_path):

    raw, wav = tmp_path / "raw.wav", tmp_path / "say.wav"
    subprocess.run(
        ["espeak-ng", "-v", "en-us", "-s", "150", "-w", str(raw), "atlas pee"], check=True
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "16000", "-ac", "1",
         "-sample_fmt", "s16", str(wav)],
        check=True,
    )  # fmt: skip
    from robodog.tools.voice_check import hear
    from robodog.voice.listen import Recognizer

    alts = hear(lambda: Recognizer(DEFAULT_MODEL, grammar("atlas")), wav)
    action = parse_alternatives(list(alts), wake="atlas")
    assert action is not None and action.trick is Trick.URINATE, alts


async def test_show_off_runs_the_routine_and_stop_cancels_it():
    from robodog.clock import SimClock
    from robodog.sim.dog_model import DogModel
    from robodog.sim.sim_dog import SimDog
    from robodog.voice.listen import Heard
    from robodog.voice.run import run_voice

    clock = SimClock()
    dog = SimDog(model=DogModel(), clock=clock)
    issued, said = [], []
    dog.add_listener(issued.append)

    async def speech():
        yield Heard("show off", final=True)
        await clock.sleep(8.0)  # lights, then greeting
        assert any(c.source == "show" for c in issued)
        assert not any(getattr(c.kind, "value", "") == "forward" for c in issued)  # no walking
        yield Heard("stop", final=False)
        n = len(issued)
        await clock.sleep(30.0)
        assert all(c.source != "show" for c in issued[n:])  # the routine really ended

    async with dog:
        await run_voice(dog, speech(), say=said.append)
    assert parse("do your tricks").show
    assert any("show:" in s for s in said)


def test_owner_new_examples_guard_and_shake_buttocks():
    from robodog.voice.commands import ROUTINES

    assert parse("guard").trick is Trick.PATROL
    assert parse("shake buttocks").routine == "wiggle"  # not "shake" (= give paw)
    assert parse("shake").trick is Trick.GREET
    assert parse("good boy").routine == "happy" and parse("good") is None
    assert parse("go to sleep").trick is Trick.GET_DOWN  # longest phrase, not "go"
    assert parse("leave it") is STOP and parse("wait") is STOP
    for name in {a.routine for a in PHRASES.values() if a.routine}:
        assert name in ROUTINES
        walks = [s for s in ROUTINES[name] if s[0] == "move"]
        assert all(0 < s[2] <= 3.0 for s in walks)


def test_common_dog_phrases_all_do_something():
    said_to_dogs = [
        "sit", "stay", "come here", "lie down", "roll over", "play dead", "shake", "paw",
        "high five", "speak", "fetch", "heel", "beg", "spin", "good boy", "bad boy",
        "go to bed", "let's go", "wag your tail", "treat", "leave it", "drop it",
    ]  # fmt: skip
    assert [p for p in said_to_dogs if parse(p) is None] == []


@pytest.mark.skipif(not DEFAULT_MODEL.is_dir(), reason="needs `just voice-model`")
def test_every_phrase_word_is_in_the_model_vocabulary(capfd):
    """Vosk silently drops grammar words it doesn't know (it only logs a warning)."""
    import json

    from vosk import KaldiRecognizer, Model, SetLogLevel

    SetLogLevel(0)
    KaldiRecognizer(Model(str(DEFAULT_MODEL)), 16000, json.dumps(grammar("atlas")))
    SetLogLevel(-1)
    assert "missing in vocabulary" not in capfd.readouterr().err


async def test_shake_buttocks_wiggles_and_stop_ends_it():
    from robodog.clock import SimClock
    from robodog.sim.dog_model import DogModel
    from robodog.sim.sim_dog import SimDog
    from robodog.voice.listen import Heard
    from robodog.voice.run import run_voice

    clock = SimClock()
    dog = SimDog(model=DogModel(), clock=clock)
    issued = []
    dog.add_listener(issued.append)

    async def speech():
        yield Heard("shake buttocks", final=True)
        await asyncio.sleep(0)  # let the routine task start before simulated time moves
        await clock.sleep(1.0)
        yield Heard("stop", final=True)
        n = len(issued)
        await clock.sleep(5.0)
        assert all(c.source != "voice" or c.kind is Motion.STOP for c in issued[n:])

    async with dog:
        await run_voice(dog, speech(), say=lambda _: None)
    kinds = [getattr(c.kind, "value", c.kind) for c in issued if c.source == "voice"]
    assert kinds[:2] == ["turn_left", "turn_right"]  # (SimClock time is coarse here)
    assert kinds[-1] == "stop"


def test_voice_cheat_sheet_is_up_to_date():
    from pathlib import Path

    from robodog.voice.commands import cheat_sheet

    sheet = Path(__file__).resolve().parents[1] / "docs" / "voice-commands.md"
    assert sheet.read_text() == cheat_sheet(), "run `just voice-sheet`"


def test_native_apps_voice_tables_are_up_to_date():
    from robodog.voice import export

    for path in export.TARGETS:
        assert path.read_text() == export.text(), "run `just voice-export`"


def test_nothing_unrecognised_may_move_the_dog():
    from robodog.voice.commands import parse_alternatives

    # chatter: "let's watch a movie" came out as "left [unk]"
    got = parse_alternatives(["left [unk]"])
    assert got is None or got.motion is None
    assert parse_alternatives(["[unk] come here"]) is None
    assert parse_alternatives(["come here"]).motion is not None  # a clean command still walks
    assert parse_alternatives(["[unk] sit"]).label == "sit_down"  # tricks may have extra words
    assert parse_alternatives(["[unk] stop"]).is_stop  # and stopping always works


def test_usb_mic_audio_is_converted_to_16k_mono():
    """The X3's microphone records 48 kHz stereo; Vosk needs 16 kHz mono."""
    import numpy as np

    from robodog.voice.listen import to_16k_mono

    t = np.arange(4800) / 48000  # 0.1 s
    tone = (8000 * np.sin(2 * np.pi * 440 * t)).astype(np.int16)
    stereo = np.stack([tone, tone], axis=1).tobytes()
    out = np.frombuffer(to_16k_mono(stereo, 48000, 2), dtype=np.int16)
    assert len(out) == 1600
    expected = 8000 * np.sin(2 * np.pi * 440 * np.arange(1600) / 16000)
    assert np.max(np.abs(out - expected)) < 100
    assert to_16k_mono(tone[:160].tobytes(), 16000, 1) == tone[:160].tobytes()


def test_find_input_picks_the_first_matching_microphone():
    import pytest

    from robodog.voice.listen import find_input

    devices = [
        {"name": "HDA Intel PCH: ALC295 Analog (hw:0,0)", "max_input_channels": 2},
        {"name": "Insta360 X3: USB Audio (hw:2,0)", "max_input_channels": 0},  # output only
        {"name": "Insta360 X3: USB Audio (hw:2,1)", "max_input_channels": 2},
        {"name": "Insta360 X3 Analog Stereo", "max_input_channels": 2},
    ]
    assert find_input("x3", devices) == 2
    assert find_input("alc295", devices) == 0
    with pytest.raises(RuntimeError, match="webcam mode"):
        find_input("x3", devices[:2])
