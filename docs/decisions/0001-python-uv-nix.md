# 0001: Python + uv on top of a Nix flake dev shell

Date: 2026-12-22 · Status: Accepted

## Context
The owner requires declarative, reproducible dependencies (`nix develop` plus language package
managers). The work spans BLE, network protocols, video, simulation, ML and a web UI.

## Decision
- **Python 3.13** for everything above firmware: best libraries for BLE (`bleak`), video
  (OpenCV, PyAV/ffmpeg), simulation (NumPy, MuJoCo), ML (PyTorch, ONNX Runtime, MediaPipe) and
  web backends (FastAPI). One language keeps the code easy to learn from.
- **uv** manages Python packages (`pyproject.toml` + `uv.lock`). **Nix** provides the
  interpreter and system tools (ffmpeg, bluez, nmap, jadx, ...). uv is told to use the Nix
  Python and never download its own.
- Prebuilt manylinux wheels need common shared libraries that NixOS doesn't put in `/usr/lib`;
  the dev shell exports `LD_LIBRARY_PATH` with exactly those libraries.
- `just` is the task runner, so common commands are discoverable with `just --list`.

## Consequences
- Fast iteration (`uv add` takes seconds) and exact pinning through `uv.lock` and `flake.lock`.
- A wheel that needs a library not in the list will fail at import time: add the library to
  `wheelLibs` in `flake.nix`.
- Firmware (if we ever need ESP32) will bring its own toolchain into the flake at that point.
