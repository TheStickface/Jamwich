"""The `vibejam` command."""

from __future__ import annotations

import argparse
import subprocess
import sys

from . import __version__, board, ci, gates, ladder, leaderboard, scope, setup_repo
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


def engine_run(cfg: Config, extra: list[str]) -> int:
    exe = get_adapter(cfg.engine).provision(cfg)
    return subprocess.run([str(exe), "--path", str(cfg.root), *extra]).returncode


def cmd_play(cfg: Config, _args: argparse.Namespace) -> int:
    print("Importing new assets...")
    engine_run(cfg, ["--headless", "--import"])
    print(f"Starting {cfg.name}. Any errors are listed here when you close the game.")
    return engine_run(cfg, [])


def cmd_editor(cfg: Config, _args: argparse.Namespace) -> int:
    return engine_run(cfg, ["--editor"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vibejam", description="Run a vibecode game jam with friends.")
    parser.add_argument("--version", action="version", version=f"vibejam-core {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)
    setup_repo.add_parsers(sub)
    sub.add_parser("provision", help="install the pinned engine").set_defaults(fn=cmd_provision)
    sub.add_parser("play", help="run the game").set_defaults(fn=cmd_play)
    sub.add_parser("editor", help="open the project in the engine's editor").set_defaults(fn=cmd_editor)
    sub.add_parser("scope", help="run the scope lint alone").set_defaults(fn=cmd_scope)
    ladder.add_parser(sub)
    gates.add_parser(sub)
    board.add_parser(sub)
    leaderboard.add_parser(sub)
    ci.add_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    utf8_streams()
    args = build_parser().parse_args(argv)
    try:
        if getattr(args, "no_config", False):
            return args.fn(args)
        return args.fn(load(), args)
    except (ConfigError, RuntimeError) as exc:
        print(f"vibejam: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
