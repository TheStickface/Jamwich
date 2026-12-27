from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from jamwitch import scaffold
from jamwitch.config import CONFIG_NAME, load, set_value


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@localhost", "-c", "core.autocrlf=false",
                           *args], cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


class Jam:
    """A scaffolded jam in a git repo, with `host` as owner and `pal` as a participant."""

    def __init__(self, root: Path, scaffold_it: bool = True) -> None:
        self.root = root
        if scaffold_it:
            scaffold.create(root, name="Test Jam", owner="host", repo="host/test-jam")
        path = root / CONFIG_NAME
        path.write_text(set_value(path.read_text(encoding="utf-8"), "participants", "pal", '"pal"'), encoding="utf-8")
        git(root, "init", "-q", "-b", "main")
        self.commit("init")

    @property
    def cfg(self):
        return load(self.root)

    def write(self, rel: str, text: str | bytes) -> None:
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message: str) -> None:
        git(self.root, "add", "-A")
        if git(self.root, "status", "--porcelain").strip():
            git(self.root, "commit", "-qm", message)

    def branch(self, name: str = "work") -> None:
        git(self.root, "checkout", "-q", "-b", name)


@pytest.fixture
def jam(tmp_path: Path) -> Jam:
    return Jam(tmp_path / "jam")
