"""Run Godot headless on a project and capture what it prints."""

from __future__ import annotations

import subprocess
from pathlib import Path

DEFAULT_TIMEOUT = 300
ERROR_MARKS = ("SCRIPT ERROR", "Parse Error", "Failed to load script", "Compile Error")


def run(exe: Path, project: Path, args: list[str], timeout: int = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None) -> tuple[int, str]:
    """(exit code, combined output). A run that outlives the timeout is stopped and reported as exit -1."""
    cmd = [str(exe), "--headless", "--path", str(project), *args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                              env=env)
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return -1, f"{partial}\nStopped after {timeout} seconds without finishing."
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def script_errors(output: str) -> list[str]:
    return [ln.strip() for ln in output.splitlines() if any(mark in ln for mark in ERROR_MARKS)]


def marker_payload(output: str, marker: str) -> str | None:
    """The text after `marker` on the line that carries it, or None when no line does."""
    for line in output.splitlines():
        if marker in line:
            return line.split(marker, 1)[1].strip()
    return None
