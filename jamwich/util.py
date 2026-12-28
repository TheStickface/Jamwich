"""Small helpers shared by the commands: glob matching and git/gh subprocess calls."""

from __future__ import annotations

import fnmatch
import json
import subprocess
import sys
from pathlib import Path


def matches(path: str, globs: list[str]) -> bool:
    """fnmatch-style: `*` also crosses `/`, and `**/x` matches `x` at the top level too."""
    for g in globs:
        if fnmatch.fnmatch(path, g) or (g.startswith("**/") and fnmatch.fnmatch(path, g[3:])):
            return True
    return False


def sh(*cmd: str, cwd: Path, check: bool = True) -> str:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{proc.stderr.strip()}")
    return proc.stdout


def uncommitted(root: Path) -> list[str]:
    """`git status` lines, without the untracked .uid files the engine writes next to scripts when it runs."""
    status = sh("git", "status", "--porcelain", "--untracked-files=all", cwd=root).splitlines()
    return [ln for ln in status if not (ln.startswith("??") and ln.rstrip('"').endswith(".uid"))]


def self_command() -> list[str]:
    """How to start this program again: the packaged app itself, or `python -m jamwich`."""
    return [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "jamwich"]


def git_bytes(*args: str, cwd: Path) -> bytes:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(f"git {args[0]} failed: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout


def gh_json(*args: str, cwd: Path) -> object:
    proc = subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(f"gh {' '.join(args[:2])} failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
