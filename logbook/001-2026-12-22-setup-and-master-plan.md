# 001: Setup and master plan

2026-12-22 · session length: ~20 min · author: Claude

## What I did
- Read `PROJECT.md` and the three hardware dossiers (dog, action cam, dash cam).
- Surveyed the laptop: Framework i7-1360P, 30 GB RAM, Intel Iris Xe (no CUDA), Intel AX210
  (Wi-Fi 6E + Bluetooth 5.3), NixOS 26.05. User is in `dialout` (serial devices, useful for
  ESP32 later). BlueZ is running and powered.
- **Flake:** filled in the dev shell: Python 3.13, uv, ruff, just, ffmpeg (incl. ffplay),
  v4l-utils, usbutils, bluez, nmap, iw, tshark, netcat, jadx, apktool, adb, binwalk. Exported
  `LD_LIBRARY_PATH` for prebuilt wheels and pinned uv to the Nix Python (ADR 0001). Fixed
  deprecated `xorg.*` attribute names.
- **Python project** `robodog` (uv, hatchling, src layout) with `bleak` + `numpy`, pytest,
  ruff. 27 tests pass, lint clean.
- **First tools:**
  - `robodog ble-scan / ble-diff / ble-inspect`: record BLE advertisements to JSON, find the
    device that appears when the dog is switched on, dump its GATT table. Smoke-tested:
    the laptop sees ~22 nearby BLE devices without root.
  - `robodog.dog.protocols.rapidpower`: encoder/decoder for the leading hypothesis protocol,
    checked against the two published example packets.
- **Repo restructure:** hardware dossiers moved to `docs/hardware/` (PROJECT.md links
  updated); added `docs/MASTER_PLAN.md`, `docs/hardware-questions.md`, `docs/decisions/`
  (ADRs 0001-0003), `logbook/`, `CLAUDE.md`, `README.md`, `justfile`, `.gitignore`.

## Decisions and why
- **Python everywhere** (except possible ESP32 firmware): BLE, video, sim, ML and web all have
  strong Python libraries, and one language is easier to learn from.
- **Sim-first via interfaces:** the hardware is unverified and the human is part-time, so
  every layer above the drivers gets built and tested against simulators (ADR 0002).
- **Added goal G7, external-camera ground truth:** the dog has no sensors and slips. An ArUco
  marker on its back seen by a fixed camera gives position and heading. I think this is the
  key enabler for accurate turns, for calibrating the simulator, and for collecting ML data.
- **Dash cam = fixed room camera, action cam = candidate on-dog camera.** The dash cam needs
  constant 5 V and has a tiny battery; the action cam is light and battery powered.
- **Found a constraint the dossiers didn't mention:** the laptop has one Wi-Fi card, so
  joining a camera's hotspot cuts the internet (and my session). Suggested Ethernet or a USB
  Wi-Fi adapter (H0) and planned offline probe scripts in the meantime.

## Next
1. **Solo:** download the FENG MA APK and decompile it with jadx, looking for UUIDs and command
   bytes. Highest-value task that needs no human.
2. Build `DogDriver` + `SimDog` + keyboard teleop against the sim (Phase 2).
3. Write the offline Wi-Fi camera probe script for H5.

## Blocked on the human
H0 quick questions, H1 BLE on/off scan, H2 photos, H3/H4 action cam USB/Wi-Fi checks.
See `docs/hardware-questions.md`.
