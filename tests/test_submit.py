"""`jamwich submit`, with gh stubbed and a local bare repo as origin."""

from __future__ import annotations

import json
import subprocess

import pytest

from jamwich import cli, submit
from jamwich.cli import main

from conftest import Jam, git

REAL_RUN = subprocess.run


class Gh:
    def __init__(self) -> None:
        self.branch_prs: list = []
        self.author_prs: list = []
        self.calls: list[list[str]] = []
        self.body = ""

    def run(self, cmd, *args, **kwargs):
        if cmd[0] != "gh":
            return REAL_RUN(cmd, *args, **kwargs)
        self.calls.append(list(cmd))
        out = ""
        if cmd[1:3] == ["pr", "list"]:
            out = json.dumps(self.branch_prs if "--head" in cmd else self.author_prs)
        elif cmd[1:3] == ["pr", "create"]:
            self.body = kwargs["input"]
            out = "https://github.com/host/test-jam/pull/1\n"
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def created(self) -> list[list[str]]:
        return [c for c in self.calls if c[1:3] == ["pr", "create"]]


class Setup:
    def __init__(self, jam: Jam, origin, gh: Gh) -> None:
        self.jam, self.origin, self.gh = jam, origin, gh
        self.check_code = 0
        self.checked: list[str] = []

    def pushed(self) -> bool:
        return "refs/heads/work" in git(self.origin, "for-each-ref", "--format=%(refname)")

    def submit(self, *args: str) -> int:
        return main(["submit", "--author", "pal", *args])


@pytest.fixture
def setup(jam, tmp_path, monkeypatch) -> Setup:
    origin = tmp_path / "origin.git"
    origin.mkdir()
    git(origin, "init", "-q", "--bare", "-b", "main")
    git(jam.root, "remote", "add", "origin", str(origin))
    git(jam.root, "push", "-q", "origin", "main")
    jam.branch()
    jam.write("slices/pal/a/note.txt", "a\n")
    jam.commit("work")
    gh = Gh()
    out = Setup(jam, origin, gh)

    def check(cfg, args) -> int:
        out.checked.append(args.author)
        return out.check_code

    monkeypatch.setattr(cli, "cmd_check", check)
    monkeypatch.setattr(subprocess, "run", gh.run)
    monkeypatch.setattr(submit.shutil, "which", lambda name: name)
    monkeypatch.chdir(jam.root)
    return out


def test_checks_pushes_and_opens_the_pr(setup):
    assert setup.submit("--idea", "Ice cannon", "--idea", "Penguin\nboss") == 0
    assert setup.checked == ["pal"] and setup.pushed()
    [cmd] = setup.gh.created()
    assert cmd[cmd.index("--base") + 1] == "main" and cmd[cmd.index("--repo") + 1] == "host/test-jam"
    assert cmd[cmd.index("--title") + 1] == "Ice cannon" and cmd[cmd.index("--body-file") + 1] == "-"
    assert "- Ice cannon\\n- Penguin boss\\n" in repr(setup.gh.body)
    assert not [c for c in setup.gh.calls if c[1:3] not in (["pr", "list"], ["pr", "create"])]


def test_title_option(setup):
    assert setup.submit("--idea", "x", "--title", "Big one") == 0
    [cmd] = setup.gh.created()
    assert cmd[cmd.index("--title") + 1] == "Big one"


def test_idea_is_required(setup):
    with pytest.raises(SystemExit):
        setup.submit()


def test_failed_check_pushes_nothing(setup, capsys):
    setup.check_code = 1
    assert setup.submit("--idea", "x") == 1
    assert not setup.pushed() and not setup.gh.created()
    assert "Nothing was pushed" in capsys.readouterr().out


def test_dry_run(setup, capsys):
    assert setup.submit("--idea", "x", "--dry-run") == 0
    assert setup.checked and not setup.pushed() and not setup.gh.created()
    out = capsys.readouterr().out
    assert "git push -u origin work" in out and "- x" in out


def stops(setup: Setup, match: str) -> None:
    with pytest.raises(SystemExit, match=match):
        setup.submit("--idea", "x")
    assert not setup.checked and not setup.pushed() and not setup.gh.created()


def test_stops_on_main(setup):
    git(setup.jam.root, "checkout", "-q", "main")
    stops(setup, "You are on main")


def test_stops_on_detached_head(setup):
    git(setup.jam.root, "checkout", "-q", "--detach")
    stops(setup, "detached")


def test_stops_on_uncommitted_changes(setup):
    setup.jam.write("slices/pal/a/new.txt", "new\n")
    stops(setup, "slices/pal/a/new.txt")


def test_the_engines_untracked_uid_files_do_not_count(setup):
    setup.jam.write("core/main.gd.uid", "uid://abc\n")
    assert setup.submit("--idea", "x") == 0
    assert setup.pushed()


def test_stops_without_commits(setup):
    git(setup.jam.root, "checkout", "-q", "-b", "empty", "main")
    stops(setup, "no commits beyond origin/main")


def test_stops_at_the_pr_limit(setup):
    setup.gh.author_prs = [{"number": n} for n in (4, 5, 6)]
    stops(setup, "PR 4, PR 5, PR 6")


def test_existing_pr_is_only_pushed_to_even_at_the_limit(setup, capsys):
    setup.gh.author_prs = [{"number": n} for n in (4, 5, 6)]
    setup.gh.branch_prs = [{"url": "https://x/pull/4", "isCrossRepository": False}]
    assert setup.submit("--idea", "x") == 0
    assert setup.pushed() and not setup.gh.created()
    assert "https://x/pull/4" in capsys.readouterr().out


def test_never_forces_a_push(setup):
    assert setup.submit("--idea", "x") == 0
    git(setup.jam.root, "commit", "--amend", "-qm", "rewritten")
    assert setup.submit("--idea", "x") == 2  # the rejected push is reported, not forced
