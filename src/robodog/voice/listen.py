"""Offline speech recognition for dog commands (Vosk + the laptop microphone).

Why Vosk: it runs entirely on the laptop (no cloud, no account, works without internet,
which matters when the laptop is on a camera's Wi-Fi), its small English model is ~40 MB, and
it accepts a *grammar*: a short list of allowed phrases. With a grammar it only has to choose
between ~40 phrases, which is fast (well under real time on a laptop CPU) and robust.

Model: `vosk-model-small-en-us-0.15`, downloaded by `just voice-model` into `models/vosk/`
(git-ignored; sha256 pinned in the justfile). Audio: 16 kHz mono 16-bit, the model's rate.
"""

from __future__ import annotations

import asyncio
import json
import queue
import wave
from collections.abc import AsyncIterator, Iterable
from dataclasses import dataclass
from pathlib import Path

from robodog.voice.commands import grammar

REPO_ROOT = Path(__file__).resolve().parents[3]  # editable install: src/robodog/voice/..
DEFAULT_MODEL = REPO_ROOT / "models" / "vosk" / "vosk-model-small-en-us-0.15"
SAMPLE_RATE = 16000
# Final results carry this many guesses. Picking the best-covering one (commands.parse_
# alternatives) halved the mistakes in the espeak-ng sweep (`robodog voice-check`).
ALTERNATIVES = 5


@dataclass(frozen=True)
class Heard:
    text: str
    final: bool  # False = partial result while the person is still speaking
    alternatives: tuple[str, ...] = ()  # final results: the recogniser's best guesses, best first


class Recognizer:
    """Feed raw 16-bit mono PCM; get partial and final results back."""

    def __init__(self, model_path: Path = DEFAULT_MODEL, phrases: Iterable[str] | None = None):
        import vosk

        if not Path(model_path).is_dir():
            raise FileNotFoundError(
                f"speech model not found at {model_path}. Run `just voice-model` once "
                "(downloads ~40 MB)."
            )
        vosk.SetLogLevel(-1)
        self._model = vosk.Model(str(model_path))
        self._phrases = list(phrases) if phrases is not None else grammar()
        self._rec = vosk.KaldiRecognizer(self._model, SAMPLE_RATE, json.dumps(self._phrases))
        self._rec.SetMaxAlternatives(ALTERNATIVES)
        self._last_partial = ""

    @staticmethod
    def _final(result: str) -> Heard | None:
        data = json.loads(result)
        # (the top guess can be empty, "nothing said", while the next ones hold words)
        alts = tuple(t for a in data.get("alternatives", []) if (t := a.get("text", "")))
        text = alts[0] if alts else data.get("text", "")
        return Heard(text, final=True, alternatives=alts) if text else None

    def feed(self, pcm: bytes) -> Heard | None:
        if self._rec.AcceptWaveform(pcm):
            self._last_partial = ""
            return self._final(self._rec.Result())
        partial = json.loads(self._rec.PartialResult()).get("partial", "")
        if partial and partial != self._last_partial:
            self._last_partial = partial
            return Heard(partial, final=False)
        return None

    def flush(self) -> Heard | None:
        return self._final(self._rec.FinalResult())


def recognize_wav(
    path: Path, model_path: Path = DEFAULT_MODEL, phrases: Iterable[str] | None = None
) -> list[str]:
    """Final texts for a 16 kHz mono 16-bit WAV file (used by tests)."""
    return [h.text for h in hear_wav(path, model_path, phrases)]


def hear_wav(
    path: Path, model_path: Path = DEFAULT_MODEL, phrases: Iterable[str] | None = None
) -> list[Heard]:
    """Final results (with the recogniser's alternative guesses) for a 16 kHz mono WAV."""
    rec = Recognizer(model_path, phrases)
    out: list[Heard] = []
    with wave.open(str(path), "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (SAMPLE_RATE, 1, 2):
            raise ValueError(f"{path}: need 16 kHz mono 16-bit WAV")
        while chunk := w.readframes(4000):
            h = rec.feed(chunk)
            if h and h.final:
                out.append(h)
    h = rec.flush()
    if h:
        out.append(h)
    return out


async def microphone(
    model_path: Path = DEFAULT_MODEL,
    device: int | str | None = None,
    phrases: Iterable[str] | None = None,
) -> AsyncIterator[Heard]:
    """Yield what the microphone hears, forever. Audio arrives in 0.1 s blocks."""
    import sounddevice as sd

    rec = Recognizer(model_path, phrases)
    blocks: queue.Queue[bytes] = queue.Queue()

    def on_audio(indata, frames, time_info, status) -> None:  # runs on PortAudio's thread
        blocks.put(bytes(indata))

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=SAMPLE_RATE // 10,
        dtype="int16",
        channels=1,
        device=device,
        callback=on_audio,
    ):
        while True:
            try:  # short timeout so Ctrl-C / cancellation is never stuck in the thread
                pcm = await asyncio.to_thread(blocks.get, True, 0.2)
            except queue.Empty:
                continue
            heard = rec.feed(pcm)
            if heard is not None:
                yield heard
