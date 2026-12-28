"""Loads jamwich.toml, the one file that describes a jam."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONFIG_NAME = "jamwich.toml"
# Files that steer AI agents. Always owner-only, also in jams made before an agent was supported.
AGENT_FILES = [".agents/**", ".claude/**", ".codex/**", ".gemini/**", ".opencode/**", ".cursor/**", "opencode.json*",
               "AGENTS.md", "CLAUDE.md", "GEMINI.md"]
TIERS = ("small", "medium", "large")
STARTERS = ("blank", "arena")  # "blank" is the template alone; the others are laid over it from starters/<name>/

ANDROID_ARCHS = ("armeabi-v7a", "arm64-v8a", "x86", "x86_64")  # arm64-v8a: phones; x86_64: emulators on a PC
ANDROID_PACKAGE = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+")


class ConfigError(Exception):
    pass


@dataclass
class Ratio:
    kind: str
    label: str
    num: list[str]
    den: list[str]
    max: float


@dataclass
class Forbid:
    from_domain: str
    to_domains: list[str]
    reason: str


@dataclass
class Config:
    root: Path
    name: str
    owner: str
    repo: str
    main_branch: str
    noun: str
    slices_dir: str
    starter_handle: str
    tooling_install: str
    participants: dict[str, str]
    max_open_prs: int
    max_changed_lines_warn: int
    protected: list[str]
    protected_existing: list[str]
    dependency: list[str]
    forbidden_suffixes: list[str]
    editable_launchers: list[str]
    deps_label: str
    points_enabled: bool
    impact: dict[str, int]
    clean_bonus: int
    engine: str
    engine_version: str
    smoke_marker: str
    claude_review: bool
    inspector_model: str
    contrib_mode: str
    actions: bool
    max_lines: dict[str, int]
    domains: dict[str, list[str]]
    forbid: list[Forbid]
    scope_exclude: list[str]
    balance_strict: bool
    balance_kinds: dict[str, dict[str, dict[str, float]]]
    ratios: list[Ratio] = field(default_factory=list)
    starter: str = "blank"
    android: bool = False
    android_package: str = ""
    android_archs: list[str] = field(default_factory=lambda: ["arm64-v8a", "x86_64"])
    android_include: list[str] = field(default_factory=list)
    android_exclude: list[str] = field(default_factory=list)

    def is_owner(self, login: str) -> bool:
        return login.lower() == self.owner.lower()

    def roster(self) -> dict[str, str]:
        """login -> handle for everyone who may open PRs. The owner is always on it."""
        out = dict(self.participants)
        if self.owner and not any(k.lower() == self.owner.lower() for k in out):
            out[self.owner] = re.sub(r"[^a-z0-9_]", "_", self.owner.lower())
        return out

    def roster_login(self, login: str) -> str | None:
        return next((k for k in self.roster() if k.lower() == login.lower()), None)

    def handle_of(self, login: str) -> str | None:
        key = self.roster_login(login)
        return self.roster()[key] if key else None


def find_root(start: Path | str | None = None) -> Path:
    here = Path(start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / CONFIG_NAME).is_file():
            return folder
    raise ConfigError(f"No {CONFIG_NAME} found in {here} or above it. Run this inside a jam repo.")


def _table(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ConfigError(f"[{key}] must be a table")
    return value


def _strings(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{where} must be a list of strings")
    return value


def _android(table: dict[str, Any]) -> dict[str, Any]:
    """The [android] settings. A jam without the section has no Android build."""
    enabled = bool(table.get("enabled", False))
    package = str(table.get("package", ""))
    if enabled and not ANDROID_PACKAGE.fullmatch(package):
        raise ConfigError('[android] package must look like "com.yourname.yourgame": lowercase words joined by dots')
    archs = _strings(table.get("architectures", ["arm64-v8a", "x86_64"]), "android.architectures")
    if not archs or not set(archs) <= set(ANDROID_ARCHS):
        raise ConfigError(f"[android] architectures must be one or more of: {', '.join(ANDROID_ARCHS)}")
    filters = {key: _strings(table.get(key, []), f"android.{key}") for key in ("include", "exclude")}
    for key, globs in filters.items():
        if any(not g or re.search(r'[,"\\\s]', g) for g in globs):
            raise ConfigError(f"[android] {key} entries are file patterns without commas, quotes or spaces")
    return {"android": enabled, "android_package": package, "android_archs": archs,
            "android_include": filters["include"], "android_exclude": filters["exclude"]}


def load(root: Path | str | None = None) -> Config:
    root = find_root(root)
    try:
        data = tomllib.loads((root / CONFIG_NAME).read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{CONFIG_NAME} is not valid TOML: {exc}") from exc
    return parse(data, root)


def parse(data: dict[str, Any], root: Path) -> Config:
    jam, paths, points = _table(data, "jam"), _table(data, "paths"), _table(data, "points")
    limits, engine, inspector = _table(data, "limits"), _table(data, "engine"), _table(data, "inspector")
    scope, balance = _table(data, "scope"), _table(data, "balance")

    mode = _table(data, "contrib").get("mode", "branches")
    if mode != "branches":
        raise ConfigError(f'[contrib] mode = "{mode}" is not supported yet; only "branches" is.')
    starter = str(jam.get("starter", "blank"))
    if starter not in STARTERS:
        raise ConfigError(f'[jam] starter = "{starter}" is unknown; use one of: {", ".join(STARTERS)}')
    participants = _table(data, "participants")
    if not all(isinstance(v, str) and re.fullmatch(r"[a-z0-9_]+", v) for v in participants.values()):
        raise ConfigError("[participants] maps a GitHub login to a handle of lowercase letters, digits and _")
    impact = {"none": 0, **{tier: int(points.get(tier, default)) for tier, default in zip(TIERS, (1, 3, 5))}}
    if not impact["small"] <= impact["medium"] <= impact["large"]:
        raise ConfigError("[points] must have small <= medium <= large")

    kinds: dict[str, dict[str, dict[str, float]]] = {}
    for kind, fields in _table(balance, "kinds").items():
        kinds[kind] = {}
        for name, rng in fields.items():
            if not isinstance(rng, dict) or not {"min", "max"} <= set(rng) or rng["min"] > rng["max"]:
                raise ConfigError(f"[balance.kinds.{kind}] {name} needs min and max, with min <= max")
            kinds[kind][name] = {"min": rng["min"], "max": rng["max"]}
    ratios = [Ratio(r["kind"], r.get("label", "ratio"), _strings(r["num"], "ratio num"),
                    _strings(r.get("den", []), "ratio den"), float(r["max"])) for r in balance.get("ratios", [])]
    forbid = [Forbid(f["from"], _strings(f["to"], "scope.forbid to"), f.get("reason", ""))
              for f in scope.get("forbid", [])]
    domains = {k: _strings(v, f"scope.domains.{k}") for k, v in _table(scope, "domains").items()}
    for rule in forbid:
        for name in (rule.from_domain, *rule.to_domains):
            if name not in domains:
                raise ConfigError(f"[[scope.forbid]] names the unknown domain '{name}'")

    return Config(
        root=root,
        name=str(jam.get("name", "My Jam")),
        owner=str(jam.get("owner", "")),
        repo=str(jam.get("repo", "")),
        main_branch=str(jam.get("main_branch", "main")),
        noun=str(jam.get("noun", "jammer")),
        slices_dir=str(jam.get("slices_dir", "slices")).strip("/"),
        starter_handle=str(jam.get("starter_handle", "starter")),
        tooling_install=str(_table(data, "tooling").get("install", "jamwich")),
        participants=dict(participants),
        max_open_prs=int(limits.get("max_open_prs", 3)),
        max_changed_lines_warn=int(limits.get("max_changed_lines_warn", 3000)),
        protected=list(dict.fromkeys([*_strings(paths.get("protected", []), "paths.protected"), *AGENT_FILES])),
        protected_existing=_strings(paths.get("protected_existing", []), "paths.protected_existing"),
        dependency=_strings(paths.get("dependency", []), "paths.dependency"),
        forbidden_suffixes=_strings(paths.get("forbidden_suffixes", []), "paths.forbidden_suffixes"),
        editable_launchers=_strings(paths.get("editable_launchers", []), "paths.editable_launchers"),
        deps_label=str(paths.get("deps_label", "deps-approved")),
        points_enabled=bool(points.get("enabled", True)),
        impact=impact,
        clean_bonus=int(points.get("clean_landing", 1)),
        engine=str(engine.get("adapter", "godot")),
        engine_version=str(engine.get("version", "4.8-stable")),
        smoke_marker=str(engine.get("smoke_marker", "JAM_SMOKE_OK")),
        claude_review=bool(inspector.get("claude_review", False)),
        inspector_model=str(inspector.get("model", "claude-opus-5-6")),
        contrib_mode=mode,
        actions=bool(_table(data, "automation").get("actions", False)),
        max_lines={k: int(v) for k, v in _table(scope, "max_lines").items()},
        domains=domains,
        forbid=forbid,
        scope_exclude=_strings(scope.get("exclude", []), "scope.exclude"),
        balance_strict=bool(balance.get("strict", True)),
        balance_kinds=kinds,
        ratios=ratios,
        starter=starter,
        **_android(_table(data, "android")),
    )


def set_value(text: str, section: str, key: str, value: str) -> str:
    """Set `key = value` (value already TOML-formatted) inside [section], keeping the rest of the file as written."""
    lines = text.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == f"[{section}]")
    except StopIteration:
        return text.rstrip("\n") + f"\n\n[{section}]\n{key} = {value}\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    pattern = re.compile(rf"^\s*(?:{re.escape(key)}|\"{re.escape(key)}\")\s*=")
    for i in range(start + 1, end):
        if pattern.match(lines[i]):
            lines[i] = f"{key} = {value}"
            break
    else:
        last = max((i for i in range(start, end) if lines[i].strip()), default=start)
        lines.insert(last + 1, f"{key} = {value}")
    out = "\n".join(lines) + "\n"
    tomllib.loads(out)
    return out


def toml_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
