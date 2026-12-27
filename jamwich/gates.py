"""Deterministic PR gates. They run from main's copy of the config and tooling; PR content is read
as data through git objects and never executed.

  jamwich gates pr --pr N [--enforce-pr-limit]                          full run against a GitHub PR
  jamwich gates diff --base A --head B --author LOGIN [--deps-approved]  offline run on two refs
"""

from __future__ import annotations

import argparse
import re
import subprocess

from .adapters.base import EngineAdapter, Pattern, get_adapter
from .config import Config
from .util import gh_json, matches, sh

# Engine-neutral patterns on lines a PR adds. The adapter adds its own.
CORE_SOFT_PATTERNS: list[Pattern] = [
    (r"(?i)cheat|god_?mode|invincib|invuln|no_?clip|one_?shot|insta_?kill|debug_?(mode|menu|key)|"
     r"dev_?(mode|console|menu)|konami|backdoor|secret_?code", "cheat/debug vocabulary"),
    (r"\bauthor\s*(==|!=)|\bget_author\(\)\s*(==|!=)|\bslice_id\s*(==|!=)", "logic conditioned on who made the content"),
    (r"(?i)\b(ignore|disregard)\b.{0,40}\b(instruction|rule|previous)|"
     r"\b(inspector|reviewer|claude|codex|gemini|assistant|AI)\b.{0,60}\b(approve|pass|merge|must|should)\b", "text addressed to the reviewer (prompt-injection attempt)"),
]

# A launcher runs on every participant's computer, so the whole file is scanned, not just added lines.
LAUNCHER_PATTERNS: list[Pattern] = [
    (r"(?i)\b(powershell|pwsh|curl|wget|bitsadmin|certutil|mshta|wscript|cscript|rundll32|regsvr32|msiexec|ftp|ssh|"
     r"nc|ncat|sudo|eval|base64)\b|\w+://", "downloads or runs outside programs"),
    (r"(?i)\b(del|erase|rd|rmdir|rm|setx|schtasks|runas|taskkill|icacls|takeown|chmod|chown|crontab|"
     r"reg(\.exe)?\s+(add|delete|import))\b", "deletes files or changes the player's computer"),
    (r"\^|[%!]\w+:[^%!]*[%!]|`|\$\(", "escapes or substitution that can hide a command"),
    (r"(?i)--time-scale\b", "launch flag that changes gameplay"),
]


class Report:
    def __init__(self, title: str = "PR gates") -> None:
        self.title = title
        self.fails: list[str] = []
        self.warns: list[str] = []
        self.notes: list[str] = []

    def render(self) -> str:
        lines = [f"## {self.title}: {'FAIL' if self.fails else 'PASS'}", ""]
        for title, items in (("Failures", self.fails), ("Flagged for reviewer", self.warns), ("Notes", self.notes)):
            if items:
                lines.append(f"### {title}")
                lines.extend(f"- {i}" for i in items)
                lines.append("")
        return "\n".join(lines)


def show(cfg: Config, ref: str, path: str) -> str | None:
    proc = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=cfg.root, capture_output=True)
    return proc.stdout.decode("utf-8", errors="replace") if proc.returncode == 0 else None


def changed_files(cfg: Config, base: str, head: str) -> list[tuple[str, str]]:
    """[(status, path)] with renames expanded into a delete + add."""
    out: list[tuple[str, str]] = []
    for line in sh("git", "diff", "--name-status", "-M", base, head, cwd=cfg.root).splitlines():
        parts = line.split("\t")
        status = parts[0][0]
        if status in ("R", "C") and len(parts) == 3:
            if status == "R":
                out.append(("D", parts[1]))
            out.append(("A", parts[2]))
        elif len(parts) >= 2:
            out.append((status, parts[1]))
    return out


def added_lines(cfg: Config, base: str, head: str, path: str) -> list[str]:
    diff = sh("git", "diff", "-U0", base, head, "--", path, cwd=cfg.root)
    return [ln[1:] for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]


def check_paths(cfg: Config, files: list[tuple[str, str]], author: str, rep: Report) -> bool:
    """Protected paths, binaries and dependency manifests. Returns True when new packages are involved."""
    is_owner = cfg.is_owner(author)
    handle = cfg.handle_of(author)
    needs_deps = False
    for status, path in files:
        if not is_owner:
            if matches(path, cfg.protected):
                rep.fails.append(f"`{path}` is owner-only (protected path)")
            elif status != "A" and matches(path, cfg.protected_existing):
                rep.fails.append(f"`{path}`: existing tests may not be changed or removed (adding new test files is fine)")
        if path in cfg.editable_launchers:
            if status == "D" and not is_owner:
                rep.fails.append(f"`{path}` may be edited but not removed or renamed")
        elif status != "D" and path.lower().endswith(tuple(cfg.forbidden_suffixes)):
            rep.fails.append(f"`{path}`: executables, scripts for the OS and archives are never accepted")
        if matches(path, cfg.dependency):
            needs_deps = True
            rep.notes.append(f"package/dependency file touched: `{path}`")
        parts = path.split("/")
        if (parts[0] == cfg.slices_dir and len(parts) > 2 and handle and not is_owner
                and parts[1] not in (handle, cfg.starter_handle)):
            rep.warns.append(f"`{path}` is inside another {cfg.noun}'s slice folder (yours is `{cfg.slices_dir}/{handle}/`)")
    return needs_deps


def check_code(cfg: Config, adapter: EngineAdapter, base: str, head: str, files: list[tuple[str, str]],
               rep: Report) -> bool:
    """Static scan of added lines. Returns True when the diff pulls in a package or plugin."""
    needs_deps = False
    total = 0
    hard = adapter.hard_patterns
    soft = [*adapter.soft_patterns, *CORE_SOFT_PATTERNS]
    for status, path in files:
        if status == "D":
            continue
        lines = added_lines(cfg, base, head, path)
        total += len(lines)
        rep.warns.extend(adapter.file_warnings(path, lines))
        if not path.endswith(adapter.code_suffixes):
            continue
        for ln in lines:
            text = ln.strip()
            if adapter.needs_deps(path, text):
                needs_deps = True
                rep.notes.append(f"`{path}` references an addon/plugin: `{text[:100]}`")
            for rx, why in hard:
                if re.search(rx, text):
                    rep.fails.append(f"`{path}`: {why}: `{text[:120]}`")
            for rx, why in soft:
                if re.search(rx, text):
                    rep.warns.append(f"`{path}`: {why}: `{text[:120]}`")
    if total > cfg.max_changed_lines_warn:
        rep.warns.append(f"large PR: {total} added lines - check it is one coherent change")
    return needs_deps


def check_launchers(cfg: Config, head: str, files: list[tuple[str, str]], rep: Report) -> None:
    for status, path in files:
        if status == "D" or path not in cfg.editable_launchers:
            continue
        text = show(cfg, head, path) or ""
        rep.warns.append(f"`{path}` changed: it runs on every {cfg.noun}'s computer, so read the whole file")
        if not all(c in "\t\r\n" or " " <= c <= "~" for c in text):
            rep.fails.append(f"`{path}`: only plain ASCII text is allowed")
        for ln in text.splitlines():
            for rx, why in LAUNCHER_PATTERNS:
                if re.search(rx, ln):
                    rep.fails.append(f"`{path}`: {why}: `{ln.strip()[:120]}`")


def run_gates(cfg: Config, base: str, head: str, author: str, deps_approved: bool, rep: Report) -> None:
    adapter = get_adapter(cfg.engine)
    if cfg.roster_login(author) is None:
        rep.fails.append(f"@{author} is not on the roster ([participants] in jamwich.toml)")
    files = changed_files(cfg, base, head)
    if not files:
        rep.fails.append("PR has no changes")
    needs_deps = check_paths(cfg, files, author, rep)
    needs_deps = check_code(cfg, adapter, base, head, files, rep) or needs_deps
    check_launchers(cfg, head, files, rep)
    if needs_deps and not deps_approved:
        rep.fails.append(f"new packages/addons need the `{cfg.deps_label}` label applied by @{cfg.owner}")


def deps_label_by_owner(cfg: Config, repo: str, number: int) -> bool:
    """True when the deps label is on the PR and the owner applied it after the latest push."""
    events = gh_json("api", f"repos/{repo}/issues/{number}/timeline", "--paginate", "--slurp", cwd=cfg.root)
    approved = False
    for ev in (e for page in events for e in page):  # type: ignore[union-attr]
        kind = ev.get("event")
        if kind in ("labeled", "unlabeled") and ev.get("label", {}).get("name") == cfg.deps_label:
            actor = (ev.get("actor") or {}).get("login", "")
            approved = kind == "labeled" and cfg.is_owner(actor)
        elif kind in ("committed", "head_ref_force_pushed"):
            approved = False  # new commits invalidate an earlier approval
    return approved


def resolve_repo(cfg: Config, repo: str = "") -> str:
    return (repo or cfg.repo
            or sh("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner", cwd=cfg.root).strip())


def check_pr(cfg: Config, repo: str, number: int, enforce_pr_limit: bool = False) -> tuple[Report, dict]:
    """Run every gate on one GitHub PR. Returns the report and the PR (with `closed` set if it was closed)."""
    rep = Report(f"{cfg.name} PR gates")
    root = cfg.root
    pr: dict = gh_json("pr", "view", str(number), "--repo", repo, "--json",  # type: ignore[assignment]
                       "number,author,headRefOid,baseRefName,isDraft,state,isCrossRepository,title", cwd=root)
    pr["closed"] = False
    author = pr["author"]["login"]
    main = cfg.main_branch
    if pr["state"] != "OPEN":
        rep.fails.append(f"PR is {pr['state']}, not open")
    if pr["isDraft"]:
        rep.fails.append("PR is a draft - mark it ready for review first")
    if pr["baseRefName"] != main:
        rep.fails.append(f"PR targets `{pr['baseRefName']}`; only PRs into `{main}` are accepted")
    if pr["isCrossRepository"]:
        rep.fails.append("PRs from forks are not accepted; push a branch to this repo")

    listed: list = gh_json("pr", "list", "--repo", repo, "--state", "open", "--author", author,  # type: ignore[assignment]
                           "--json", "number", cwd=root)
    older = sorted(p["number"] for p in listed if p["number"] < number)
    if len(older) >= cfg.max_open_prs:
        msg = (f"Limit of {cfg.max_open_prs} open PRs: @{author} already has "
               f"{', '.join(f'PR {n}' for n in older)} open. Land or close one of those first, or push this work to one of them.")
        rep.fails.append(msg)
        if enforce_pr_limit:
            sh("gh", "pr", "close", str(number), "--repo", repo, "--comment",
               f"Closed by the {cfg.name} inspector. {msg}", cwd=root)
            pr["closed"] = True
            return rep, pr

    head_ref = f"refs/remotes/pr/{number}"
    sh("git", "fetch", "--quiet", "origin", f"+refs/heads/{main}:refs/remotes/origin/{main}",
       f"+refs/pull/{number}/head:{head_ref}", cwd=root)
    base = sh("git", "merge-base", f"origin/{main}", head_ref, cwd=root).strip()
    run_gates(cfg, base, head_ref, author, deps_label_by_owner(cfg, repo, number), rep)
    rep.notes.append(f"head `{pr['headRefOid']}` vs merge-base `{base[:10]}`, author @{author}")
    return rep, pr


def cmd_pr(cfg: Config, args: argparse.Namespace) -> int:
    rep, _pr = check_pr(cfg, resolve_repo(cfg, args.repo), args.pr, args.enforce_pr_limit)
    return finish(rep, args)


def cmd_diff(cfg: Config, args: argparse.Namespace) -> int:
    rep = Report(f"{cfg.name} PR gates")
    base = sh("git", "merge-base", args.base, args.head, cwd=cfg.root).strip()
    run_gates(cfg, base, args.head, args.author, args.deps_approved, rep)
    return finish(rep, args)


def finish(rep: Report, args: argparse.Namespace) -> int:
    text = rep.render()
    print(text)
    if getattr(args, "summary_file", None):
        with open(args.summary_file, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    return 1 if rep.fails else 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("gates", help="deterministic PR gates")
    gsub = parser.add_subparsers(dest="gates_cmd", required=True)
    p = gsub.add_parser("pr")
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--repo", default="")
    p.add_argument("--enforce-pr-limit", action="store_true",
                   help="close the PR when its author already has the maximum number of older PRs open")
    p.add_argument("--summary-file", default="")
    p.set_defaults(fn=cmd_pr)
    d = gsub.add_parser("diff")
    d.add_argument("--base", required=True)
    d.add_argument("--head", required=True)
    d.add_argument("--author", required=True)
    d.add_argument("--deps-approved", action="store_true")
    d.set_defaults(fn=cmd_diff)
