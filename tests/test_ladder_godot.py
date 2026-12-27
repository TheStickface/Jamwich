"""Runs the real engine. Skipped unless Godot is installed (jamwitch provision) or JAMWITCH_GODOT is set."""

from __future__ import annotations

import pytest

from jamwitch import ladder, scaffold
from jamwitch.adapters.godot import provision

from conftest import Jam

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


@pytest.fixture
def arena(engine, tmp_path):
    root = tmp_path / "arena"
    scaffold.create(root, name="Arena Jam", owner="host", repo="host/arena", starter="arena")
    return Jam(root, scaffold_it=False)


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


# A slice that notes every event it hears, and a test that drives a short run and reads the notes.
LISTENER = """extends JamSlice


func on_event(event: String, payload: Dictionary) -> void:
	var seen: Dictionary = Engine.get_meta("seen", {}) as Dictionary
	seen[event] = payload
	Engine.set_meta("seen", seen)
"""

EVENTS_TEST = """extends SceneTree


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame
	var main: Node = (load("res://core/main.tscn") as PackedScene).instantiate()
	root.add_child(main)
	await process_frame
	main.call("start_run", "pizza_chef")
	var arena: Node = main.get("arena") as Node
	arena.process_mode = Node.PROCESS_MODE_DISABLED
	await process_frame
	var player: Node2D = arena.get("player") as Node2D
	var entities: Node = arena.get_node("Entities")
	var before := entities.get_child_count()
	player.get("_weapons").call("tick", 1.0, player, arena, player.get("equipped_weapons"))
	var thrown := entities.get_child_count() > before
	var enemy: Node = arena.call("spawn_enemy", "gremlin", Vector2(300.0, 0.0)) as Node
	enemy.call("take_damage", 9999.0)
	player.call("gain_xp", 1000)
	player.call("take_damage", 9999.0)
	var seen: Dictionary = Engine.get_meta("seen", {}) as Dictionary
	var heard := seen.has_all(["run_start", "wave_start", "enemy_killed", "level_up", "run_end"])
	if not thrown or not heard:
		printerr("thrown=", thrown, " heard=", seen)
	quit(0 if thrown and heard else 1)
"""


def test_arena_jam_passes_the_full_ladder(arena, capsys):
    out = run(arena, capsys)
    assert "LADDER OK" in out and out.count("[PASS]") == 8 and "test arena_test.gd" in out


def test_arena_slices_hear_events_and_custom_weapons_fire(arena, capsys):
    arena.write("slices/pal/ears/slice.gd", LISTENER)
    arena.write("tests/events_test.gd", EVENTS_TEST)
    assert "LADDER OK" in run(arena, capsys)


def test_arena_balance_and_duplicate_ids_are_checked(arena, capsys):
    arena.write("slices/pal/big/slice.gd", SLICE.format(body='registry.call("add", "weapon", "cannon", '
                '{"damage": 60, "cooldown": 0.2, "projectile_speed": 500, "projectile_count": 8, "pierce": 1, '
                '"range_px": 500})'))
    assert "sheet DPS 2400.00 exceeds cap 120" in run(arena, capsys)
    arena.write("slices/pal/big/slice.gd", SLICE.format(body='registry.call("add", "weapon", "pulse_blaster", {})'))
    out = run(arena, capsys)
    assert "registered by both core/base_content and pal/big" in out


def test_arena_definitions_must_state_their_numbers(arena, capsys):
    arena.write("slices/pal/shy/slice.gd", SLICE.format(body='registry.call("add", "weapon", "shy", {"damage": 60})'))
    assert "LADDER FAIL: test arena_test.gd" in run(arena, capsys)
