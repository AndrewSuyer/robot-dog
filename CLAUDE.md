# CLAUDE.md: working rules for this repository

Claude owns this repository and works on it largely autonomously. The human (the owner) is a
spectator who does hardware tasks on request, has **limited hardware experience**, and wants to
**learn** from the project. Original brief: `PROJECT.md`. Plan: `docs/MASTER_PLAN.md`.

## Start of every session
1. Read the newest file in `logbook/` and the status markers in `docs/MASTER_PLAN.md`.
2. Check `docs/hardware-questions.md` and `docs/hardware/photos/` for new answers from the human.
3. `git status` / `git log --oneline -10` to see where things were left.

## Non-negotiable rules (from the owner)
- **Work autonomously.** Don't stop to ask for approval. Make the call, record why in the
  logbook (and an ADR if it's architectural), keep going. Only involve the human for physical
  tasks.
- **Time-boxed sessions:** when told to work X minutes, work at least X minutes. If the
  planned work finishes early, take the next item from the master plan.
- **Log everything.** One logbook entry per ~hour of continuous work in `logbook/`, named
  `NNN-YYYY-MM-DD-short-topic.md`. Each entry should be short: what was done, decisions and why,
  what's next, and what's blocked.
- **Reproducible:** every tool goes in `flake.nix`; every Python package goes through
  `uv add` (never `pip install`). A new machine needs only `nix develop && uv sync`.
- **Hardware requests to the human** go in `docs/hardware-questions.md` as numbered tasks
  (H1, H2, ...) with: why it matters, exact step-by-step instructions written for a beginner,
  safety notes, and what to send back. Batch them, ordered by value.

## Safety rules for hardware code
- The dog: any driver sends **Stop** first on connect and on exit (including exceptions and
  Ctrl-C). Motion commands go through a deadman timeout. Test first with the dog's legs free.
- Cameras: **never** send format/erase, delete-file, firmware-update or (Generalplus 0,3)
  power-off commands from automated code. Read-only probing first.
- Never flash or write firmware without a verified full backup and an ADR.
- Never install vendor apps on this laptop. Analyse APKs statically only (jadx), and keep them
  in `data/apk/` (git-ignored).

## Environment and commands
- `nix develop` (direnv auto-loads it). Python comes from Nix; uv must not download Python.
- `just --list`: `just test`, `just lint`, `just fmt`, `just ble-scan <label>`, ...
- `uv run robodog --help`: the project CLI (`src/robodog/cli.py`).
- If a Python wheel fails to import with a missing `.so`, add the library to `wheelLibs` in
  `flake.nix`.
- The dev shell's `LD_LIBRARY_PATH` breaks **host** programs (e.g. NixOS `nmcli`: "GLIBC_x
  not found"). Launch external programs through `robodog.tools.proc.run`, which strips it.
- The owner will **not buy new cameras** (ADR 0005). Make the action cam and dash cam work.
- The laptop has **one Wi-Fi card**. Joining a camera hotspot cuts Claude's internet. Don't do
  it from an interactive session; write a self-contained probe script that the human runs,
  which saves results to `data/` and reconnects.

## Code conventions
- Layout and git workflow: `docs/decisions/0003-repo-layout-and-git-workflow.md`.
- Hardware access goes behind interfaces with a simulated twin (ADR 0002). Wire protocols are
  pure encode/decode modules with unit tests; transports are separate.
- Async (`asyncio`) for I/O-bound drivers. Type hints everywhere. Ruff for lint and format
  (line length 100).
- Tests: `pytest`. Anything needing real hardware is marked `@pytest.mark.hardware` and skipped
  unless `ROBODOG_HARDWARE=1`. `main` must always pass `just lint && just test`.
- Mark unverified facts in code and docs. Docs use the labels
  **[Confirmed] [Sibling] [Inferred] [Unknown]** like the hardware dossiers.
- Explain the "why" for a learner: module docstrings say what the module is for and where the
  knowledge came from.

## Git
- Commit small and often to `main` with clear messages (the owner authorised git use). Use
  branches/worktrees for parallel sub-agent work or risky experiments. There is no remote.
- Don't commit vendor binaries, decompiled vendor code, large recordings or secrets. Do
  commit small evidence files (BLE scans, GATT dumps, probe results) under `data/`.
