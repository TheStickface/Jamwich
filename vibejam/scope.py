"""Scope lint: line caps per file type, and no references from one domain into a forbidden one.

A reference is a quoted project path in a source file, such as "res://slices/x/y.gd" or "slices/x/y.gd".
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .config import Config
from .util import matches

ALWAYS_SKIP = {".git", ".godot", "__pycache__", "node_modules", ".venv"}
PATH_LITERAL = re.compile(r"""["'](?:res://)?([\w\-./]+)["']""")


def project_files(root: Path, exclude: list[str], ignore_marker: str = "") -> list[str]:
    """Project files as posix paths. Folders holding a file named `ignore_marker` are left out."""
    out: list[str] = []
    for folder, dirs, files in os.walk(root):
        if ignore_marker and ignore_marker in files:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in ALWAYS_SKIP]
        for name in files:
            rel = (Path(folder) / name).relative_to(root).as_posix()
            if not matches(rel, exclude):
                out.append(rel)
    return sorted(out)


def domain_of(cfg: Config, path: str) -> str | None:
    return next((name for name, globs in cfg.domains.items() if matches(path, globs)), None)


def check(cfg: Config, root: Path) -> list[str]:
    fails: list[str] = []
    for rel in project_files(root, cfg.scope_exclude):
        cap = cfg.max_lines.get(Path(rel).suffix)
        rules = [r for r in cfg.forbid if r.from_domain == domain_of(cfg, rel)]
        if cap is None and not rules:
            continue
        try:
            lines = (root / rel).read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        if cap is not None and len(lines) > cap:
            fails.append(f"{rel}: {len(lines)} lines, over the {cap}-line cap for {Path(rel).suffix} files")
        for rule in rules:
            globs = [g for name in rule.to_domains for g in cfg.domains[name]]
            for number, line in enumerate(lines, 1):
                for ref in PATH_LITERAL.findall(line):
                    if "/" in ref and matches(ref, globs):
                        why = f" ({rule.reason})" if rule.reason else ""
                        fails.append(f"{rel}:{number}: `{rule.from_domain}` may not reference `{ref}`{why}")
    return fails
