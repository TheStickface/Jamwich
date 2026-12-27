"""Check open PRs from the owner's own computer, with no CI service.

  jamwich inspect --pr N [--ladder]      one PR
  jamwich inspect --all [--ladder]       every open PR, oldest first

For each PR this runs the deterministic gates, records the result on the PR's head commit as the
`gates` status (the check branch protection requires), and comments when something failed.

The gates only read the PR. `--ladder` also runs the PR's code on this computer, in a throwaway
merge worktree, and only for PRs whose gates passed. Read the diff of a PR you do not trust first.

A "Jam check" comment is an automatic result, not the owner's verdict: it never merges, awards
points or costs a clean landing. The owner lands PRs with the inspect-pr skill.
"""

from __future__ import annotations

import argparse
import subprocess

from . import ci, gates
from .config import Config
from .util import gh_json, git_bytes

HEADING = "## Jam check"
LADDER_TEXT = {"ok": "Pass", "fail": "**Fail**", "conflict": "**Fail**: conflicts with the main branch",
               "skipped": "Not run", "blocked": "Not run: fix the gates first"}


def set_status(cfg: Config, repo: str, sha: str, context: str, ok: bool, description: str) -> None:
    subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/statuses/{sha}", "-f", f"state={'success' if ok else 'failure'}",
                    "-f", f"context={context}", "-f", f"description={description[:140]}"],
                   cwd=cfg.root, capture_output=True, check=True)


def indented(text: str) -> list[str]:
    # Indented code cannot be closed early by text that comes from the PR.
    return [f"    {line}" for line in text.replace("\r", "").replace("\t", "    ").splitlines()]


def render(cfg: Config, sha: str, report: gates.Report, ladder: str, log: str) -> tuple[bool, str]:
    passed = not report.fails and ladder in ("ok", "skipped")
    lines = [f"{HEADING}: {'PASS' if passed else 'FAIL'}  (commit {sha[:7]})", "",
             "| Check | Result |", "| --- | --- |",
             f"| Gates | {'**Fail**' if report.fails else 'Pass'} |",
             f"| Tests and balance | {LADDER_TEXT[ladder]} |", ""]
    if report.fails or report.warns:
        lines += ["Gate report:", "", *indented(report.render()), ""]
    if ladder == "fail":
        lines += ["Ladder output:", "", *indented(ci.trim_log(log)), "", "Reproduce with `jamwich ladder`.", ""]
    elif ladder == "conflict":
        lines += ["Conflicting files:", "", *indented(log), "", f"Rebase onto {cfg.main_branch}.", ""]
    if not passed:
        lines += ["Push fixes to this PR and it will be checked again.", ""]
    lines.append(f"Automatic check run by @{cfg.owner}. It is not the final verdict: "
                 "the owner reads the diff and lands PRs with the `inspect-pr` skill.")
    return passed, "\n".join(lines) + "\n"


def post_comment(cfg: Config, repo: str, number: int, body: str) -> bool:
    """Post the result unless the same comment is already on the PR."""
    pr: dict = gh_json("pr", "view", str(number), "--repo", repo, "--json", "comments", cwd=cfg.root)  # type: ignore[assignment]
    if any(c["body"].strip() == body.strip() for c in pr["comments"]):
        return False
    subprocess.run(["gh", "pr", "comment", str(number), "--repo", repo, "--body-file", "-"], cwd=cfg.root, input=body,
                   text=True, encoding="utf-8", capture_output=True, check=True)
    return True


def inspect_one(cfg: Config, repo: str, number: int, args: argparse.Namespace) -> bool:
    report, pr = gates.check_pr(cfg, repo, number, args.enforce_pr_limit)
    sha = pr["headRefOid"]
    if pr["closed"]:
        print(f"PR {number}: closed, over the open PR limit")
        return False
    ladder, log = ("blocked" if report.fails else "skipped"), ""
    if args.ladder and not report.fails:
        main = git_bytes("rev-parse", f"refs/remotes/origin/{cfg.main_branch}", cwd=cfg.root).decode().strip()
        ladder, log = ci.merge_ladder(cfg, number, sha, main, fetch=False)
    passed, body = render(cfg, sha, report, ladder, log)

    posted = False
    if not args.no_post:
        set_status(cfg, repo, sha, "gates", not report.fails,
                   "Gates pass" if not report.fails else f"{len(report.fails)} gate failure(s)")
        if ladder in ("ok", "fail", "conflict"):
            set_status(cfg, repo, sha, "ladder", ladder == "ok",
                       {"ok": "Tests and balance pass", "fail": "Ladder failed", "conflict": "Conflicts with main"}[ladder])
        # A clean gates-only run is shown by the status alone; anything else gets a comment.
        if not passed or ladder == "ok" or report.warns:
            posted = post_comment(cfg, repo, number, body)
    flags = f", {len(report.warns)} flagged for the reviewer" if report.warns else ""
    print(f"PR {number} ({pr['title']}): {'PASS' if passed else 'FAIL'} - gates "
          f"{'fail' if report.fails else 'pass'}{flags}, ladder {ladder}{', comment posted' if posted else ''}")
    if args.verbose or args.no_post:
        print(body)
    return passed


def cmd_inspect(cfg: Config, args: argparse.Namespace) -> int:
    repo = gates.resolve_repo(cfg, args.repo)
    if args.all:
        listed: list = gh_json("pr", "list", "--repo", repo, "--state", "open", "--base", cfg.main_branch,  # type: ignore[assignment]
                               "--json", "number,isDraft", "--limit", "200", cwd=cfg.root)
        numbers = sorted(p["number"] for p in listed if not p["isDraft"])
        if not numbers:
            print("No open PRs to check.")
    else:
        numbers = args.pr
    results = [inspect_one(cfg, repo, number, args) for number in numbers]
    return 0 if all(results) else 1


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("inspect", help="check open PRs from this computer and record the result on GitHub",
                            description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--pr", type=int, action="append", help="a PR number; repeat for several")
    which.add_argument("--all", action="store_true", help="every open PR that is not a draft")
    parser.add_argument("--ladder", action="store_true", help="also run the PR's code through the ladder on this computer")
    parser.add_argument("--enforce-pr-limit", action="store_true",
                        help="close a PR whose author already has the maximum number of older PRs open")
    parser.add_argument("--no-post", action="store_true", help="print the result; set no status and post no comment")
    parser.add_argument("--verbose", action="store_true", help="print each full result")
    parser.add_argument("--repo", default="")
    parser.set_defaults(fn=cmd_inspect)
