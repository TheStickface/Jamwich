"""The participant's add-slice skill in a jam: generated, filled in, and naming only real commands."""

from __future__ import annotations

import argparse
import re

from jamwich import cli, scaffold

SHARED = ".agents/skills/add-slice/SKILL.md"
POINTER = ".claude/skills/add-slice/SKILL.md"


def read(root, rel):
    return (root / rel).read_text(encoding="utf-8")


def subcommands(parser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action.choices
    return {}


def test_new_jam_has_the_skill_and_its_pointer(jam):
    shared, pointer = read(jam.root, SHARED), read(jam.root, POINTER)
    assert not scaffold.PLACEHOLDER.search(shared + pointer)
    assert shared.split("---")[1] == pointer.split("---")[1]
    assert "name: add-slice" in shared and "add my idea" in shared.split("---")[1]
    assert f"(../../../{SHARED})" in pointer
    assert (jam.root / POINTER).parent.joinpath("../../../" + SHARED).resolve() == (jam.root / SHARED).resolve()
    assert "Test Jam" in shared and "slices/<handle>/<idea>/" in shared
    assert len(shared.splitlines()) <= 100


def test_render_restores_both_files(jam):
    before = {rel: read(jam.root, rel) for rel in (SHARED, POINTER)}
    for rel in before:
        (jam.root / rel).unlink()
    written = scaffold.render(jam.cfg, scaffold.GENERATED)
    assert set(before) <= set(written)
    assert {rel: read(jam.root, rel) for rel in before} == before


def test_custom_slices_dir(tmp_path):
    scaffold.create(tmp_path / "jam", name="Mods", owner="host", repo="host/mods", slices="mods", main="trunk")
    shared = read(tmp_path / "jam", SHARED)
    assert "mods/<handle>/<idea>/" in shared and "git add mods/<handle>/<idea>" in shared
    assert "git checkout trunk" in shared and "slices/" not in shared


def test_every_command_in_the_skill_exists(jam):
    text = read(jam.root, SHARED)
    code = re.findall(r"```bash\n(.*?)```", text, re.S) + re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", text, flags=re.S))
    commands = [line.split()[1:] for block in code for line in block.splitlines() if line.startswith("jamwich ")]
    assert {"join", "slice", "play", "check", "submit"} <= {words[0] for words in commands}
    top = subcommands(cli.build_parser())
    for words in commands:
        assert words[0] in top, words
        nested = subcommands(top[words[0]])
        if nested:
            assert len(words) > 1 and words[1] in nested, words
