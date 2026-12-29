"""What an engine adapter supplies. The jam machinery itself knows nothing about any engine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Protocol

from ..config import Config

if TYPE_CHECKING:
    from ..android import Check, Device, Tools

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

    def content_ids(self, files: dict[str, str]) -> list[str]:
        """The content ids a slice's files register, as far as they are written out literally."""
        ...

    def rename_slice(self, root: Path, files: dict[str, str], prefix: str) -> dict[str, str]:
        """A copy of a slice's files whose content ids, and other project-wide names, start with `prefix`."""
        ...

    def needs_deps(self, path: str, line: str) -> bool:
        """True when an added line pulls in a package, addon or plugin."""
        ...

    def file_warnings(self, path: str, added: list[str]) -> list[str]:
        """Extra reviewer flags for engine config files."""
        ...

    def play_args(self, device: Device) -> list[str]:
        """Engine arguments that run the game in a window shaped like a phone, with touch controls on."""
        ...

    def android_tools(self, cfg: Config) -> Tools:
        """The JDK and Android SDK the engine will build with."""
        ...

    def android_checks(self, cfg: Config, root: Path) -> list[Check]:
        """What the engine and the project still need before an Android build."""
        ...

    def android_provision(self, cfg: Config) -> None:
        """Install what the engine needs to build for Android."""
        ...

    def android_export(self, cfg: Config, root: Path, out: Path, tools: Tools) -> StepResult:
        """Build the checkout as a debug Android app at `out`."""
        ...


def get_adapter(name: str) -> EngineAdapter:
    if name == "godot":
        from .godot.adapter import GodotAdapter
        return GodotAdapter()
    raise SystemExit(f'Unknown engine adapter "{name}". Available: godot')
