from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import git
from jamwich import gates, join


class Computer:
    """A participant's computer with everything in place; tests take things away."""

    def __init__(self) -> None:
        self.login = "pal"
        self.push = "true"
        self.missing: set[str] = set()
        self.engine_error: BaseException | None = None
        self.installed = 0
        self.gh_calls: list[tuple[str, ...]] = []

    def which(self, name: str) -> str | None:
        return None if name in self.missing else name

    def gh_text(self, *args: str) -> str:
        assert "gh" not in self.missing
        self.gh_calls.append(args)
        if args[:2] == ("api", "user"):
            return self.login
        return self.push if self.login else ""

    def get_adapter(self, _engine: str) -> "Computer":
        return self

    def provision(self, _cfg: object) -> None:
        if self.engine_error:
            raise self.engine_error
        self.installed += 1


@pytest.fixture
def pc(jam, monkeypatch, tmp_path) -> Computer:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git(jam.root, "config", "user.name", "Pal")
    git(jam.root, "config", "user.email", "pal@localhost")
    computer = Computer()
    monkeypatch.setattr(join.shutil, "which", computer.which)
    monkeypatch.setattr(join, "gh_text", computer.gh_text)
    monkeypatch.setattr(join, "get_adapter", computer.get_adapter)
    return computer


def run(jam, capsys) -> tuple[int, str]:
    code = join.cmd_join(jam.cfg, None)
    return code, capsys.readouterr().out


def missing(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("[MISSING]")]


def test_all_ok(jam, pc, capsys):
    code, out = run(jam, capsys)
    assert code == 0 and not missing(out)
    assert "Everything is in place." in out and "slices/pal/" in out and "`pal`" in out
    for step in ("jamwich slice new <idea>", "jamwich play", "jamwich submit"):
        assert step in out
    assert pc.installed == 1


def test_owner(jam, pc, capsys):
    pc.login = "host"
    code, out = run(jam, capsys)
    assert code == 0 and "slices/host/" in out


def test_git_identity(jam, pc, capsys):
    git(jam.root, "config", "--unset", "user.email")
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1
    assert "git config --global user.email" in missing(out)[0]


def test_no_git(jam, pc, capsys):
    pc.missing = {"git"}
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1 and "user.name" not in out


def test_no_gh(jam, pc, capsys):
    pc.missing = {"gh"}
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1 and "cli.github.com" in out
    assert "logged in" not in out and "roster" not in out and "slices/" not in out
    assert not pc.gh_calls and pc.installed == 1


def test_logged_out(jam, pc, capsys):
    pc.login = ""
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1 and "gh auth login" in out
    assert "can push" not in out and "roster" not in out


def test_no_repo_set(jam, pc, capsys):
    path = jam.root / "jamwich.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('"host/test-jam"', '""'), encoding="utf-8")
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1 and "ask @host" in out and "can push" not in out


def test_no_repo_access(jam, pc, capsys):
    pc.push = "false"
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1
    assert "https://github.com/host/test-jam/invitations" in out


def test_not_on_roster(jam, pc, capsys):
    pc.login = "stranger"
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1
    assert "ask @host to run `jamwich invite stranger`" in out and "git pull" in out
    assert "slices/" not in out


@pytest.mark.parametrize("error", [SystemExit("bad hash"), RuntimeError("bad hash"), OSError("bad hash")])
def test_engine_failure(jam, pc, capsys, error):
    pc.engine_error = error
    code, out = run(jam, capsys)
    assert code == 1 and len(missing(out)) == 1 and "bad hash" in missing(out)[0]
    assert "slices/pal/" in out


def test_engine_installs_despite_other_failures(jam, pc, capsys):
    pc.login = "stranger"
    run(jam, capsys)
    assert pc.installed == 1


def test_rendered_launchers_call_join_and_pass_the_scan(jam):
    for name in ("launcher.bat", "launcher.sh"):
        data = (jam.root / name).read_bytes()
        text = data.decode("ascii")
        assert "-m jamwich join" in text and "jamwich provision" not in text
        assert (b"\r\n" in data) == name.endswith(".bat")
        for line in text.splitlines():
            for rx, why in gates.LAUNCHER_PATTERNS:
                assert not re.search(rx, line), f"{name}: {why}: {line}"


def fake_modules(folder: Path) -> None:
    """Stand-ins for pip and jamwich, so `setup` runs without installing anything."""
    for name, body in (("pip", 'print("fake pip", *sys.argv[1:])'),
                       ("jamwich", 'print("fake jamwich", *sys.argv[1:])\n'
                                   'sys.exit(int(os.environ["FAKE_JOIN"]) if "join" in sys.argv else 0)')):
        (folder / name).mkdir(parents=True)
        (folder / name / "__init__.py").write_text("")
        (folder / name / "__main__.py").write_text(f"import os, sys\n{body}\n")


@pytest.mark.skipif(os.name != "nt", reason="batch file")
@pytest.mark.parametrize("join_code", [0, 1])
def test_bat_setup_flow(jam, tmp_path, join_code):
    fake_modules(tmp_path / "fake")
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "fake"), "FAKE_JOIN": str(join_code),
           "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]}

    def launch(option: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["cmd", "/c", str(jam.root / "launcher.bat"), option], env=env, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=60)

    proc = launch("setup")
    assert proc.returncode == join_code
    assert "fake pip install -r requirements-jam.txt" in proc.stdout and "fake jamwich join" in proc.stdout
    assert ("Setup finished" in proc.stdout) == (join_code == 0)
    assert ("Setup is not finished" in proc.stdout) == (join_code == 1)
    assert "Something went wrong" not in proc.stdout and "Play the game" not in proc.stdout
    assert "fake jamwich play" in launch("play").stdout


@pytest.mark.skipif(not shutil.which("sh"), reason="needs a POSIX shell")
@pytest.mark.parametrize("join_code", [0, 1])
def test_sh_setup_flow(jam, tmp_path, join_code):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python3"
    fake.write_text('#!/bin/sh\necho "fake $*"\ncase "$*" in *join) exit "$FAKE_JOIN" ;; esac\n', newline="\n")
    fake.chmod(0o755)
    env = {**os.environ, "FAKE_JOIN": str(join_code), "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}
    proc = subprocess.run([shutil.which("sh"), "launcher.sh", "setup"], cwd=jam.root, env=env, capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == join_code
    assert "fake -m jamwich join" in proc.stdout
    assert ("Setup finished" in proc.stdout) == (join_code == 0)
    assert ("Setup is not finished" in proc.stdout) == (join_code == 1)
