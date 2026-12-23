# 0003: Repository layout and git workflow

Date: 2026-12-22 · Status: Accepted

## Layout
```
flake.nix, pyproject.toml, uv.lock, justfile   environment and tasks
src/robodog/            the Python package
  dog/                  dog drivers, protocols (wire codecs), motion primitives
  camera/               camera sources (planned)
  sim/                  world simulator (planned)
  tools/                reverse-engineering and probing tools
  cli.py                `robodog` command
tests/                  pytest; hardware tests are marked `hardware` and skipped by default
docs/                   MASTER_PLAN, hardware-questions, decisions/ (ADRs), hardware/ dossiers
logbook/                one journal entry per ~hour of work, numbered NNN-YYYY-MM-DD-topic.md
data/                   small evidence files committed (scans, GATT dumps);
data/raw/               large or third-party files, git-ignored (recordings, APKs)
```

## Git
- `main` is the trunk and must always pass `just lint` and `just test`.
- Small, frequent commits with descriptive messages. Larger experiments or parallel sub-agent
  work go in branches/worktrees and are merged when green.
- Never commit vendor binaries (APKs, firmware) or decompiled vendor code; record the source URL
  and sha256 in docs instead.
