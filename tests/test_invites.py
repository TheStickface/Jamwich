from __future__ import annotations

import io
import subprocess

import pytest

from jamwich import invites, setup_repo
from jamwich.config import load

from conftest import git
from test_setup import in_jam, snapshot

REMINDER = "Commit jamwich.toml and BOARD.md to main"
FILES = ["BOARD.md", "jamwich.toml"]


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def no_github(monkeypatch):
    monkeypatch.setattr(setup_repo, "gh_text", lambda *a: "")
    monkeypatch.setattr(setup_repo, "run_commands", lambda cmds, dry_run: 0)
    monkeypatch.setattr(setup_repo.sys, "stdin", io.StringIO())
    for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(key, "test")
    for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(key, "test@localhost")


@pytest.fixture
def origin(jam, tmp_path):
    git(jam.root, "config", "core.autocrlf", "false")
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    git(jam.root, "remote", "add", "origin", str(bare))
    git(jam.root, "push", "-q", "origin", "main")
    return bare


def head(root, ref="main") -> str:
    return git(root, "rev-parse", ref).strip()


def test_prompt_and_message_carry_real_values():
    prompt = invites.agent_prompt("Goblin Jam", "host/goblins", "New-Friend", "new_friend", "slices")
    for part in ("Goblin Jam", "host/goblins", "New-Friend", "slices/new_friend/", "README.md", "AGENTS.md",
                 "python -m jamwich join", "python3", ".agents/skills/add-slice/SKILL.md", invites.IDEA):
        assert part in prompt
    assert "Claude" not in prompt
    one = invites.message("Goblin Jam", "host/goblins", "slices", {"New-Friend": "new_friend"})
    for part in ("https://github.com/host/goblins/invitations", "Git, Python 3.11", "GitHub CLI", "gh auth login",
                 "clone host/goblins", ".\\launcher.bat setup", "sh launcher.sh setup", prompt):
        assert part in one
    group = invites.message("Goblin Jam", "host/goblins", "slices", {"a": "a", "b": "b"})
    assert "Prompt for @a" in group and "slices/b/" in group and group.count("gh auth login") == 1


def test_push_commits_only_the_roster_and_leaves_other_work(jam, origin, capsys):
    jam.write("staged.txt", "staged")
    git(jam.root, "add", "staged.txt")
    jam.write("README.md", "half done")
    jam.write("loose.txt", "loose")
    before = git(jam.root, "status", "--porcelain")
    assert in_jam(jam, "invite", "@friend", "--skip-github", "--push") == 0
    assert git(jam.root, "status", "--porcelain") == before
    assert git(jam.root, "show", "--name-only", "--format=", "HEAD").split() == FILES
    assert head(origin) == head(jam.root)
    assert 'friend' in git(origin, "show", "main:jamwich.toml")
    out = capsys.readouterr().out
    assert "slices/friend/" in out and "https://github.com/host/test-jam/invitations" in out and REMINDER not in out


@pytest.mark.parametrize("answer, pushed", [("y\n", True), ("n\n", False), ("", False)])
def test_asks_on_a_terminal(jam, origin, monkeypatch, capsys, answer, pushed):
    asked = []
    monkeypatch.setattr(setup_repo.sys, "stdin", Terminal())
    monkeypatch.setattr("builtins.input", lambda q: asked.append(q) or answer.strip())
    before = head(jam.root)
    assert in_jam(jam, "invite", "friend", "--skip-github") == 0
    assert len(asked) == 1
    assert (head(jam.root) != before) is pushed and head(origin) == head(jam.root)
    assert (REMINDER in capsys.readouterr().out) is not pushed


def test_without_a_terminal_or_push_it_only_says_what_to_commit(jam, origin, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda q: pytest.fail("asked"))
    before = head(jam.root)
    assert in_jam(jam, "invite", "friend", "--skip-github") == 0
    assert head(jam.root) == before == head(origin)
    assert load(jam.root).participants["friend"] == "friend"
    assert REMINDER in capsys.readouterr().out


def test_refuses_to_commit_off_the_main_branch(jam, origin, capsys):
    jam.branch()
    before = head(jam.root, "HEAD")
    assert in_jam(jam, "invite", "friend", "--skip-github", "--push") == 1
    assert head(jam.root, "HEAD") == before == head(origin)
    assert "not on main" in capsys.readouterr().out


@pytest.mark.parametrize("name", FILES)
def test_refuses_to_commit_earlier_edits_to_the_roster_files(jam, origin, capsys, name):
    jam.write(name, (jam.root / name).read_text(encoding="utf-8") + "\n# mine\n")
    before = head(jam.root)
    assert in_jam(jam, "invite", "friend", "--skip-github", "--push") == 1
    assert head(jam.root) == before == head(origin)
    assert "already had uncommitted changes" in capsys.readouterr().out


def test_a_failed_push_keeps_the_commit(jam, tmp_path, capsys):
    git(jam.root, "remote", "add", "origin", str(tmp_path / "nowhere.git"))
    before = head(jam.root)
    assert in_jam(jam, "invite", "friend", "--skip-github", "--push") == 1
    assert head(jam.root) != before and head(jam.root, "HEAD~1") == before
    out = capsys.readouterr().out
    assert "The push failed" in out and "git push origin main" in out


def test_dry_run_changes_nothing(jam, origin, capsys):
    files, before = snapshot(jam), head(jam.root)
    assert in_jam(jam, "invite", "friend", "--push", "--dry-run") == 0
    assert snapshot(jam) == files and head(jam.root) == before == head(origin)
    assert "slices/friend/" in capsys.readouterr().out


def test_host_is_told_when_the_tooling_is_private(jam, monkeypatch, capsys):
    monkeypatch.setattr(setup_repo, "gh_text", lambda *a: "true")
    assert in_jam(jam, "invite", "friend") == 0
    message, note = capsys.readouterr().out.split("Note for you, not for them")
    assert "private" in note and "private" not in message.split("Send this to @friend")[1]
