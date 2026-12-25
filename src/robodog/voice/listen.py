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


# Names the owner can type for --device. The X3 in webcam mode is also a USB microphone
# (its lsusb shows an Audio class interface; H27 probe 2026-12-24) whose name contains this.
DEVICE_ALIASES = {"x3": "Insta360"}


def find_input(name: str, devices) -> int:
    """The first input device whose name contains `name` (or its alias), case ignored.

    sounddevice itself refuses a name that matches several devices, which a USB microphone
    can (e.g. its raw ALSA device and a PipeWire one).
    """
    want = DEVICE_ALIASES.get(name.lower(), name).lower()
    for i, d in enumerate(devices):
        if d["max_input_channels"] > 0 and want in d["name"].lower():
            return i
    hint = " Is the X3 plugged in, in webcam mode?" if name.lower() == "x3" else ""
    raise RuntimeError(f"no microphone called {name!r}.{hint} (list: python -m sounddevice)")


def to_16k_mono(pcm: bytes, rate: int, channels: int) -> bytes:
    """int16 audio at any rate/channel count -> 16 kHz mono int16, as Vosk wants it.

    USB microphones like the X3's usually only record at 48 kHz (often in stereo).
    Linear interpolation is plenty for speech recognition.
    """
    import numpy as np

    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if channels > 1:
        x = x.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE and len(x):
        n = round(len(x) * SAMPLE_RATE / rate)
        x = np.interp(np.arange(n) * (rate / SAMPLE_RATE), np.arange(len(x)), x)
    return np.clip(np.round(x), -32768, 32767).astype(np.int16).tobytes()


async def stream_audio(
    url: str, model_path: Path = DEFAULT_MODEL, phrases: Iterable[str] | None = None
) -> AsyncIterator[Heard]:
    """Like `microphone`, but the sound track of a network stream (rtsp:// or rtmp://).

    For the X3 on the dog: the Insta360 app's wireless live stream, relayed by
    `just x3-rtmp` as rtsp://127.0.0.1:8554/dog. ffmpeg decodes the sound to 16 kHz mono.
    """
    rec = Recognizer(model_path, phrases)
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    if url.startswith("rtsp://"):
        args += ["-rtsp_transport", "tcp"]
    args += ["-i", url, "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE)
    try:
        while chunk := await proc.stdout.read(SAMPLE_RATE // 5):  # ~0.1 s of audio
            heard = rec.feed(chunk)
            if heard is not None:
                yield heard
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


async def microphone(
    model_path: Path = DEFAULT_MODEL,
    device: int | str | None = None,
    phrases: Iterable[str] | None = None,
) -> AsyncIterator[Heard]:
    """Yield what the microphone hears, forever. Audio arrives in 0.1 s blocks.

    `device`: None (the system default), a number or part of a name from
    `python -m sounddevice`, ``x3`` for the Insta360 X3's microphone (USB webcam mode), or a
    stream URL (rtsp://, rtmp://) to listen to its sound track (`stream_audio`).
    """
    if isinstance(device, str) and device.startswith(("rtsp://", "rtmp://")):
        async for heard in stream_audio(device, model_path, phrases):
            yield heard
        return
    import sounddevice as sd

    if isinstance(device, str):
        device = int(device) if device.isdigit() else find_input(device, sd.query_devices())
    info = sd.query_devices(device, "input")
    # The default device (PipeWire/Pulse) converts for us; a raw USB mic may refuse 16 kHz.
    try:
        sd.check_input_settings(device=device, samplerate=SAMPLE_RATE, channels=1, dtype="int16")
        rate, channels = SAMPLE_RATE, 1
    except sd.PortAudioError:
        rate = int(info["default_samplerate"])
        channels = min(2, int(info["max_input_channels"]))
    if device is not None:
        print(f"microphone: {info['name']} ({rate} Hz, {channels} ch)", flush=True)

    rec = Recognizer(model_path, phrases)
    blocks: queue.Queue[bytes] = queue.Queue()

    def on_audio(indata, frames, time_info, status) -> None:  # runs on PortAudio's thread
        data = bytes(indata)
        if rate != SAMPLE_RATE or channels != 1:
            data = to_16k_mono(data, rate, channels)
        blocks.put(data)

    with sd.RawInputStream(
        samplerate=rate,
        blocksize=rate // 10,
        dtype="int16",
        channels=channels,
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
