from __future__ import annotations

import hashlib
import io
import os
import tomllib
import zipfile
from pathlib import Path

import pytest

from jamwich import DEFAULT_INSTALL, SOURCE_REPO, __version__, cli, scaffold
from jamwich.adapters.godot import project_check, provision
from jamwich.config import load


def test_scaffold_has_no_leftover_placeholders_or_names(jam):
    names = {p.relative_to(jam.root).as_posix() for p in jam.root.rglob("*") if p.is_file() and ".git/" not in p.as_posix()}
    assert not any(n.startswith(".github/") for n in names)  # Actions are an opt-in
    for needed in (".agents/skills/inspect-pr/SKILL.md", ".claude/skills/inspect-pr/SKILL.md", "GEMINI.md", ".gitignore",
                   "core/contracts/jam_slice.gd", "slices/starter/hello/slice.gd", "BOARD.md", "requirements-jam.txt"):
        assert needed in names
    for rel in names:
        data = (jam.root / rel).read_bytes()
        assert not scaffold.PLACEHOLDER.search(data.decode("utf-8")), rel
    assert b"\r\n" in (jam.root / "launcher.bat").read_bytes()
    assert b"\r\n" not in (jam.root / "launcher.sh").read_bytes()
    assert "* @host" in (jam.root / "CODEOWNERS").read_text(encoding="utf-8")


def test_every_agent_finds_the_same_inspector(jam):
    whole, pointer = ((jam.root / d / "skills/inspect-pr/SKILL.md").read_text(encoding="utf-8")
                      for d in (".agents", ".claude"))
    assert whole.split("---")[1] == pointer.split("---")[1] and ".agents/skills/inspect-pr/SKILL.md" in pointer
    for name in ("CLAUDE.md", "GEMINI.md"):
        assert (jam.root / name).read_text(encoding="utf-8").strip() == "@AGENTS.md"


def test_agent_files_are_protected_in_older_jams_too(jam):
    path = jam.root / "jamwich.toml"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(ln for ln in lines if ".agents/**" not in ln), encoding="utf-8")
    assert {".agents/**", ".codex/**", ".gemini/**", "GEMINI.md"} <= set(load(jam.root).protected)


def test_new_refuses_a_folder_with_files(tmp_path):
    (tmp_path / "x.txt").write_text("hi")
    with pytest.raises(SystemExit):
        scaffold.create(tmp_path, name="X")


def in_jam(jam, *argv: str) -> int:
    before = os.getcwd()
    os.chdir(jam.root)
    try:
        return cli.main(list(argv))
    finally:
        os.chdir(before)


def snapshot(jam) -> dict[str, bytes]:
    return {p.relative_to(jam.root).as_posix(): p.read_bytes() for p in jam.root.rglob("*")
            if p.is_file() and ".git/" not in p.as_posix()}


def test_init_dry_run_prints_commands_and_changes_nothing(jam, capsys):
    before = snapshot(jam)
    assert in_jam(jam, "init", "--name", "Renamed", "--actions", "--claude-review", "--dry-run") == 0
    out = capsys.readouterr().out
    assert snapshot(jam) == before
    assert "repos/host/test-jam/branches/main/protection" in out and "INSPECTOR_ENABLED" in out
    assert "environments/inspector" in out and "gh secret set CLAUDE_CODE_OAUTH_TOKEN" in out
    assert "Nothing was changed" in out


def test_init_writes_config_and_generated_files(jam, capsys):
    assert in_jam(jam, "init", "--name", "Goblin Jam", "--noun", "goblin", "--owner", "host2", "--repo", "host2/goblins",
                  "--skip-github", "--yes") == 0
    cfg = load(jam.root)
    assert (cfg.name, cfg.noun, cfg.owner, cfg.repo) == ("Goblin Jam", "goblin", "host2", "host2/goblins")
    assert cfg.participants == {"pal": "pal"}
    readme = (jam.root / "README.md").read_text(encoding="utf-8")
    assert "# Goblin Jam" in readme and "## Scoring" in readme and "| Large | 5 |" in readme
    assert "open PRs per goblin" in (jam.root / "AGENTS.md").read_text(encoding="utf-8")
    assert "* @host2" in (jam.root / "CODEOWNERS").read_text(encoding="utf-8")
    assert 'config/name="Goblin Jam"' in (jam.root / "project.godot").read_text(encoding="utf-8")


def test_local_mode_sets_up_no_actions(jam, capsys):
    assert in_jam(jam, "init", "--dry-run") == 0
    out = capsys.readouterr().out
    assert "branches/main/protection" in out and "INSPECTOR_ENABLED" not in out and "on your computer" in out
    with pytest.raises(SystemExit, match="add --actions"):
        in_jam(jam, "init", "--claude-review", "--dry-run")


def test_actions_can_be_switched_on_and_off(jam, capsys):
    workflows = jam.root / ".github" / "workflows"
    assert in_jam(jam, "init", "--actions", "--skip-github", "--yes") == 0
    assert sorted(p.name for p in workflows.glob("*.yml")) == ["leaderboard.yml", "pr-gates.yml", "pr-inspector.yml"]
    assert "@@" not in (workflows / "pr-inspector.yml").read_text(encoding="utf-8")
    assert load(jam.root).actions
    assert in_jam(jam, "init", "--no-actions", "--skip-github", "--yes") == 0
    assert list(workflows.glob("*.yml")) == [] and not load(jam.root).actions


def test_invite_adds_participant(jam, capsys):
    assert in_jam(jam, "invite", "@New-Friend", "--skip-github") == 0
    cfg = load(jam.root)
    assert cfg.participants["New-Friend"] == "new_friend"
    assert "@New-Friend" in (jam.root / "BOARD.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        in_jam(jam, "invite", "other", "--handle", "pal", "--skip-github")


def test_points_can_be_switched_off(jam, capsys):
    path = jam.root / "jamwich.toml"
    path.write_text(path.read_text(encoding="utf-8").replace("enabled = true", "enabled = false"), encoding="utf-8")
    assert in_jam(jam, "render") == 0
    assert "earns the author points" not in (jam.root / "AGENTS.md").read_text(encoding="utf-8")
    board_text = (jam.root / "BOARD.md").read_text(encoding="utf-8")
    assert "Points are switched off" in board_text and "| Tier | Points |" not in board_text
    with pytest.raises(SystemExit, match="switched off"):
        in_jam(jam, "board", "award", "--pr", "1", "--idea", "small", "x")


def test_project_check(jam):
    assert project_check.check(jam.root) == []
    jam.write("core/extra.gd", 'const A := "res://core/missing.tscn"\n# "res://core/commented.tscn"\nconst D := "res://core/"\n')
    (jam.root / "core" / "autoloads" / "jam_registry.gd").unlink()
    fails = project_check.check(jam.root)
    assert any("autoload JamRegistry" in f for f in fails)
    assert any("core/extra.gd:1: res://core/missing.tscn does not exist" in f for f in fails)
    assert len(fails) == 2


def fake_release(version: str, corrupt: bool = False):
    name = provision.asset_names(version)[-1]
    exe = "Godot.app/Contents/MacOS/Godot" if "macos" in name else name.removesuffix(".zip")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as bundle:
        bundle.writestr(exe, b"binary")
    data = buf.getvalue()
    digest = hashlib.sha512(data + (b"x" if corrupt else b"")).hexdigest()
    files = {provision.SUMS_FILE: f"{digest}  {name}\n".encode(), name: data}
    return lambda url: files[url.rsplit("/", 1)[1]]


def test_provision_installs_after_hash_check(tmp_path, monkeypatch):
    monkeypatch.setenv(provision.ENV_HOME, str(tmp_path))
    monkeypatch.delenv(provision.ENV_EXE, raising=False)
    assert provision.find("9.9-stable") is None
    exe = provision.install("9.9-stable", fetch=fake_release("9.9-stable"))
    assert exe.is_file() and provision.find("9.9-stable") == exe
    assert provision.install("9.9-stable", fetch=lambda url: pytest.fail("downloaded again")) == exe


def test_provision_rejects_a_bad_hash(tmp_path, monkeypatch):
    monkeypatch.setenv(provision.ENV_HOME, str(tmp_path))
    monkeypatch.delenv(provision.ENV_EXE, raising=False)
    with pytest.raises(SystemExit, match="SHA-512"):
        provision.install("9.9-stable", fetch=fake_release("9.9-stable", corrupt=True))
    assert provision.find("9.9-stable") is None


def test_asset_names():
    assert provision.asset_names("4.8-stable", "win32", "AMD64") == ["Godot_v4.8-stable_win64.exe.zip"]
    assert provision.asset_names("4.8-stable", "linux", "x86_64") == ["Godot_v4.8-stable_linux.x86_64.zip"]
    assert provision.asset_names("4.8-stable", "linux", "aarch64") == ["Godot_v4.8-stable_linux.arm64.zip"]
    assert provision.asset_names("4.8-stable", "darwin", "arm64") == [
        "Godot_v4.8-stable_macos.arm64.zip", "Godot_v4.8-stable_macos.universal.zip"]


def test_pick_asset_takes_the_first_name_the_release_lists():
    sums = "aa  Godot_v4.3-stable_macos.universal.zip\nbb  Godot_v4.3-stable_linux.x86_64.zip\n"
    names = provision.asset_names("4.3-stable", "darwin", "arm64")
    assert provision.pick_asset(sums, names) == ("Godot_v4.3-stable_macos.universal.zip", "aa")
    with pytest.raises(SystemExit, match="refusing to install"):
        provision.pick_asset(sums, ["Godot_v4.3-stable_win64.exe.zip"])


def test_version_and_install_pin_agree(jam):
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["version"] == __version__
    pin = f"{project['name']} @ git+https://github.com/{SOURCE_REPO}@v{__version__}"
    assert DEFAULT_INSTALL == pin and pin in (root / "README.md").read_text(encoding="utf-8")
    assert f"## {__version__}" in (root / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    assert pin in (jam.root / "requirements-jam.txt").read_text(encoding="utf-8").splitlines()
    assert tomllib.loads((jam.root / "jamwich.toml").read_text(encoding="utf-8"))["tooling"]["install"] == pin
