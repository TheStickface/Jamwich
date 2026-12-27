"""The verification ladder: every check a checkout must pass before it may land.

  jamwitch ladder [--root PATH]

PATH defaults to this jam; point it at a PR merge worktree to test a PR. The config and the tooling
always come from the jam the command runs in (main), so a PR cannot weaken the checks it is judged by.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import balance, scope
from .adapters.base import Step, StepResult, get_adapter
from .config import Config

TAIL_LINES = 25


def build_steps(cfg: Config, root: Path) -> list[Step]:
    adapter = get_adapter(cfg.engine)
    dump: dict = {}

    def scope_lint() -> StepResult:
        fails = scope.check(cfg, root)
        return StepResult(not fails, "\n".join(fails))

    def registry_dump() -> StepResult:
        result, content = adapter.registry_dump(cfg, root)
        if content is not None:
            dump["content"] = content
        return result

    def balance_budget() -> StepResult:
        if "content" not in dump:
            return StepResult(False, "no registry dump to check")
        fails = balance.check_content(dump["content"], cfg)
        return StepResult(not fails, "\n".join(fails))

    return [Step("scope lint", scope_lint), *adapter.ladder_steps(cfg, root),
            Step("registry dump", registry_dump), Step("balance budget", balance_budget)]


def run(cfg: Config, root: Path) -> int:
    failed: list[str] = []
    for step in build_steps(cfg, root):
        try:
            result = step.run()
        except Exception as exc:  # a crashed step is a failed step, with the reason shown
            result = StepResult(False, f"{type(exc).__name__}: {exc}")
        print(f"[{'PASS' if result.ok else 'FAIL'}] {step.name}")
        if not result.ok:
            failed.append(step.name)
            print("    " + "\n    ".join(result.output.strip().splitlines()[-TAIL_LINES:]))
    print(f"\nLADDER {'FAIL: ' + ', '.join(failed) if failed else 'OK'}")
    return 1 if failed else 0


def cmd_ladder(cfg: Config, args: argparse.Namespace) -> int:
    return run(cfg, Path(args.root).resolve() if args.root else cfg.root)


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("ladder", help="run every verification step on a checkout")
    parser.add_argument("--root", default="", help="checkout to test (default: this jam)")
    parser.set_defaults(fn=cmd_ladder)
