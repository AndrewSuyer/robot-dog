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
