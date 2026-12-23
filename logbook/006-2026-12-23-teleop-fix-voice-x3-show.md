# 006 · 2026-12-23 · Teleop fix, voice commands, Insta360 X3, demo show

The owner left me an hour of software work. Requests: an X3 dossier, a dog demo, Round 5
questions (including H22), fix the pulsing teleop, and the new goal of voice commands.

## Round 4 results (owner)
- **H23:** the dash cam showed nothing over USB-C even with a cable known to carry data. The
  port is probably power-only.
- **H24:** leg poses had no effect.
- **H25:** all 15 tricks worked. The owner's descriptions are now in the protocol doc.
- **H26:** photos.
  - The action cam has **no HDMI socket** (micro-USB and microSD only), and its modes are
    video, photo, voice recorder and playback.
  - The dash cam has an **AV** 3.5 mm jack (out or rear-camera in: unknown), and its version
    is `7675-M70-8340 20260521 V1.0`; a search found nothing for it.
- PROJECT.md: the owner added **voice commands** as a goal, now G10 in the master plan.

## Done
- **Teleop pulsing (owner complaint): root cause and fix.**
  - The recording `20261223T200409Z.jsonl` shows forward, stop, forward, stop every ~30 ms:
    the terminal auto-repeats a held key, and "same arrow again = stop" toggled on every
    repeat.
  - A repeated arrow now just renews the motion. A regression test is added.
  - The web dashboard was fine: browsers report key releases.
- **Insta360 X3** (owner's camera; ADR 0005 updated: primary camera).
  - Dossier `docs/hardware/insta360-x3.md`, covering three routes:
    1. USB webcam mode (try first; no Wi-Fi, no card);
    2. the Wi-Fi preview over the phone app's protocol (192.168.42.1:6666, 1440×720);
    3. the official SDK (USB-only on desktop; no OSC preview).
  - `camera/panorama.py`: equirect / dual-fisheye → virtual pinhole views, with a round-trip
    test.
  - `robodog x3-probe` + `tools/x3_preview.py`, the owner-run Wi-Fi probe:
    - The `insta360` PyPI package pins opencv<5, so it runs in its own PEP 723 env.
    - My attempt to run that third-party package was **blocked by the permission system**, so
      the probe is written from its README only, marked [Unverified], and left for the owner
      to run (H28). The H28 task says so plainly.
    - The PyPI page itself was unreadable (bot challenge); the PyPI JSON API worked.
  - `wifi.camera_network(allow_offline=True)`, only for owner-run probes.
- **Voice commands (G10).**
  - Vosk small English model (sha256-pinned, `just voice-model`, git-ignored `models/vosk/`).
  - A fixed list of ~40 phrases. Stop words act on partial results.
  - `robodog voice`, `just voice-sim` / `voice-dog`.
  - flake: portaudio, espeak-ng.
  - End-to-end tests synthesise speech with espeak-ng and run the real model on it.
  - Findings:
    - British-voiced "dance" failed and US-voiced passed. Real voices will differ (H32).
    - "dance now" was heard as "no", which stops the dog. That is a safe failure.
- **Demo:** `robodog show` (`just show` / `show-sim`), a 10-step narrated routine using only
  confirmed commands. It ran start to finish in the real-time sim (67 s).
- **On-dog programming decoded** (`Program2Activity`):
  - flag 0x02, then 0x02|step for 200 ms per step;
  - zeros = execute; Stop = delete;
  - new byte-16 values: 22 speed, 64 rotate right, 128 rotate left.
  - Implemented as `FengmaDog.record_program/run_program` and `dog-test --plan program` (H31).
  - The leg screen most likely belongs to another product.
- Round 5 hardware tasks H27, H30, H22, H32, H31, H28, H29.

## State
- 192 tests pass; lint clean.

## Next
- Make the X3 usable the moment H27 works: a reframing `CameraSource`, and
  dashboard/tracker wiring.

## Blocked
- Live video: H27/H28.
- Calibrated speeds: H22.
