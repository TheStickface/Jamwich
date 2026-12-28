"""The `jamwich` command."""

from __future__ import annotations

import argparse
import subprocess
import sys

from . import __version__, android, board, ci, gates, inspect_pr, join, ladder, leaderboard, scope, setup_repo, slices, submit, ui
from .adapters.base import get_adapter
from .config import Config, ConfigError, load
from .util import utf8_streams


def cmd_provision(cfg: Config, _args: argparse.Namespace) -> int:
    print(get_adapter(cfg.engine).provision(cfg))
    return 0


def cmd_scope(cfg: Config, _args: argparse.Namespace) -> int:
    fails = scope.check(cfg, cfg.root)
    print("\n".join(fails) if fails else "scope lint: OK")
    return 1 if fails else 0


def cmd_check(cfg: Config, args: argparse.Namespace) -> int:
    """What a participant runs before pushing: the PR gates on their branch, then the ladder."""
    from .util import sh, uncommitted
    author = args.author or setup_repo.gh_text("api", "user", "--jq", ".login")
    if not author:
        raise SystemExit("Pass --author with your GitHub login, or log in with `gh auth login`.")
    main = f"origin/{cfg.main_branch}"
    subprocess.run(["git", "fetch", "--quiet", "origin", cfg.main_branch], cwd=cfg.root, capture_output=True)
    if uncommitted(cfg.root):
        print("Note: uncommitted changes are tested by the ladder but not seen by the gates. Commit first.\n")
    rep = gates.Report(f"{cfg.name} PR gates")
    base = sh("git", "merge-base", main, "HEAD", cwd=cfg.root).strip()
    gates.run_gates(cfg, base, "HEAD", author, False, rep)
    print(rep.render())
    code = ladder.run(cfg, cfg.root)
    ok = not rep.fails and code == 0
    print("\nCHECK " + ("OK: ready to push" if ok else "FAIL: fix the items above before opening a PR"))
    return 0 if ok else 1


def engine_run(cfg: Config, extra: list[str]) -> int:
    exe = get_adapter(cfg.engine).provision(cfg)
    return subprocess.run([str(exe), "--path", str(cfg.root), *extra]).returncode


def cmd_play(cfg: Config, args: argparse.Namespace) -> int:
    extra = get_adapter(cfg.engine).play_args(android.DEVICES[args.device]) if args.device else []
    print("Importing new assets...")
    engine_run(cfg, ["--headless", "--import"])
    shape = f" as on {android.DEVICES[args.device].about}; the mouse is your finger" if args.device else ""
    print(f"Starting {cfg.name}{shape}. Any errors are listed here when you close the game.")
    return engine_run(cfg, extra)


def cmd_editor(cfg: Config, _args: argparse.Namespace) -> int:
    return engine_run(cfg, ["--editor"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jamwich", description="Run a vibecode game jam with friends.")
    parser.add_argument("--version", action="version", version=f"jamwich {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)
    ui.add_parser(sub)
    setup_repo.add_parsers(sub)
    join.add_parser(sub)
    slices.add_parser(sub)
    sub.add_parser("provision", help="install the pinned engine").set_defaults(fn=cmd_provision)
    play = sub.add_parser("play", help="run the game")
    play.add_argument("--device", choices=sorted(android.DEVICES), default="",
                      help="run in a window shaped like this device, with the touch controls on")
    play.set_defaults(fn=cmd_play)
    android.add_parser(sub)
    sub.add_parser("editor", help="open the project in the engine's editor").set_defaults(fn=cmd_editor)
    sub.add_parser("scope", help="run the scope lint alone").set_defaults(fn=cmd_scope)
    check = sub.add_parser("check", help="run the PR gates and the ladder on your branch before you push")
    check.add_argument("--author", default="", help="your GitHub login (default: the gh login)")
    check.set_defaults(fn=cmd_check)
    submit.add_parser(sub)
    inspect_pr.add_parser(sub)
    ladder.add_parser(sub)
    gates.add_parser(sub)
    board.add_parser(sub)
    leaderboard.add_parser(sub)
    ci.add_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    utf8_streams()
    if argv is None and len(sys.argv) == 1 and getattr(sys, "frozen", False):
        argv = ["ui"]  # the packaged app was double-clicked
    args = build_parser().parse_args(argv)
    try:
        if getattr(args, "no_config", False):
            return args.fn(args)
        return args.fn(load(), args)
    except (ConfigError, RuntimeError) as exc:
        print(f"jamwich: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
