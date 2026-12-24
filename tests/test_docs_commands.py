"""Every command the owner is told to copy-paste must still exist with those options.

Checks every open hardware round (those not marked "done" in docs/hardware-questions.md) and
docs/demos.md:
`uv run robodog ...` lines go through the real argument parser; `just ...` lines must name a
recipe in the justfile. Lines with placeholders (<...>) or "pick one" lists (a\\|b) are skipped.
"""

import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from robodog.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]


def _commands() -> list[tuple[str, str]]:
    rounds = (ROOT / "docs" / "hardware-questions.md").read_text().split("\n# Round ")[1:]
    open_rounds = [r for r in rounds if "done" not in r.splitlines()[0]]
    sources = {f"hardware-questions (round {r.split()[0]})": r for r in open_rounds}
    sources["demos.md"] = (ROOT / "docs" / "demos.md").read_text()
    out = []
    for name, text in sources.items():
        for cmd in re.findall(r"`((?:uv run robodog|just) [^`]+)`", text):
            if "<" in cmd or "\\|" in cmd:
                continue
            out.append((name, cmd))
    return out


def _recipes() -> set[str]:
    names = set()
    for line in (ROOT / "justfile").read_text().splitlines():
        m = re.match(r"^([a-z][\w-]*)(?:\s[^:]*)?:(?!=)", line)
        if m:
            names.add(m.group(1))
    return names


def test_there_are_commands_to_check():
    assert len(_commands()) > 15


@pytest.mark.parametrize(("source", "cmd"), _commands())
def test_documented_command_is_valid(source, cmd):
    parts = shlex.split(cmd)
    if parts[0] == "just":
        assert parts[1] in _recipes(), f"{source}: no just recipe {parts[1]!r}"
    else:
        try:
            build_parser().parse_args(parts[3:])
        except SystemExit:
            pytest.fail(f"{source}: robodog rejects `{cmd}`")


@pytest.mark.skipif(shutil.which("just") is None, reason="just not installed")
def test_recipe_parser_matches_just():
    out = subprocess.run(["just", "--summary"], cwd=ROOT, capture_output=True, text=True).stdout
    assert _recipes() == set(out.split())


SAMPLE_ARGS = {"dev": "/dev/video2", "height": "0.19", "label": "camera", "session": "latest"}


def _recipe_commands() -> list[str]:
    out = []
    for line in (ROOT / "justfile").read_text().splitlines():
        line = line.strip()
        if not line.startswith("uv run robodog "):
            continue
        for name, value in SAMPLE_ARGS.items():
            line = line.replace("{{" + name + "}}", value)
        if "{{" not in line:
            out.append(line)
    return out


@pytest.mark.parametrize("cmd", _recipe_commands())
def test_justfile_robodog_commands_parse(cmd):
    try:
        build_parser().parse_args(shlex.split(cmd)[3:])
    except SystemExit:
        pytest.fail(f"justfile: robodog rejects `{cmd}`")
