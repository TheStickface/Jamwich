"""`jamwich slice new`. The engine tests are skipped unless Godot is installed."""

from __future__ import annotations

import pytest

from jamwich import ladder, scaffold, slices
from jamwich.adapters.base import get_adapter
from jamwich.adapters.godot import provision
from jamwich.cli import main

from conftest import Jam

NEW = "slices/pal/cannon/slice.gd"


def make_arena(root) -> Jam:
    scaffold.create(root, name="Arena Jam", owner="host", repo="host/arena", starter="arena")
    return Jam(root, scaffold_it=False)


def new(jam: Jam, monkeypatch, *args: str) -> int:
    monkeypatch.chdir(jam.root)
    return main(["slice", "new", *args])


def test_copies_the_reference_with_unique_ids(jam, monkeypatch, capsys):
    assert new(jam, monkeypatch, "My Cannon!", "--author", "pal") == 0
    text = (jam.root / "slices/pal/my_cannon/slice.gd").read_text(encoding="utf-8")
    assert '"greeting", "pal_my_cannon_hello"' in text and '"volume": 3' in text
    assert "smoke test depends" not in text
    out = capsys.readouterr().out
    assert "slices/pal/my_cannon/slice.gd" in out and "placeholders" in out


def test_richest_reference_wins_and_references_follow(tmp_path, monkeypatch):
    jam = make_arena(tmp_path / "arena")
    jam.write("slices/starter/pizza_chef/slice.gd.uid", "uid://abc\n")
    assert new(jam, monkeypatch, "cannon", "--author", "pal") == 0
    folder = jam.root / "slices/pal/cannon"
    assert sorted(p.name for p in folder.iterdir()) == ["boomerang_behavior.gd", "slice.gd"]
    text = (folder / "slice.gd").read_text(encoding="utf-8")
    assert '"hero", "pal_cannon_pizza_chef"' in text
    assert '"starting_weapon": "pal_cannon_boomerang_pizza"' in text
    assert '"weapon", "pal_cannon_boomerang_pizza"' in text
    assert '"enemy", "pal_cannon_gremlin"' in text


def test_class_names_uids_paths_and_binaries(jam, monkeypatch):
    jam.write("slices/starter/rich/slice.gd", 'extends JamSlice\nconst T = preload("res://slices/starter/rich/a.tscn")\n'
              'func register(registry):\n\tregistry.add("greeting", "greeting", {"volume": 1})\n'
              '\tregistry.add("greeting", "yo", {"volume": 1})\n')
    jam.write("slices/starter/rich/helper.gd", "class_name Helper\nextends RefCounted\n")
    jam.write("slices/starter/rich/a.tscn", '[gd_scene format=3 uid="uid://abc123"]\n')
    jam.write("slices/starter/rich/pic.png", b"\x89PNG\r\n")
    assert new(jam, monkeypatch, "cannon", "--author", "pal") == 0
    folder = jam.root / "slices/pal/cannon"
    text = (folder / "slice.gd").read_text(encoding="utf-8")
    assert "res://slices/pal/cannon/a.tscn" in text
    assert '"greeting", "pal_cannon_greeting"' in text and '"greeting", "pal_cannon_yo"' in text
    assert "class_name PalCannonHelper" in (folder / "helper.gd").read_text(encoding="utf-8")
    assert "uid" not in (folder / "a.tscn").read_text(encoding="utf-8")
    assert (folder / "pic.png").read_bytes() == b"\x89PNG\r\n"

    jam.write("core/taken.gd", "class_name PalDogHelper\nextends RefCounted\n")
    with pytest.raises(RuntimeError, match="PalDogHelper is already used"):
        get_adapter("godot").rename_slice(jam.root, {"helper.gd": "class_name Helper\n",
                                                     "slice.gd": 'r.add("k", "x", {})'}, "pal_dog")


def test_never_overwrites(jam, monkeypatch):
    jam.write(NEW, "mine\n")
    with pytest.raises(SystemExit, match="already exists"):
        new(jam, monkeypatch, "cannon", "--author", "pal")
    assert (jam.root / NEW).read_text(encoding="utf-8") == "mine\n"


@pytest.mark.parametrize("name", ["", "  ", "!!!", "..", "../x", "a/b", "a\\b", ".hidden"])
def test_rejects_bad_names(jam, monkeypatch, name):
    with pytest.raises(SystemExit, match="not a usable idea name"):
        new(jam, monkeypatch, name, "--author", "pal")


def test_login_from_gh_and_roster(jam, monkeypatch):
    monkeypatch.setattr(slices, "gh_text", lambda *a: "")
    with pytest.raises(SystemExit, match="--author"):
        new(jam, monkeypatch, "cannon")
    with pytest.raises(SystemExit, match="not on the roster"):
        new(jam, monkeypatch, "cannon", "--author", "stranger")
    monkeypatch.setattr(slices, "gh_text", lambda *a: "pal")
    assert new(jam, monkeypatch, "cannon") == 0
    assert (jam.root / NEW).is_file()


@pytest.fixture(params=["blank", "arena"])
def real(request, tmp_path):
    jam = make_arena(tmp_path / "jam") if request.param == "arena" else Jam(tmp_path / "jam")
    try:
        found = provision.find(jam.cfg.engine_version)
    except SystemExit:
        found = None
    if found is None:
        pytest.skip("Godot is not installed")
    return jam


def test_generated_slices_pass_the_ladder_and_coexist(real, monkeypatch, capsys):
    for idea in ("cannon", "second idea"):
        assert new(real, monkeypatch, idea, "--author", "pal") == 0
    capsys.readouterr()
    code = ladder.run(real.cfg, real.root)
    out = capsys.readouterr().out
    assert code == 0 and "LADDER OK" in out, out
    result, content = get_adapter(real.cfg.engine).registry_dump(real.cfg, real.root)
    assert result.ok
    owners = {d["slice_id"] for defs in content.values() for d in defs.values()}
    assert {"pal/cannon", "pal/second_idea"} <= owners
