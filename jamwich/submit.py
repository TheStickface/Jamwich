"""`jamwich submit`: check the branch, push it and open its pull request. It never approves or merges."""

from __future__ import annotations

import argparse
import shutil
import subprocess

from .config import Config
from .gates import resolve_repo
from .setup_repo import gh_text
from .util import gh_json, sh, uncommitted


def current_branch(cfg: Config) -> str:
    branch = sh("git", "branch", "--show-current", cwd=cfg.root).strip()
    if not branch or branch == cfg.main_branch:
        where = f"on {cfg.main_branch}" if branch else "not on a branch (detached HEAD)"
        raise SystemExit(f"You are {where}. Put your work on its own branch: git switch -c <name>")
    return branch


def check_commits(cfg: Config) -> None:
    dirty = "\n".join(uncommitted(cfg.root))
    if dirty:
        raise SystemExit(f"Commit or remove these changes first:\n{dirty}")
    sh("git", "fetch", "--quiet", "origin", cfg.main_branch, cwd=cfg.root)
    if sh("git", "rev-list", "--count", f"origin/{cfg.main_branch}..HEAD", cwd=cfg.root).strip() == "0":
        raise SystemExit(f"Nothing to submit: this branch has no commits beyond origin/{cfg.main_branch}.")


def open_pr(cfg: Config, repo: str, branch: str, author: str) -> str:
    """The URL of this branch's open PR, or "" when there is none and there is room to open one."""
    prs: list = gh_json("pr", "list", "--repo", repo, "--state", "open", "--head", branch,  # type: ignore[assignment]
                        "--json", "url,isCrossRepository", cwd=cfg.root)
    mine = [p["url"] for p in prs if not p["isCrossRepository"]]
    if mine:
        return mine[0]
    others: list = gh_json("pr", "list", "--repo", repo, "--state", "open", "--author", author,  # type: ignore[assignment]
                           "--json", "number", cwd=cfg.root)
    if len(others) >= cfg.max_open_prs:
        numbers = ", ".join(f"PR {p['number']}" for p in others)
        raise SystemExit(f"Limit of {cfg.max_open_prs} open PRs: you already have {numbers} open. "
                         "Land or close one of those first, or push this work to one of their branches.")
    return ""


def cmd_submit(cfg: Config, args: argparse.Namespace) -> int:
    from .cli import cmd_check  # cli imports this module

    ideas = [" ".join(i.split()) for i in args.idea if i.strip()]
    if not ideas:
        raise SystemExit("Say what the PR adds with --idea.")
    branch = current_branch(cfg)
    check_commits(cfg)
    if not shutil.which("gh"):
        raise SystemExit("The GitHub CLI (gh) is needed: install it, then run `gh auth login`.")
    author = args.author or gh_text("api", "user", "--jq", ".login")
    if not author:
        raise SystemExit("Pass --author with your GitHub login, or log in with `gh auth login`.")
    repo = resolve_repo(cfg)
    url = open_pr(cfg, repo, branch, author)

    if cmd_check(cfg, argparse.Namespace(author=author)) != 0:
        print("Nothing was pushed.")
        return 1

    title = args.title or ideas[0]
    body = "## Ideas\n\n" + "".join(f"- {idea}\n" for idea in ideas)
    push = ["git", "push", "-u", "origin", branch]
    if args.dry_run:
        print(f"\nDry run, nothing pushed or created. Would run: {' '.join(push)}")
        if url:
            print(f"That updates the open PR: {url}")
        else:
            print(f"Would open a PR into {cfg.main_branch} of {repo}\nTitle: {title}\n\n{body}")
        return 0

    sh(*push, cwd=cfg.root)
    if url:
        print(f"\nPushed. The open PR is updated (its title and description are unchanged): {url}")
        return 0
    proc = subprocess.run(["gh", "pr", "create", "--repo", repo, "--base", cfg.main_branch, "--head", branch,
                           "--title", title, "--body-file", "-"],
                          cwd=cfg.root, input=body, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(f"The branch was pushed, but gh pr create failed: {proc.stderr.strip()}")
    print(f"\nOpened: {proc.stdout.strip()}")
    return 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("submit", help="check your branch, push it and open a pull request")
    parser.add_argument("--idea", action="append", required=True, help="one idea the PR adds; repeat for more")
    parser.add_argument("--title", default="", help="PR title (default: the first idea)")
    parser.add_argument("--author", default="", help="your GitHub login (default: the gh login)")
    parser.add_argument("--dry-run", action="store_true", help="run the checks, but push and create nothing")
    parser.set_defaults(fn=cmd_submit)
