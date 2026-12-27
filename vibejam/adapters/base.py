"""What an engine adapter supplies. The jam machinery itself knows nothing about any engine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from ..config import Config

Pattern = tuple[str, str]  # (regex, reason), matched against each line a PR adds


@dataclass
class StepResult:
    ok: bool
    output: str = ""


@dataclass
class Step:
    name: str
    run: Callable[[], StepResult]


class EngineAdapter(Protocol):
    name: str
    code_suffixes: tuple[str, ...]
    hard_patterns: list[Pattern]  # automatic fail
    soft_patterns: list[Pattern]  # flagged for the reviewer

    def provision(self, cfg: Config) -> Path:
        """Install the pinned engine if needed and return its executable."""
        ...

    def ladder_steps(self, cfg: Config, root: Path) -> list[Step]:
        """Engine checks to run on a checkout: project check, parse gate, smoke test."""
        ...

    def registry_dump(self, cfg: Config, root: Path) -> tuple[StepResult, dict | None]:
        """Run the project's registry dump and return {kind: {id: fields}}."""
        ...

    def needs_deps(self, path: str, line: str) -> bool:
        """True when an added line pulls in a package, addon or plugin."""
        ...

    def file_warnings(self, path: str, added: list[str]) -> list[str]:
        """Extra reviewer flags for engine config files."""
        ...


def get_adapter(name: str) -> EngineAdapter:
    if name == "godot":
        from .godot.adapter import GodotAdapter
        return GodotAdapter()
    raise SystemExit(f'Unknown engine adapter "{name}". Available: godot')
