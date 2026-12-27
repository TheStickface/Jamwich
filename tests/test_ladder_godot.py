"""Runs the real engine. Skipped unless Godot is installed (vibejam provision) or VIBEJAM_GODOT is set."""

from __future__ import annotations

import pytest

from vibejam import ladder
from vibejam.adapters.godot import provision

SLICE = "extends JamSlice\n\n\nfunc register(registry: Node) -> void:\n\t{body}\n"


@pytest.fixture
def engine(jam):
    try:
        found = provision.find(jam.cfg.engine_version)
    except SystemExit:
        found = None
    if found is None:
        pytest.skip("Godot is not installed")
    return jam


def run(jam, capsys) -> str:
    code = ladder.run(jam.cfg, jam.root)
    out = capsys.readouterr().out
    assert (code == 0) == ("LADDER OK" in out)
    return out


def test_fresh_jam_passes(engine, capsys):
    out = run(engine, capsys)
    assert "LADDER OK" in out and out.count("[PASS]") == 7


def test_over_budget_content_fails_balance(engine, capsys):
    engine.write("slices/pal/loud/slice.gd", SLICE.format(body='registry.call("add", "greeting", "loud", {"volume": 99})'))
    out = run(engine, capsys)
    assert "LADDER FAIL: balance budget" in out and "volume=99 outside budget" in out


def test_script_error_fails_parse_gate(engine, capsys):
    engine.write("slices/pal/broken/slice.gd", SLICE.format(body='var x: int = "nope" +'))
    out = run(engine, capsys)
    assert "[FAIL] parse gate" in out and "[FAIL] registry dump" in out


def test_duplicate_id_fails(engine, capsys):
    engine.write("slices/pal/dup/slice.gd", SLICE.format(body='registry.call("add", "greeting", "hello", {"volume": 1})'))
    out = run(engine, capsys)
    assert "[FAIL] registry dump" in out and "ids must be unique" in out


def test_failing_extra_test_fails(engine, capsys):
    engine.write("tests/pal_test.gd", "extends SceneTree\n\n\nfunc _initialize() -> void:\n\tquit(3)\n")
    assert "LADDER FAIL: test pal_test.gd" in run(engine, capsys)


def test_gdignore_folders_are_not_part_of_the_project(engine, capsys):
    engine.write("vendor/.gdignore", "")
    engine.write("vendor/jam_slice.gd", "class_name JamSlice\nextends RefCounted\n")
    engine.write("vendor/broken.gd", 'const A := preload("res://nope.gd")\n')
    assert "LADDER OK" in run(engine, capsys)
