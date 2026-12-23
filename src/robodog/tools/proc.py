"""Run external programs safely from inside the Nix dev shell.

The dev shell sets `LD_LIBRARY_PATH` so that Python wheels (OpenCV etc.) find their C
libraries. System programs that are *not* from the flake (e.g. NetworkManager's `nmcli` on
the host) then load those libraries instead of their own and crash with errors like
"GLIBC_2.43 not found". Owner's H11 run hit exactly that. Every subprocess therefore gets an
environment with the dev shell's library path removed.
"""

from __future__ import annotations

import os
import subprocess

_LOADER_VARS = ("LD_LIBRARY_PATH", "LD_PRELOAD")


def system_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in _LOADER_VARS}
    env.update(extra or {})
    return env


def run(
    args: list[str], timeout: float = 60, input: str | None = None
) -> subprocess.CompletedProcess:
    """subprocess.run with captured text output, no exception on failure, clean environment."""
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        input=input,
        env=system_env(),
    )
