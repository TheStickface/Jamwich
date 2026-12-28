"""`jamwich join`: get a participant's computer ready and tell them where to build."""

from __future__ import annotations

import argparse
import shutil

from .adapters.base import get_adapter
from .config import Config
from .setup_repo import gh_text
from .util import sh


def cmd_join(cfg: Config, _args: argparse.Namespace) -> int:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, fix: str = "") -> None:
        checks.append((name, ok, fix))

    # A check that depends on a missing one is skipped, so each failure names its real cause.
    git = bool(shutil.which("git"))
    add("git is installed", git, "install git from git-scm.com")
    if git:
        for key, example in (("user.name", "Your Name"), ("user.email", "you@example.com")):
            add(f"git {key} is set", bool(sh("git", "config", key, cwd=cfg.root, check=False).strip()),
                f'run: git config --global {key} "{example}"')

    gh = bool(shutil.which("gh"))
    add("GitHub CLI is installed", gh, "install gh from cli.github.com")
    login = gh_text("api", "user", "--jq", ".login") if gh else ""
    if gh:
        add("GitHub CLI is logged in", bool(login), "run: gh auth login")
    add("repository is set in jamwich.toml", bool(cfg.repo), f"ask @{cfg.owner} to set it, then run: git pull")

    handle = cfg.handle_of(login) if login else None
    if login:
        if cfg.repo:
            add(f"@{login} can push to {cfg.repo}",
                gh_text("api", f"repos/{cfg.repo}", "--jq", ".permissions.push") == "true",
                f"accept the invitation at https://github.com/{cfg.repo}/invitations, or ask @{cfg.owner} for access")
        add(f"@{login} is on the roster", handle is not None,
            f"ask @{cfg.owner} to run `jamwich invite {login}`, then run: git pull")

    # The engine is installed even when something above is missing, so the game can be played meanwhile.
    engine = f"{cfg.engine} {cfg.engine_version} is installed"
    try:
        get_adapter(cfg.engine).provision(cfg)
        add(engine, True)
    except (SystemExit, RuntimeError, OSError) as exc:
        add(engine, False, f"{exc} (then run: jamwich join)")

    for name, ok, fix in checks:
        print(f"[{'OK' if ok else 'MISSING'}] {name}" + ("" if ok else f"  ->  {fix}"))
    missing = sum(not ok for _, ok, _ in checks)
    print(f"\n{'Everything is in place.' if not missing else f'{missing} item(s) need attention.'}")
    if handle:
        print(f"\nYou are `{handle}`. Build in {cfg.slices_dir}/{handle}/\n"
              "Next:\n"
              "  jamwich slice new <idea>      start a slice\n"
              "  jamwich play                  try the game\n"
              '  jamwich submit --idea "..."  check, push and open your pull request')
    return 1 if missing else 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("join", help="for participants: check this computer, install the engine, show your folder")
    parser.set_defaults(fn=cmd_join)
