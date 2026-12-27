"""Install the pinned official Godot build into ~/.jamwitch/godot/<version>/.

Builds come from the Godot project's own release repository and are checked against the
SHA-512 list published with each release before anything is unpacked.
"""

from __future__ import annotations

import hashlib
import os
import platform
import stat
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

RELEASES = "https://github.com/godotengine/godot-builds/releases/download"
SUMS_FILE = "SHA512-SUMS.txt"
ENV_EXE = "JAMWITCH_GODOT"
ENV_HOME = "JAMWITCH_HOME"

Fetch = Callable[[str], bytes]


def home() -> Path:
    return Path(os.environ.get(ENV_HOME) or Path.home() / ".jamwitch")


def asset_names(version: str, system: str | None = None, machine: str | None = None) -> list[str]:
    """Release file names to look for, most specific first. Which one exists depends on the Godot version."""
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    arch = "arm64" if machine in ("aarch64", "arm64") else "x86_64"
    if system.startswith("win"):
        return [f"Godot_v{version}_win64.exe.zip"]
    if system == "darwin":
        return [f"Godot_v{version}_macos.{arch}.zip", f"Godot_v{version}_macos.universal.zip"]
    if system.startswith("linux"):
        return [f"Godot_v{version}_linux.{arch}.zip"]
    raise SystemExit(f"No official Godot build is known for this system ({system}). Set {ENV_EXE} to a Godot binary.")


def exe_in(folder: Path, version: str) -> Path | None:
    """The binary to run. On Windows the console build is used so output can be read."""
    candidates = [
        folder / f"Godot_v{version}_win64_console.exe",
        folder / f"Godot_v{version}_win64.exe",
        folder / "Godot.app" / "Contents" / "MacOS" / "Godot",
        *sorted(folder.glob(f"Godot_v{version}_linux.*")),
    ]
    return next((c for c in candidates if c.is_file()), None)


def find(version: str) -> Path | None:
    """An installed binary: the JAMWITCH_GODOT override first, then the managed install."""
    override = os.environ.get(ENV_EXE)
    if override:
        path = Path(override)
        if not path.is_file():
            raise SystemExit(f"{ENV_EXE} points to a file that does not exist: {path}")
        return path
    return exe_in(home() / "godot" / version, version)


def http_fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jamwitch"}), timeout=300) as rsp:
        return rsp.read()


def pick_asset(sums: str, names: list[str]) -> tuple[str, str]:
    """(file name, expected SHA-512) for the first candidate the release lists."""
    listed = {}
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2:
            listed[parts[1].lstrip("*")] = parts[0].lower()
    for name in names:
        if name in listed:
            return name, listed[name]
    raise SystemExit(f"None of {', '.join(names)} is listed in {SUMS_FILE}; refusing to install.")


def install(version: str, fetch: Fetch = http_fetch) -> Path:
    existing = find(version)
    if existing:
        return existing
    base = f"{RELEASES}/{version}"
    name, want = pick_asset(fetch(f"{base}/{SUMS_FILE}").decode("utf-8", "replace"), asset_names(version))
    print(f"Downloading Godot {version} ({name})...")
    data = fetch(f"{base}/{name}")
    got = hashlib.sha512(data).hexdigest()
    if got != want:
        raise SystemExit(f"{name} failed its SHA-512 check; nothing was installed.")

    target = home() / "godot" / version
    target.mkdir(parents=True, exist_ok=True)
    archive = target / name
    archive.write_bytes(data)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            if not (target / member).resolve().is_relative_to(target.resolve()):
                raise SystemExit(f"{name} contains an unsafe path; nothing was installed.")
        bundle.extractall(target)
    archive.unlink()
    exe = exe_in(target, version)
    if exe is None:
        raise SystemExit(f"{name} did not contain a Godot binary.")
    if os.name != "nt":
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Installed {exe}")
    return exe
