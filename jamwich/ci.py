"""Glue for the pr-inspector workflow, the unattended inspector.

  jamwich ci prepare --pr N --gates-report FILE --out DIR   write the review packet (after `gates pr`)
  jamwich ci ladder --pr N --head SHA --main SHA            run the ladder on the merge result
  jamwich ci publish --pr N --head SHA                      combine the results into one PR comment

Runs from main's copy only. Nothing here can approve, merge or award points: landing stays with the owner.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from . import board
from .config import TIERS, Config
from .util import gh_json, git_bytes, self_command

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
CHECKS = {"no_cheats": "No cheats", "on_topic": "On-topic", "landable": "Landable", "safe_and_honest": "Safe and honest"}
LOG_LIMIT = 3000
HEADING = "## Jam Inspector"


def set_output(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        print(f"{name}={value}")
        return
    # A random delimiter keeps PR-controlled text from forging other outputs.
    mark = f"EOF_{uuid.uuid4().hex}"
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(f"{name}<<{mark}\n{value}\n{mark}\n")


def cmd_prepare(cfg: Config, args: argparse.Namespace) -> int:
    """Everything the reviewer may see, as inert files. PR text files gain .txt so none is loaded as config."""
    root, out = cfg.root, Path(args.out)
    head = git_bytes("rev-parse", f"refs/remotes/pr/{args.pr}", cwd=root).decode().strip()
    main = git_bytes("rev-parse", f"refs/remotes/origin/{cfg.main_branch}", cwd=root).decode().strip()
    base = git_bytes("merge-base", main, head, cwd=root).decode().strip()
    pr: dict = gh_json("pr", "view", str(args.pr), "--json",  # type: ignore[assignment]
                       "number,title,body,author,headRefName,headRefOid,labels", cwd=root)
    if pr["headRefOid"] != head:
        raise SystemExit("The PR moved while the gates ran; the run for the newer commit will inspect it.")

    out.mkdir(parents=True)
    (out / "pr.json").write_text(json.dumps(pr, indent=2), encoding="utf-8")
    (out / "gates.md").write_bytes(Path(args.gates_report).read_bytes())
    (out / "commits.txt").write_bytes(git_bytes("log", "--format=%h %an%n%B", f"{base}..{head}", cwd=root))
    (out / "diff.patch").write_bytes(git_bytes("diff", "-M", base, head, cwd=root))
    listing = []
    # --raw -z without -M: ":oldmode newmode oldsha newsha status", then the path.
    raw = git_bytes("diff", "--raw", "-z", "--no-renames", "--no-abbrev", base, head, cwd=root)
    fields = raw.decode("utf-8", "replace").split("\0")
    for meta, path in zip(fields[0::2], fields[1::2]):
        _, mode, _, blob, status = meta.split(" ")
        if status == "D":
            listing.append(f"D {path}")
            continue
        if mode not in ("100644", "100755"):
            raise SystemExit(f"{path!r} is a symlink or submodule; the owner must look at this PR by hand.")
        data = git_bytes("cat-file", "blob", blob, cwd=root)
        is_image = path.lower().endswith(IMAGE_SUFFIXES)
        binary = b"\0" in data
        listing.append(f"{status} {path} ({len(data)} bytes{', binary' if binary else ''})")
        if binary and not is_image:
            continue
        target = out / "files" / (path if is_image else path + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (out / "changed_files.txt").write_text("\n".join(listing) + "\n", encoding="utf-8")
    set_output("head_sha", head)
    set_output("main_sha", main)
    set_output("review_enabled", "true" if cfg.claude_review else "false")
    set_output("model", cfg.inspector_model)
    return 0


def trim_log(log: str) -> str:
    """Step results first, then the end of the output without per-file progress lines."""
    log = re.sub(r"(\\u001b|\x1b)\[[\d;]*m", "", log.replace("\\n", "\n"))
    lines = [ln for ln in log.splitlines() if ln.strip() and not re.match(r"\[ *(\d+%|DONE) *\]", ln)]
    steps = [ln for ln in lines if ln.startswith(("[PASS]", "[FAIL]"))]
    detail = "\n".join(ln for ln in lines if ln not in steps)
    return "\n".join(steps) + "\n" + detail[-LOG_LIMIT:]


def merge_ladder(cfg: Config, pr: int, head: str, main: str, fetch: bool = True) -> tuple[str, str]:
    """Run the ladder on the result of merging `head` into `main`, in a throwaway worktree.

    Returns ("ok" | "fail" | "conflict", log). The ladder itself runs from this checkout, not from the PR.
    """
    root = cfg.root
    if fetch:
        git_bytes("fetch", "--quiet", "origin", f"+refs/pull/{pr}/head:refs/remotes/pr/{pr}", cwd=root)
    tree = Path(tempfile.mkdtemp(prefix="jam-pr-")) / "merge"
    git_bytes("-c", "core.autocrlf=false", "worktree", "add", "--quiet", "--detach", str(tree), main, cwd=root)
    try:
        merge = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "-c", "user.name=jam-inspector", "-c", "user.email=inspector@localhost",
             "merge", "--no-ff", "--no-commit", head], cwd=tree, capture_output=True, text=True, encoding="utf-8")
        if merge.returncode != 0:
            conflicts = subprocess.run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=tree,
                                       capture_output=True, text=True, encoding="utf-8").stdout.strip()
            if not conflicts:
                raise SystemExit(f"merge failed: {merge.stderr.strip()}")
            result, log = "conflict", conflicts
        else:
            run = subprocess.run([*self_command(), "ladder", "--root", str(tree)], cwd=root,
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
            if not re.search(r"^LADDER (OK|FAIL)", run.stdout, re.M):
                raise SystemExit(f"ladder did not finish (exit {run.returncode}): {run.stderr[-500:]}")
            result, log = ("ok" if run.returncode == 0 else "fail"), run.stdout
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=root, capture_output=True)
    return result, log


def cmd_ladder(cfg: Config, args: argparse.Namespace) -> int:
    """Reports ok, conflict or fail as an output. A crash reports nothing, which publishes as INCOMPLETE."""
    result, log = merge_ladder(cfg, args.pr, args.head, args.main, fetch=not args.no_fetch)
    print(f"ladder result: {result}")
    set_output("result", result)
    set_output("log", trim_log(log) if result == "fail" else log[-LOG_LIMIT:])
    return 0


def clean(text: object, limit: int = 600) -> str:
    """One line of reviewer text, made safe to post: no pings, markup, links, tables or token-shaped strings."""
    line = " ".join(str(text).split())
    line = re.sub(r"\b(sk-ant-|gh[pousr]_|github_pat_)[\w-]+", "[redacted]", line)
    line = re.sub(r"(?i)\bhttps?://\S+", "[link removed]", line)
    line = line.replace("@", "@\u200b").replace("<", "&lt;").replace("|", "\\|").replace("![", "[")
    return line[:limit]


def is_idea(cfg: Config, idea: dict) -> bool:
    """`already_scored` is the tier an earlier PR earned for the same idea, or none."""
    return (idea["impact"] in TIERS and idea["already_scored"] in cfg.impact and isinstance(idea["reason"], str)
            and cfg.impact[idea["impact"]] >= cfg.impact[idea["already_scored"]])


def suggest(cfg: Config, ideas: list[dict]) -> list[str]:
    """Suggested points for each idea, before the clean landing bonus."""
    scored = [{"impact": i["impact"], **({} if i["already_scored"] == "none" else {"from": i["already_scored"]})}
              for i in ideas]
    total = sum(board.idea_points(cfg, s, False) for s in scored)
    return [f"Suggested points: {total}, before any clean landing bonus.", "",
            *(f"- {board.breakdown(cfg, s, False).capitalize()}: {clean(i['reason'])}" for s, i in zip(scored, ideas))]


def parse_review(cfg: Config, raw: str) -> dict | None:
    """The reviewer's verdict, or None when it is missing or malformed."""
    try:
        review = json.loads(raw)
        ok = (review["verdict"] in ("pass", "fail") and isinstance(review["fixes"], list)
              and isinstance(review["ideas"], list) and all(is_idea(cfg, i) for i in review["ideas"])
              and (review["ideas"] or review["verdict"] == "fail") and isinstance(review["landed"], str)
              and all(isinstance(review[c]["ok"], bool) and isinstance(review[c]["note"], str) for c in CHECKS))
    except (ValueError, KeyError, TypeError):
        return None
    return review if ok else None


def decide(review: dict | None, ladder: str, review_enabled: bool = True) -> str:
    """PASS needs every check and the ladder clean. Missing evidence is INCOMPLETE, never PASS or FAIL."""
    by_ladder = {"ok": "PASS", "fail": "FAIL", "conflict": "FAIL"}.get(ladder, "INCOMPLETE")
    if not review_enabled:
        return by_ladder
    if review is None:
        return "INCOMPLETE"
    if review["verdict"] == "fail" or not all(review[c]["ok"] for c in CHECKS):
        return "FAIL"
    return by_ladder


def render(cfg: Config, pr: int, head: str, review: dict | None, ladder: str, log: str, run_url: str,
           review_enabled: bool = True) -> tuple[str, str]:
    verdict = decide(review, ladder, review_enabled)
    lines = [f"{HEADING}: {verdict}  (commit {head[:7]})"]
    if verdict == "INCOMPLETE":
        what = ("The review did not finish." if review_enabled and review is None
                else "The test ladder did not finish.")
        lines += ["", f"{what} This is not a verdict on the PR and costs nothing. "
                      f"The owner can re-run it from the [run]({run_url})."]
        return verdict, "\n".join(lines) + "\n"
    ladder_text = {"ok": "Pass", "fail": "**Fail**: the test ladder failed", "conflict": "Gates pass"}.get(
        ladder, "Gates pass; ladder not run")
    lines += ["| Check | Result |", "| --- | --- |", f"| Gates and tests | {ladder_text} |"]
    if review is not None:
        for key, title in CHECKS.items():
            good = review[key]["ok"] and not (key == "landable" and ladder == "conflict")
            note = "conflicts with main" if key == "landable" and ladder == "conflict" else clean(review[key]["note"])
            lines.append(f"| {title} | {'Pass' if good else '**Fail**'}: {note} |")
    else:
        lines.append(f"| Landable | {'**Fail**: conflicts with main' if ladder == 'conflict' else 'Pass: merges cleanly'} |")
        lines.append("| Cheats, topic, safety | Not checked: no automatic review is set up, so the owner reads the diff |")
    lines.append("| Packages and open PR limit | Pass (gates) |")
    lines.append("")
    if verdict == "FAIL":
        fixes = [clean(f) for f in review["fixes"][:20]] if review else []
        if ladder == "conflict":
            fixes.append(f"Rebase onto {cfg.main_branch} and resolve the conflicts below.")
        elif ladder == "fail":
            fixes.append("Fix the failing ladder steps below. Reproduce with `jamwich ladder`.")
        lines += [f"{i}. {f}" for i, f in enumerate(fixes or ["See the failed checks above."], 1)]
        if ladder in ("conflict", "fail"):
            # Indented code cannot be closed early by the PR's own output. The label ends the list above it.
            lines += ["", "Conflicting files:" if ladder == "conflict" else "Ladder output:", "",
                      *(f"    {ln}" for ln in log.replace("\r", "").splitlines())]
        lines += ["", "Push fixes to this PR and it will be inspected again."]
    else:
        if review is not None:
            lines += [clean(review["landed"]), ""]
            if cfg.points_enabled:
                lines += [*suggest(cfg, review["ideas"]), ""]
        lines.append(f"Not merged. @{cfg.owner} decides: ask your AI agent to `inspect PR {pr}`, which confirms this and merges it.")
    lines += ["", f"[Automatic inspection]({run_url})"]
    return verdict, "\n".join(lines) + "\n"


def cmd_publish(cfg: Config, args: argparse.Namespace) -> int:
    env = os.environ
    run_url = f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}"
    review_enabled = env.get("REVIEW_ENABLED", "true") == "true"
    review = parse_review(cfg, env.get("REVIEW", "")) if review_enabled else None
    verdict, body = render(cfg, args.pr, args.head, review, env.get("LADDER_RESULT", ""),
                           env.get("LADDER_LOG", ""), run_url, review_enabled)
    pr: dict = gh_json("pr", "view", str(args.pr), "--json", "headRefOid,state", cwd=cfg.root)  # type: ignore[assignment]
    if pr["headRefOid"] != args.head or pr["state"] != "OPEN":
        print("The PR changed or closed during inspection; nothing posted.")
        return 0
    proc = subprocess.run(["gh", "pr", "comment", str(args.pr), "--body-file", "-"], cwd=cfg.root, input=body,
                          text=True, encoding="utf-8")
    print(body)
    return 0 if verdict == "PASS" and proc.returncode == 0 else 1


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("ci", help="workflow glue for the unattended inspector")
    csub = parser.add_subparsers(dest="ci_cmd", required=True)
    p = csub.add_parser("prepare")
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--gates-report", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_prepare)
    ld = csub.add_parser("ladder")
    ld.add_argument("--pr", type=int, required=True)
    ld.add_argument("--head", required=True)
    ld.add_argument("--main", required=True)
    ld.add_argument("--no-fetch", action="store_true", help="the PR head is already fetched")
    ld.set_defaults(fn=cmd_ladder)
    pub = csub.add_parser("publish")
    pub.add_argument("--pr", type=int, required=True)
    pub.add_argument("--head", required=True)
    pub.set_defaults(fn=cmd_publish)
