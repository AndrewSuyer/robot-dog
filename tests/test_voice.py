"""Voice commands: phrase parsing (pure) and, if the model is installed, real recognition.

The recognition test speaks with espeak-ng (a robot voice, US English) into a WAV file and runs
the real Vosk model on it: an end-to-end check without a microphone. It is skipped until
`just voice-model` has downloaded the model.
"""

import shutil
import subprocess

import pytest

from robodog.dog.commands import Motion, Trick
from robodog.voice.commands import PHRASES, STOP, grammar, parse, wants_stop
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
    [("sit", "sit_down"), ("pee", "urinate"), ("shut up", "stop"), ("come here", "forward 2s")],
)
def test_spoken_command_end_to_end(tmp_path, spoken, label):
    from robodog.voice.listen import recognize_wav

    raw, wav = tmp_path / "raw.wav", tmp_path / "say.wav"
    subprocess.run(["espeak-ng", "-v", "en-us", "-s", "150", "-w", str(raw), spoken], check=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "16000", "-ac", "1",
         "-sample_fmt", "s16", str(wav)],
        check=True,
    )  # fmt: skip
    action = parse(" ".join(recognize_wav(wav)))
    assert action is not None and action.label == label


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


def test_wake_word_gates_everything_but_stop():
    assert parse("sit", wake="atlas") is None
    assert parse("atlas sit", wake="atlas").trick is Trick.SIT_DOWN
    assert parse("shut up", wake="atlas") is STOP  # stopping never needs the wake word
    assert grammar("Atlas")[-2:] == ["atlas", "[unk]"]


@needs_model
def test_wake_word_end_to_end(tmp_path):
    from robodog.voice.listen import recognize_wav

    raw, wav = tmp_path / "raw.wav", tmp_path / "say.wav"
    subprocess.run(
        ["espeak-ng", "-v", "en-us", "-s", "150", "-w", str(raw), "atlas pee"], check=True
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "16000", "-ac", "1",
         "-sample_fmt", "s16", str(wav)],
        check=True,
    )  # fmt: skip
    text = " ".join(recognize_wav(wav, phrases=grammar("atlas")))
    assert parse(text, wake="atlas").trick is Trick.URINATE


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
