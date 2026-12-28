"""Host onboarding: configure the jam, set up the GitHub repo, invite people, and check the setup."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass

from . import SOURCE_REPO, board, invites, scaffold
from .adapters.base import get_adapter
from .config import CONFIG_NAME, STARTERS, Config, ConfigError, load, set_value, toml_string


@dataclass
class Command:
    what: str
    argv: list[str]
    stdin: str | None = None

    def shown(self) -> str:
        text = " ".join(f'"{a}"' if " " in a else a for a in self.argv)
        return text + (f"   <<< {self.stdin}" if self.stdin else "")


def gh_text(*args: str) -> str:
    """Output of a gh command, or "" when gh is missing, logged out or the call fails."""
    if not shutil.which("gh"):
        return ""
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    return proc.stdout.strip() if proc.returncode == 0 else ""


def github_commands(cfg: Config) -> list[Command]:
    repo, main = cfg.repo, cfg.main_branch
    protection = {
        "required_status_checks": {"strict": True, "contexts": ["gates"]},
        "enforce_admins": False,
        "required_pull_request_reviews": {"dismiss_stale_reviews": True, "require_code_owner_reviews": True,
                                          "required_approving_review_count": 1},
        "restrictions": None,
        "required_linear_history": True,
        "allow_force_pushes": False,
        "allow_deletions": False,
    }
    cmds = [
        Command(f"create the {cfg.deps_label} label",
                ["gh", "label", "create", cfg.deps_label, "--repo", repo, "--color", "5319E7", "--force",
                 "--description", "Owner approved the packages this PR adds"]),
        Command(f"protect {main}: PRs only, owner approval, passing gates",
                ["gh", "api", "-X", "PUT", f"repos/{repo}/branches/{main}/protection", "--input", "-"],
                json.dumps(protection)),
    ]
    if cfg.actions:
        cmds.append(Command("turn the unattended inspector on",
                            ["gh", "variable", "set", "INSPECTOR_ENABLED", "--repo", repo, "--body", "true"]))
    if cfg.actions and cfg.claude_review:
        cmds += [
            Command(f"create the inspector environment, usable from {main} only",
                    ["gh", "api", "-X", "PUT", f"repos/{repo}/environments/inspector", "--input", "-"],
                    json.dumps({"deployment_branch_policy": {"protected_branches": False,
                                                             "custom_branch_policies": True}})),
            Command(f"allow the inspector environment on {main}",
                    ["gh", "api", "-X", "POST", f"repos/{repo}/environments/inspector/deployment-branch-policies",
                     "-f", f"name={main}"]),
        ]
    return cmds


def run_commands(cmds: list[Command], dry_run: bool) -> int:
    failed = 0
    for cmd in cmds:
        print(f"- {cmd.what}")
        if dry_run:
            print(f"    {cmd.shown()}")
            continue
        proc = subprocess.run(cmd.argv, input=cmd.stdin, capture_output=True, text=True, encoding="utf-8")
        if proc.returncode != 0:
            failed += 1
            error = (proc.stderr or proc.stdout).strip()
            print(f"    FAILED: {error[:400]}")
            if "Upgrade to GitHub" in error:
                print("    GitHub offers this only on public repositories or paid plans. Without it the jam still\n"
                      "    runs, but GitHub will not stop anyone with write access from pushing to the main branch.")
    return failed


def ask(label: str, default: str, interactive: bool) -> str:
    if not interactive:
        return default
    answer = input(f"{label} [{default}]: ").strip()
    return answer or default


def cmd_init(cfg: Config, args: argparse.Namespace) -> int:
    interactive = sys.stdin.isatty() and not args.yes and not args.dry_run
    name = args.name or ask("Jam name", cfg.name, interactive)
    noun = args.noun or ask("What is a participant called", cfg.noun, interactive)
    owner = args.owner or cfg.owner or gh_text("api", "user", "--jq", ".login")
    owner = ask("Owner's GitHub login", owner, interactive)
    repo = args.repo or cfg.repo or gh_text("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    repo = ask("GitHub repository (owner/name)", repo, interactive)
    version = args.engine_version or cfg.engine_version
    review = cfg.claude_review if args.claude_review is None else args.claude_review
    actions = cfg.actions if args.actions is None else args.actions
    if review and not actions:
        raise SystemExit("The automatic AI review runs in GitHub Actions: add --actions, or leave the review off.")
    if not owner:
        raise SystemExit("The owner's GitHub login is needed: pass --owner, or log in with `gh auth login`.")

    path = cfg.root / CONFIG_NAME
    text = path.read_text(encoding="utf-8")
    for section, key, value in (("jam", "name", toml_string(name)), ("jam", "noun", toml_string(noun)),
                                ("jam", "owner", toml_string(owner)), ("jam", "repo", toml_string(repo)),
                                ("engine", "version", toml_string(version)),
                                ("inspector", "claude_review", "true" if review else "false"),
                                ("automation", "actions", "true" if actions else "false")):
        text = set_value(text, section, key, value)

    print(f"{name}: owner @{owner}, repository {repo or '(not set)'}, {noun}s, Godot {version}, "
          f"checks run {'in GitHub Actions' if actions else 'on your computer'}"
          f"{', automatic review by Claude on' if review else ''}")
    if args.dry_run:
        print(f"\nDry run: {CONFIG_NAME} and the generated files would be rewritten. Nothing was changed.")
        cfg = _preview(cfg, text)
    else:
        path.write_text(text, encoding="utf-8", newline="\n")
        cfg = load(cfg.root)
        only = scaffold.GENERATED + ([] if args.keep_readme else [scaffold.README])
        written = scaffold.render(cfg, only)
        scaffold.set_project_name(cfg)
        board.render(cfg, board.load(cfg))
        print(f"Wrote {CONFIG_NAME}, BOARD.md and {len(written)} generated files.")

    failed = 0
    if args.skip_github:
        print("\nGitHub setup skipped.")
    elif not repo:
        print("\nNo GitHub repository yet, so GitHub setup was skipped. Create the repo, push, then run "
              "`jamwich init` again.")
    else:
        print(f"\nGitHub setup for {repo}:")
        failed = run_commands(github_commands(cfg), args.dry_run)
        if failed:
            print(f"\n{failed} step(s) failed. If the branch is not on GitHub yet, push it and run `jamwich init` "
                  "again. `jamwich doctor` shows what is still missing.")
    if review:
        print("\nThe automatic review runs on Claude and needs your token, which only you can add. Run `claude setup-token`, then:\n"
              f"    gh secret set CLAUDE_CODE_OAUTH_TOKEN --env inspector --repo {repo or 'OWNER/REPO'}")
    if not args.dry_run:
        print(f"\nNext: describe the game in README.md, commit and push to {cfg.main_branch}, "
              "then add people with `jamwich invite <login>`.")
        if not actions:
            print("Check open PRs with `jamwich inspect --all`; nothing runs on GitHub.")
    return 1 if failed else 0


def _preview(cfg: Config, text: str) -> Config:
    import tomllib

    from .config import parse
    return parse(tomllib.loads(text), cfg.root)


def default_handle(login: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in login.lower())


def invite_command(cfg: Config, login: str) -> Command:
    return Command(f"invite @{login} to {cfg.repo} with write access",
                   ["gh", "api", "-X", "PUT", f"repos/{cfg.repo}/collaborators/{login}", "-f", "permission=push"])


def git_run(cfg: Config, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cfg.root, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def commit_blocker(cfg: Config, files: list[str]) -> str:
    """Why the invite must not commit `files`, or "". Asked before they are edited."""
    branch = git_run(cfg, "symbolic-ref", "--short", "HEAD").stdout.strip()
    if branch != cfg.main_branch:
        return f"this checkout is not on {cfg.main_branch}"
    status = git_run(cfg, "status", "--porcelain", "--", *files)
    if status.returncode != 0 or status.stdout.strip():
        return f"{' or '.join(files)} already had uncommitted changes"
    return ""


def commit_and_push(cfg: Config, files: list[str], login: str) -> int:
    """Commit only `files`, leaving the rest of the index and working tree alone, and push the main branch."""
    main = cfg.main_branch
    commit = git_run(cfg, "commit", "-q", "-m", f"Invite @{login}", "--", *files)
    if commit.returncode != 0:
        print(f"The commit failed: {(commit.stderr or commit.stdout).strip()}")
        return 1
    push = git_run(cfg, "push", "origin", main)
    if push.returncode != 0:
        print(f"The push failed: {push.stderr.strip()}\nThe commit is kept. Fix the cause, then run: git push origin {main}")
        return 1
    print(f"Committed {' and '.join(files)} and pushed {main}.")
    return 0


def cmd_invite(cfg: Config, args: argparse.Namespace) -> int:
    login = args.login.lstrip("@")
    handle = args.handle or default_handle(login)
    taken = {h: who for who, h in cfg.roster().items() if who.lower() != login.lower()}
    if handle in taken or handle == cfg.starter_handle:
        raise SystemExit(f"The handle '{handle}' is already used; pick another with --handle.")
    cmd = invite_command(cfg, login)
    files = [CONFIG_NAME, "BOARD.md"]
    blocker = "" if args.dry_run else commit_blocker(cfg, files)
    print(f"@{login} joins as `{handle}` ({cfg.slices_dir}/{handle}/).")
    if args.dry_run:
        print(f"Dry run: {CONFIG_NAME} would gain the line `{login} = \"{handle}\"`. Nothing was changed.")
    else:
        path = cfg.root / CONFIG_NAME
        text = set_value(path.read_text(encoding="utf-8"), "participants", toml_string(login), toml_string(handle))
        path.write_text(text, encoding="utf-8", newline="\n")
        board.render(load(cfg.root), board.load(cfg))
    failed = 0
    if args.skip_github or not cfg.repo:
        print("GitHub invitation skipped" + ("." if args.skip_github else ": no repository is set in jamwich.toml."))
    else:
        failed = run_commands([cmd], args.dry_run)
    if not args.dry_run:
        failed += offer_commit(cfg, args, files, login, blocker)
    elif args.push:
        print(f"Dry run: {' and '.join(files)} would be committed and {cfg.main_branch} pushed.")
    if cfg.repo:
        print(f"\nSend this to @{login}:\n\n{invites.message(cfg.name, cfg.repo, cfg.slices_dir, {login: handle})}")
        if not args.skip_github and gh_text("api", f"repos/{SOURCE_REPO}", "--jq", ".private") == "true":
            print(f"\nNote for you, not for them: the jam's tools install from github.com/{SOURCE_REPO}, which is "
                  f"private. @{login} needs read access to it before setup can work.")
    return 1 if failed else 0


def offer_commit(cfg: Config, args: argparse.Namespace, files: list[str], login: str, blocker: str) -> int:
    """Commit and push the roster if the host wants that; otherwise say what is left to do."""
    reminder = f"Commit {CONFIG_NAME} and BOARD.md to {cfg.main_branch}: the gates read the roster from there."
    if args.push or sys.stdin.isatty():
        if blocker:
            print(f"Not committing for you: {blocker}.\n{reminder}")
            return 1 if args.push else 0
        if not git_run(cfg, "status", "--porcelain", "--", *files).stdout.strip():
            print("The roster did not change, so there is nothing to commit.")
            return 0
        if args.push or input(f"Commit {CONFIG_NAME} and BOARD.md and push {cfg.main_branch} (with any other "
                              "unpushed commits on it)? [y/N]: ").strip().lower() in ("y", "yes"):
            return commit_and_push(cfg, files, login)
    print(reminder)
    return 0


def cmd_render(cfg: Config, args: argparse.Namespace) -> int:
    only = scaffold.GENERATED + ([scaffold.README] if args.readme else [])
    written = scaffold.render(cfg, only)
    board.render(cfg, board.load(cfg))
    print("Rewrote: " + ", ".join([*written, "BOARD.md"]))
    return 0


def cmd_doctor(cfg: Config, _args: argparse.Namespace) -> int:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, fix: str = "") -> None:
        checks.append((name, ok, fix))

    add("Python 3.11 or newer", sys.version_info >= (3, 11), "install a newer Python")
    add("git is installed", bool(shutil.which("git")), "install git")
    add("GitHub CLI is installed", bool(shutil.which("gh")), "install gh from cli.github.com")
    login = gh_text("api", "user", "--jq", ".login")
    add("GitHub CLI is logged in", bool(login), "run: gh auth login")
    add("owner is set in jamwich.toml", bool(cfg.owner), "run: jamwich init")
    add("repository is set in jamwich.toml", bool(cfg.repo), "run: jamwich init")
    try:
        from .adapters.godot import provision
        engine_ok = cfg.engine != "godot" or provision.find(cfg.engine_version) is not None
    except SystemExit:
        engine_ok = False
    add(f"{cfg.engine} {cfg.engine_version} is installed", engine_ok, "run: jamwich provision")
    get_adapter(cfg.engine)
    if cfg.repo and login:
        contexts = gh_text("api", f"repos/{cfg.repo}/branches/{cfg.main_branch}/protection",
                           "--jq", ".required_status_checks.contexts | join(\",\")")
        add(f"{cfg.main_branch} is protected and requires the gates check", "gates" in contexts.split(","),
            "push the branch, then run: jamwich init (needs a public repo or a paid GitHub plan)")
        if cfg.actions:
            add("the unattended inspector is switched on",
                gh_text("variable", "get", "INSPECTOR_ENABLED", "--repo", cfg.repo) == "true", "run: jamwich init")
        if cfg.actions and cfg.claude_review:
            add("the inspector environment exists",
                bool(gh_text("api", f"repos/{cfg.repo}/environments/inspector", "--jq", ".name")), "run: jamwich init")
            secrets = gh_text("secret", "list", "--env", "inspector", "--repo", cfg.repo)
            add("the Claude token is stored", "CLAUDE_CODE_OAUTH_TOKEN" in secrets,
                f"run: gh secret set CLAUDE_CODE_OAUTH_TOKEN --env inspector --repo {cfg.repo}")
    for name, ok, fix in checks:
        print(f"[{'OK' if ok else 'MISSING'}] {name}" + ("" if ok else f"  ->  {fix}"))
    missing = sum(not ok for _, ok, _ in checks)
    print(f"\n{'Everything is in place.' if not missing else f'{missing} item(s) need attention.'}")
    return 1 if missing else 0


def cmd_new(args: argparse.Namespace) -> int:
    from pathlib import Path
    dest = Path(args.folder).resolve()
    cfg = scaffold.create(dest, name=args.name or dest.name, owner=args.owner, repo=args.repo, noun=args.noun,
                          actions=args.actions, starter=args.starter)
    print(f"Created {cfg.name} in {dest}")
    print("Next: cd there, `git init`, create the GitHub repo, then run `jamwich init`.")
    return 0


def add_parsers(sub: argparse._SubParsersAction) -> None:
    new = sub.add_parser("new", help="create a new jam folder from the template")
    new.add_argument("folder")
    new.add_argument("--name", default="")
    new.add_argument("--owner", default="")
    new.add_argument("--repo", default="")
    new.add_argument("--noun", default="jammer")
    new.add_argument("--actions", action="store_true", help="include the GitHub Actions workflows")
    new.add_argument("--starter", choices=STARTERS, default="arena",
                     help="the game the jam starts with: a working survivors arena (default), or a blank project")
    new.set_defaults(fn=cmd_new, no_config=True)

    init = sub.add_parser("init", help="configure this jam and set up its GitHub repo")
    init.add_argument("--name", default="")
    init.add_argument("--owner", default="")
    init.add_argument("--repo", default="", help="owner/name on GitHub")
    init.add_argument("--noun", default="", help="what a participant is called")
    init.add_argument("--engine-version", default="")
    init.add_argument("--actions", action=argparse.BooleanOptionalAction, default=None,
                      help="check every PR automatically with GitHub Actions (uses Actions minutes on private repos)")
    init.add_argument("--claude-review", action=argparse.BooleanOptionalAction, default=None,
                      help="add an automatic AI review, by Claude, to the Actions inspector")
    init.add_argument("--keep-readme", action="store_true", help="do not rewrite README.md")
    init.add_argument("--skip-github", action="store_true", help="only write files")
    init.add_argument("--dry-run", action="store_true", help="show what would happen and change nothing")
    init.add_argument("--yes", action="store_true", help="do not ask questions")
    init.set_defaults(fn=cmd_init)

    invite = sub.add_parser("invite", help="add a participant and invite them to the repo")
    invite.add_argument("login")
    invite.add_argument("--handle", default="")
    invite.add_argument("--skip-github", action="store_true")
    invite.add_argument("--dry-run", action="store_true")
    invite.add_argument("--push", action="store_true",
                        help="commit jamwich.toml and BOARD.md and push the main branch, "
                             "with any other unpushed commits on it, without asking")
    invite.set_defaults(fn=cmd_invite)

    render = sub.add_parser("render", help="rewrite the generated files from jamwich.toml")
    render.add_argument("--readme", action="store_true", help="also rewrite README.md from the template")
    render.set_defaults(fn=cmd_render)

    sub.add_parser("doctor", help="check that this jam is set up").set_defaults(fn=cmd_doctor)


__all__ = ["add_parsers", "ConfigError"]
