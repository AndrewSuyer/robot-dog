# robodog

Software for a cheap toy robot dog (Fengma 2444A "Atlas") and two cheap cameras: stream the
cameras to a computer, drive the dog from code, simulate everything, and eventually let a
vision model steer the dog around a room.

Most of this repository is written by Claude (an AI agent) working autonomously, with a human
helping on the hardware side. Start with:

| Read this | For |
|---|---|
| [PROJECT.md](PROJECT.md) | The owner's original brief |
| [docs/MASTER_PLAN.md](docs/MASTER_PLAN.md) | Goals, phases, priorities, current status |
| [docs/hardware-questions.md](docs/hardware-questions.md) | Open questions and step-by-step hardware tasks for the human |
| [logbook/](logbook/) | Chronological work journal (about one entry per hour of work) |
| [docs/decisions/](docs/decisions/) | Architecture decision records (why things are the way they are) |
| [docs/hardware/](docs/hardware/) | Research dossiers on each device |
| [CLAUDE.md](CLAUDE.md) | Working rules for the agent (also a good summary of conventions) |

## Quick start

```bash
nix develop          # or `direnv allow` once; gives python, uv, ffmpeg, bluez, jadx, ...
uv sync              # install Python dependencies into .venv
just --list          # see common tasks
just test            # run the test suite (no hardware needed)
```

Everything is declared in `flake.nix` (system tools) and `pyproject.toml` / `uv.lock`
(Python packages), so any Linux machine with Nix can reproduce the environment.

**Demos** (simulator and real dog): see [`docs/demos.md`](docs/demos.md). Try `just show-sim`
or `just voice-sim`.

**Phone app:** `uv run robodog web --phone`, then scan the QR code. How it works:
[`docs/phone-app.md`](docs/phone-app.md). What you can say: [`docs/voice-commands.md`](docs/voice-commands.md).

## What works so far

![Simulated dog visiting 4 waypoints, steered only by the overhead camera](docs/media/sim-nav-demo.gif)

*The simulator, driven by the real software stack.* A virtual overhead camera renders the room.
The ArUco tracker finds the marker on the dog's back, and the navigator steers with
stop-and-look steps, along routes the A* planner chose around the furniture (dashed). The green
line is where the dog really went; the magenta arrow is what the camera measured. The top bar shows the dog's speeds as the navigator learns them. Run it with
`just sim-demo`, or drive the sim dog yourself with `just sim-teleop`.

| Piece | Status |
|---|---|
| Dog radio protocol (decoded from the vendor app) | ✅ confirmed on the real dog (walk, turn, all 15 tricks) |
| Laptop → dog over Bluetooth, safety (Stop on exit, deadman) | ✅ works on the real dog |
| Keyboard teleop (sim and real) | ✅ `just teleop` (held arrows now drive continuously) |
| Demo show (`robodog show --driver fengma --pair`) | ✅ sim; ⏳ first real run (H30) |
| Voice commands: 138 phrases ("sit", "guard", "shake buttocks", "good boy"...; offline Vosk), also in the dashboard and the phone app | ✅ sim + robot-voice sweep (97 %, 0 unsafe); ⏳ real dog (H32) |
| Phone app: web (`web --phone`), native iPhone + Android that drive the dog directly (with voice) | ✅ web in sim; native protocol + voice match Python; ⏳ real phone (H36-H39) |
| Cameras | Insta360 X3 (USB webcam / Wi-Fi preview, H27-H28) is the best bet; action cam and dash cam wait for a microSD card |
| Camera model, calibration, ArUco tracking, 360° reframing | ✅ in sim; ⏳ needs live video (H27) |
| Closed-loop `go_to(x, y)`, motion calibration | ✅ in sim; `fit-timing` turns tape-measure notes into speeds (H22) |
| Path planning around furniture (A*), click-to-go on the dashboard map; furniture drawn on the map or learned by bumping | ✅ in sim (0 bumps); ⏳ real room (H33) |
| X3 as room camera: `room-calib` from floor markers (`--auto-aim` for a shelf), no checkerboard; bird's-eye floor map | ✅ in sim (3 cm); ⏳ H27, H33 |
| X3 on the dog: self-localization from wall markers | ✅ in sim (<5 cm, <3°); ⏳ H29 + live link |
| Web dashboard: video, map, hold-to-drive, tricks, Demo show, 360° look-around | ✅ `just web-sim` / `just web-dog` |
| Session recordings → `robodog session-report latest` (summary + path picture) | ✅ |
