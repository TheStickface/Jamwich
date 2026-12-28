"""Renames what must be unique in a copied slice: registry ids, `class_name`s and resource uids."""

from __future__ import annotations

import re
from pathlib import Path

from ...scope import project_files

# registry.add("kind", "id", ...) or registry.call("add", "kind", "id", ...)
ADD = re.compile(r"""(?:\.add\(\s*|["']add["']\s*,\s*)(["'])(\w+)\1\s*,\s*(["'])([^"'\\\n]+)\3""")
CLASS_NAME = re.compile(r"^class_name\s+(\w+)", re.MULTILINE)
UID = re.compile(r'\s+uid="uid://\w+"')
HEADER = re.compile(r"\A(extends JamSlice[ \t]*\r?\n)(?:##.*\n)+")  # the reference's own description


def content_ids(files: dict[str, str]) -> list[str]:
    return list(dict.fromkeys(m.group(4) for text in files.values() for m in ADD.finditer(text)))


def _class_names(root: Path) -> set[str]:
    names: set[str] = set()
    for rel in project_files(root, [], ignore_marker=".gdignore"):
        if rel.endswith(".gd"):
            names.update(CLASS_NAME.findall((root / rel).read_text(encoding="utf-8", errors="replace")))
    return names


def rename(root: Path, files: dict[str, str], prefix: str) -> dict[str, str]:
    ids = content_ids(files)
    if not ids:
        raise RuntimeError("the reference slice registers no id that can be renamed")
    taken = _class_names(root)
    pascal = "".join(part.capitalize() for part in prefix.split("_"))
    if not pascal[:1].isalpha():
        pascal = "Slice" + pascal
    classes = {old: pascal + old for text in files.values() for old in CLASS_NAME.findall(text)}
    clashes = sorted(taken & set(classes.values()))
    if clashes:
        raise RuntimeError(f"class_name {', '.join(clashes)} is already used in this project; pick another idea name")

    # A quoted id anywhere is a reference to it, except as the kind argument of an add call.
    kind_or_id = re.compile(r"""((?:\.add\(\s*|["']add["']\s*,\s*)["']\w+["'])|(["'])(""" +
                            "|".join(map(re.escape, ids)) + r""")\2""")

    def new_id(m: re.Match[str]) -> str:
        return m.group(1) or f"{m.group(2)}{prefix}_{m.group(3)}{m.group(2)}"

    out: dict[str, str] = {}
    for name, text in files.items():
        if name.endswith((".tscn", ".tres")):
            text = UID.sub("", text)
        text = kind_or_id.sub(new_id, text)
        for old, new in classes.items():
            text = re.sub(rf"\b{old}\b", new, text)
        out[name] = HEADER.sub(r"\1", text)
    return out
