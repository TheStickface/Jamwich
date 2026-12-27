"""Build the one-file JamWitch app for the system this runs on, into dist/.

  pip install -e ".[app]"
  python scripts/build_app.py

The result needs no Python to start. Double-clicked it opens the setup page; with arguments it is the `jamwitch` CLI.
"""

from __future__ import annotations

import os
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "jamwitch"


def data(rel: str, dest: str) -> list[str]:
    return ["--add-data", f"{PACKAGE / rel}{os.pathsep}{dest}"]


if __name__ == "__main__":
    PyInstaller.__main__.run([
        str(ROOT / "scripts" / "app_entry.py"), "--name", "JamWitch", "--onefile", "--console", "--noconfirm",
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--paths", str(ROOT),
        *data("template", "jamwitch/template"), *data("starters", "jamwitch/starters"),
        *data("ui.html", "jamwitch"),
        *data("adapters/godot/parse_gate.gd", "jamwitch/adapters/godot"),
    ])
