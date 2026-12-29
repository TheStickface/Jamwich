"""Create a jam from the packaged template, and re-render its generated files from jamwich.toml.

A starter is a folder in starters/ laid over the template: its files are added to the jam or replace the
template's. Two of its files are not copied: _config.toml is appended to jamwich.toml, and _readme.md is the
text of the README's "The game right now" section.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import DEFAULT_INSTALL, board
from .config import ANDROID_ARCHS, CONFIG_NAME, STARTERS, Config, load, set_value, toml_string
from .util import matches

TEMPLATE = Path(__file__).parent / "template"
STARTER_ROOT = Path(__file__).parent / "starters"
EXTRA_CONFIG, GAME_TEXT = "_config.toml", "_readme.md"
NO_GAME = "There is no game yet: the main scene lists what the slices registered."
# Copied byte for byte; every other file is UTF-8 text with @@NAME@@ placeholders.
BINARY_SUFFIXES = (".png", ".ogg", ".wav")
PLACEHOLDER = re.compile(r"@@([A-Z_]+)@@")
# Files that are generated from jamwich.toml and safe to write again. Game files are never rewritten.
GENERATED = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", "CODEOWNERS", "requirements-jam.txt", "slices/README.md",
             ".agents/skills/inspect-pr/SKILL.md", ".claude/skills/inspect-pr/SKILL.md",
             ".agents/skills/add-slice/SKILL.md", ".claude/skills/add-slice/SKILL.md", ".github/workflows/*.yml",
             "export_presets.cfg"]
README = "README.md"
OWNER_NOTE = re.compile(r"(?m)^\*Owner: describe the game here .*\*$")
WORKFLOWS = ".github/workflows/*.yml"
ANDROID_PRESET = "export_presets.cfg"  # written only while [android] enabled is on
ANDROID_README = """
### On a phone

The game also runs on Android. To try the phone layout on your computer, with the mouse as your finger:

```bash
jamwich play --device phone      # also: tablet, fold, phone-portrait
```

To put it on a real phone, switch on USB debugging on the phone, plug it in and run:

```bash
jamwich android doctor           # says what your computer still needs (a JDK and the Android SDK)
jamwich android run              # builds the app, installs it and starts it
```

`jamwich android build` only makes the file, in `build/android/`, which you can send to a tester to install.
"""
ANDROID_RULE = ("- **Phones:** the game also runs on Android, so everything must work by touch. On-screen controls "
                "come from `core/mobile/` (`JamTouchControls` presses the same input actions as the keyboard; "
                "`JamSafeArea` keeps HUD clear of notches). Read input through actions, never keys directly, and "
                "check the layout with `jamwich play --device phone`.\n")


def android_package(owner: str, name: str) -> str:
    """A default app id for a new jam, such as com.host.testjam. Each part must start with a letter."""
    def part(text: str, fallback: str) -> str:
        word = re.sub(r"[^a-z0-9]", "", text.lower())
        return word if word[:1].isalpha() else fallback + word
    return f"com.{part(owner, 'jam')}.{part(name, 'game')}"


def template_files(starter: str = "blank") -> list[tuple[Path, str]]:
    """(source file, path inside a jam). `dot-x` in the template becomes `.x` in the jam.

    A starter's file replaces the template's file at the same path.
    """
    out: dict[str, Path] = {}
    for root in (TEMPLATE, *([] if starter == "blank" else [STARTER_ROOT / starter])):
        for src in sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            parts = [("." + part[4:]) if part.startswith("dot-") else part for part in src.relative_to(root).parts]
            if parts[-1] not in (EXTRA_CONFIG, GAME_TEXT):
                out["/".join(parts)] = src
    return [(src, rel) for rel, src in sorted(out.items())]


def starter_text(starter: str, name: str) -> str:
    """One of a starter's special files, or "" when it has none."""
    path = STARTER_ROOT / starter / name
    return path.read_text(encoding="utf-8") if starter != "blank" and path.is_file() else ""


def points_rule(cfg: Config) -> str:
    if not cfg.points_enabled:
        return "A PASS is squash-merged by the owner."
    tiers = f"{cfg.impact['small']}, {cfg.impact['medium']} or {cfg.impact['large']}"
    bonus = (f", plus {cfg.clean_bonus} for a clean landing (no failed inspection by the owner)"
             if cfg.clean_bonus else "")
    return ("A PASS is squash-merged and earns the author points on [`BOARD.md`](BOARD.md) for each separate idea "
            f"in it: {tiers} for impact on the game (small, medium, large, judged by the inspector){bonus}. "
            "Splitting work up earns nothing extra. The scoring table is in [`BOARD.md`](BOARD.md).")


def values(cfg: Config) -> dict[str, str]:
    image = board.leaderboard_url(cfg)
    vals = {
        "JAM_NAME": cfg.name,
        "OWNER": cfg.owner or "OWNER",
        "REPO": cfg.repo,
        "MAIN": cfg.main_branch,
        "NOUN": cfg.noun,
        "SLICES": cfg.slices_dir,
        "TOOLING": cfg.tooling_install,
        "ENGINE_VERSION": cfg.engine_version,
        "ENGINE_MINOR": ".".join(cfg.engine_version.split("-")[0].split(".")[:2]),
        "SMOKE_MARKER": cfg.smoke_marker,
        "MAX_PRS": str(cfg.max_open_prs),
        "DEPS_LABEL": cfg.deps_label,
        "POINTS_RULE": points_rule(cfg),
        "SCORING": "\n".join(board.scoring_guide(cfg)),
        "LEADERBOARD": f"[![{cfg.name} leaderboard]({image})](BOARD.md)\n\n" if image else "",
        "ANDROID_README": ANDROID_README if cfg.android else "",
        "ANDROID_RULE": ANDROID_RULE if cfg.android else "",
        "ANDROID_PACKAGE": cfg.android_package,
        "ANDROID_INCLUDE": ",".join(cfg.android_include),
        "ANDROID_EXCLUDE": ",".join(cfg.android_exclude),
        "ANDROID_ARCHS": "\n".join(f"architectures/{arch}={str(arch in cfg.android_archs).lower()}"
                                   for arch in ANDROID_ARCHS),
    }
    game = starter_text(cfg.starter, GAME_TEXT).strip()
    vals["GAME"] = render_text(game, vals) if game else NO_GAME
    return vals


def render_text(text: str, vals: dict[str, str]) -> str:
    def swap(match: re.Match) -> str:
        if match.group(1) not in vals:
            raise KeyError(f"unknown template placeholder {match.group(0)}")
        return vals[match.group(1)]
    return PLACEHOLDER.sub(swap, text)


def write_file(dest: Path, text: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    newline = "\r\n" if dest.suffix == ".bat" else "\n"
    dest.write_text(text, encoding="utf-8", newline=newline)


def jam_path(cfg: Config, rel: str) -> str:
    """The template's `slices/` folder is written under the jam's own slices directory name."""
    return cfg.slices_dir + rel[len("slices"):] if rel == "slices" or rel.startswith("slices/") else rel


def render(cfg: Config, only: list[str] | None = None) -> list[str]:
    """Write template files into the jam. `only` limits it to matching template paths.

    The GitHub Actions workflows are written only when [automation] actions is on, and removed when it is off.
    The Android export preset follows [android] enabled in the same way.
    """
    vals, written = values(cfg), []
    for src, rel in template_files(cfg.starter):
        if rel == CONFIG_NAME or (only is not None and not matches(rel, only)):
            continue
        target = jam_path(cfg, rel)
        if (matches(rel, [WORKFLOWS]) and not cfg.actions) or (rel == ANDROID_PRESET and not cfg.android):
            (cfg.root / target).unlink(missing_ok=True)
            continue
        if src.suffix in BINARY_SUFFIXES:
            (cfg.root / target).parent.mkdir(parents=True, exist_ok=True)
            (cfg.root / target).write_bytes(src.read_bytes())
        else:
            write_file(cfg.root / target, render_text(src.read_text(encoding="utf-8"), vals))
        written.append(target)
    return written


def create(dest: Path, name: str, owner: str = "", repo: str = "", noun: str = "jammer", main: str = "main",
           slices: str = "slices", engine_version: str = "4.8-stable", tooling: str = DEFAULT_INSTALL,
           actions: bool = False, starter: str = "blank") -> Config:
    """Write a new jam into an empty (or missing) folder."""
    if starter not in STARTERS:
        raise SystemExit(f"Unknown starter '{starter}'; use one of: {', '.join(STARTERS)}")
    if dest.exists() and any(p.name != ".git" for p in dest.iterdir()):
        raise SystemExit(f"{dest} is not empty; choose a new folder.")
    dest.mkdir(parents=True, exist_ok=True)
    toml = render_text((TEMPLATE / CONFIG_NAME).read_text(encoding="utf-8"), {
        "JAM_NAME": name.replace('"', "'"), "OWNER": owner, "REPO": repo, "MAIN": main, "NOUN": noun,
        "SLICES": slices, "ENGINE_VERSION": engine_version, "TOOLING": tooling,
        "ACTIONS": "true" if actions else "false", "ANDROID_PACKAGE": android_package(owner, name)})
    if starter != "blank":
        toml = set_value(toml, "jam", "starter", toml_string(starter)) + starter_text(starter, EXTRA_CONFIG)
    write_file(dest / CONFIG_NAME, toml)
    cfg = load(dest)
    render(cfg)
    board.render(cfg, board.load(cfg))
    return cfg


def describe_game(cfg: Config, pitch: str) -> None:
    """Put the owner's description in the jam README, in place of the note that asks for one."""
    readme = cfg.root / README
    write_file(readme, OWNER_NOTE.sub(lambda _m: pitch.strip(), readme.read_text(encoding="utf-8"), count=1))


def set_project_name(cfg: Config) -> None:
    """Keep the engine project's display name in step with the jam name."""
    project = cfg.root / "project.godot"
    if project.is_file():
        text = project.read_text(encoding="utf-8")
        name = cfg.name.replace('"', "'")
        write_file(project, re.sub(r'(?m)^config/name=".*"$', lambda _m: f'config/name="{name}"', text))
