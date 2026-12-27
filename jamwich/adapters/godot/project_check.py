"""Static checks on a Godot project that need no engine: the project file, autoloads and resource paths."""

from __future__ import annotations

import re
from pathlib import Path

from ...scope import project_files

REF = re.compile(r"res://[^\"'\s%{}\[\]()]+")
SCANNED = (".gd", ".tscn", ".tres")


def read_project(text: str) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {"": {}}
    current = ""
    for line in text.splitlines():
        line = line.strip()
        header = re.fullmatch(r"\[([\w.\-]+)\]", line)
        if header:
            current = header.group(1)
            sections.setdefault(current, {})
        elif "=" in line and not line.startswith(";"):
            key, value = line.split("=", 1)
            sections[current][key.strip()] = value.strip().strip('"')
    return sections


def check(root: Path) -> list[str]:
    project = root / "project.godot"
    if not project.is_file():
        return ["project.godot is missing"]
    fails: list[str] = []
    sections = read_project(project.read_text(encoding="utf-8", errors="replace"))

    def exists(ref: str) -> bool:
        return (root / ref.removeprefix("*").removeprefix("res://")).exists()

    main = sections.get("application", {}).get("run/main_scene", "")
    if not main:
        fails.append("project.godot: no main scene is set (application/run/main_scene)")
    elif main.startswith("res://") and not exists(main):
        fails.append(f"project.godot: main scene {main} does not exist")
    for name, value in sections.get("autoload", {}).items():
        if value.lstrip("*").startswith("res://") and not exists(value):
            fails.append(f"project.godot: autoload {name} points to {value.lstrip('*')}, which does not exist")

    for rel in project_files(root, [], ignore_marker=".gdignore"):
        if not rel.endswith(SCANNED):
            continue
        try:
            lines = (root / rel).read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            if line.lstrip().startswith(("#", ";")):
                continue
            for ref in REF.findall(line):
                ref = ref.rstrip(".,:;")
                # Only whole file paths are checked; folders and built-up paths are left to the engine.
                if re.search(r"\.\w+$", ref) and not ref.startswith("res://.godot/") and not exists(ref):
                    fails.append(f"{rel}:{number}: {ref} does not exist")
    return fails
