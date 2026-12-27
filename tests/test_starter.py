"""The arena starter: a playable game laid over the blank template."""

from __future__ import annotations

import os
import tomllib

import pytest

from jamwich import cli, scaffold, wizard
from jamwich.adapters.godot import project_check
from jamwich.config import CONFIG_NAME, ConfigError, load, set_value
from jamwich.wizard import Creation, Options, problems

STARTER_DIR = scaffold.STARTER_ROOT / "arena"


@pytest.fixture
def arena(tmp_path):
    return scaffold.create(tmp_path / "arena", name="Arena Jam", owner="host", repo="host/arena", starter="arena")


def text_files(root):
    for path in root.rglob("*"):
        if path.is_file() and path.suffix not in scaffold.BINARY_SUFFIXES and ".git" not in path.parts:
            yield path, path.read_text(encoding="utf-8")


def test_arena_is_laid_over_the_template(arena):
    root = arena.root
    assert arena.starter == "arena" and load(root).starter == "arena"
    for needed in ("core/main.gd", "core/content/base_content.gd", "core/autoloads/jam_registry.gd",
                   "slices/starter/hello/slice.gd", "slices/starter/pizza_chef/slice.gd", "tests/smoke_test.gd",
                   "tests/arena_test.gd", "assets/ninja_adventure/LICENSE.txt",
                   "assets/ninja_adventure/ATTRIBUTION.md"):
        assert (root / needed).is_file(), needed
    assert not list(root.rglob("_config.toml")) and not list(root.rglob("_readme.md"))
    assert "viewport_width=1280" in (root / "project.godot").read_text(encoding="utf-8")
    assert {"hero", "weapon", "enemy", "boss", "relic", "greeting"} <= set(arena.balance_kinds)
    assert arena.balance_strict and {r.kind for r in arena.ratios} == {"weapon", "enemy"}
    assert project_check.check(root) == []


def test_binary_files_are_copied_byte_for_byte(arena):
    sources = [p for p in STARTER_DIR.rglob("*") if p.suffix in scaffold.BINARY_SUFFIXES]
    assert {p.suffix for p in sources} == set(scaffold.BINARY_SUFFIXES)
    for source in sources:
        assert (arena.root / source.relative_to(STARTER_DIR)).read_bytes() == source.read_bytes(), source


def test_every_shipped_asset_is_referenced():
    code = "".join(p.read_text(encoding="utf-8") for p in (STARTER_DIR / "core").rglob("*.gd"))
    for path in (STARTER_DIR / "assets").rglob("*"):
        if path.suffix in scaffold.BINARY_SUFFIXES:
            assert f"res://{path.relative_to(STARTER_DIR).as_posix()}" in code, path
            assert path.with_name(path.name + ".import").is_file(), path


def test_no_placeholders_names_or_long_scripts(arena):
    for path, text in text_files(arena.root):
        assert "@@" not in text and "bozy" not in text.lower(), path
        assert b"\r\n" not in path.read_bytes() or path.suffix == ".bat", path
        if path.suffix == ".gd":
            assert len(text.splitlines()) <= 400, path


def test_readme_keeps_the_owner_note_and_survives_render(arena):
    readme = arena.root / "README.md"
    text = readme.read_text(encoding="utf-8")
    assert scaffold.OWNER_NOTE.search(text) and "`enemy_killed`" in text and scaffold.NO_GAME not in text
    scaffold.describe_game(arena, "Goblins cook.")
    assert "Goblins cook.\n\nThe jam starts as a working top-down survivors arena" in readme.read_text(encoding="utf-8")
    scaffold.render(arena, scaffold.GENERATED + [scaffold.README])
    assert "`enemy_killed`" in readme.read_text(encoding="utf-8")


def test_init_keeps_the_arena_and_does_not_rewrite_game_files(arena, monkeypatch):
    main = arena.root / "core" / "main.gd"
    main.write_text("extends Node\n", encoding="utf-8")
    monkeypatch.chdir(arena.root)
    assert cli.main(["init", "--skip-github", "--yes"]) == 0
    assert main.read_text(encoding="utf-8") == "extends Node\n" and load(arena.root).starter == "arena"
    assert "`enemy_killed`" in (arena.root / "README.md").read_text(encoding="utf-8")


def test_blank_stays_the_template_alone(jam):
    assert jam.cfg.starter == "blank"
    assert "starter" not in tomllib.loads((jam.root / CONFIG_NAME).read_text(encoding="utf-8"))["jam"]
    files = {p.relative_to(jam.root).as_posix() for p in jam.root.rglob("*") if p.is_file() and ".git" not in p.parts}
    expected = {rel for _src, rel in scaffold.template_files() if not rel.startswith(".github/")}
    assert files == expected | {"BOARD.md"}
    assert scaffold.NO_GAME in (jam.root / "README.md").read_text(encoding="utf-8")


def test_new_defaults_to_the_arena_and_takes_blank(tmp_path, capsys):
    assert cli.main(["new", str(tmp_path / "a")]) == 0
    assert cli.main(["new", str(tmp_path / "b"), "--starter", "blank"]) == 0
    assert load(tmp_path / "a").starter == "arena" and (tmp_path / "a" / "core/content/base_content.gd").is_file()
    assert load(tmp_path / "b").starter == "blank" and not (tmp_path / "b" / "core/content").exists()
    with pytest.raises(SystemExit):
        cli.main(["new", str(tmp_path / "c"), "--starter", "racing"])
    assert not (tmp_path / "c").exists()


def test_unknown_starter_in_the_config_is_refused(jam):
    path = jam.root / CONFIG_NAME
    path.write_text(set_value(path.read_text(encoding="utf-8"), "jam", "starter", '"racing"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="racing"):
        load(jam.root)


def test_wizard_options_choose_the_starter(tmp_path, monkeypatch):
    monkeypatch.setattr(wizard, "gh_text", lambda *a: "")
    base = {"name": "X", "folder": str(tmp_path / "x"), "github": False}
    assert Options().starter == "arena"
    assert problems(Options.from_json({**base, "starter": "blank"}), "") == {}
    assert set(problems(Options.from_json({**base, "starter": "racing"}), "")) == {"starter"}


@pytest.mark.parametrize("starter,expected", [("arena", "already has a working top-down"), ("blank", "build a small")])
def test_first_build_prompt_fits_the_starter(tmp_path, monkeypatch, starter, expected):
    prompts = []
    monkeypatch.setattr(wizard.agents, "run", lambda key, command, root, prompt: prompts.append(prompt))
    monkeypatch.setattr(wizard.ladder, "run", lambda cfg, root: 0)
    opts = Options.from_json({"name": "X", "folder": str(tmp_path / "x"), "github": False, "pitch": "Goblins",
                              "starter": starter})
    creation = Creation(opts, "host")
    creation.files()
    creation.first_commit()
    creation.build_game()
    assert expected in prompts[0].replace("\n", " ") and "Goblins" in prompts[0] and "{" not in prompts[0]
    assert "no downloaded assets" in prompts[0].replace("\n", " ")
    assert os.path.isdir(creation.root / "core" / "content") == (starter == "arena")
