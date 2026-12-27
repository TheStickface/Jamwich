"""Creates a whole jam from one set of answers: files, engine, first build, GitHub repo and invitations.

`jamwitch ui` collects the answers. A `Job` runs the steps one by one and keeps their log; when a step
fails, the job can be continued from that step.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Callable

from . import board, ladder, scaffold
from .adapters.base import get_adapter
from .config import CONFIG_NAME, STARTERS, Config, ConfigError, load, set_value, toml_string
from .setup_repo import default_handle, gh_text, github_commands, invite_command, run_commands

MAIN = "main"
STARTER = "starter"
REPAIRS = 2
CLAUDE_TIMEOUT = 45 * 60
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
REPO = re.compile(r"(?:[A-Za-z0-9-]+/)?[A-Za-z0-9._-]+")
# The name is written into GDScript, TOML and a .bat file, so characters special to those are refused.
BAD_NAME = re.compile(r'[\x00-\x1f"\\%<>|^@]')
# What the first-build agent may not change. It may add tests, but not alter the ones the jam ships.
HANDS_OFF = ["tests", ".claude", "AGENTS.md", "CLAUDE.md", "CODEOWNERS", "requirements-jam.txt", ".gitignore",
             ".gitattributes", "board", "BOARD.md", "launcher.bat", "launcher.sh"]
AGENT_MAY_SET = {"root", "balance_kinds", "ratios", "domains", "forbid", "scope_exclude"}


class StepWarning(Exception):
    """The step could not do everything, but the jam is usable and the next steps can run."""


@dataclass
class Options:
    name: str = ""
    folder: str = ""
    pitch: str = ""
    starter: str = "arena"
    noun: str = "jammer"
    engine_version: str = "4.8-stable"
    install_engine: bool = True
    build_game: bool = False
    install_tools: bool = True
    github: bool = True
    repo: str = ""
    public: bool = False
    friends: list[str] = field(default_factory=list)
    points: bool = True
    small: int = 1
    medium: int = 3
    large: int = 5
    clean_landing: int = 1
    max_open_prs: int = 3
    balance_strict: bool = True
    actions: bool = False
    claude_review: bool = False

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Options:
        """Build options from untrusted JSON; a value of the wrong type raises ValueError."""
        known = {f.name: getattr(cls(), f.name) for f in fields(cls)}
        out = {}
        for key, value in data.items():
            if key not in known:
                raise ValueError(f"unknown option {key}")
            if type(value) is not type(known[key]) or (key == "friends" and not all(isinstance(v, str) for v in value)):
                raise ValueError(f"{key} has the wrong type")
            out[key] = value.strip() if isinstance(value, str) else value
        opts = cls(**out)
        opts.friends = list({f.strip().lstrip("@").lower(): f.strip().lstrip("@") for f in opts.friends
                             if f.strip()}.values())
        return opts


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def full_repo(opts: Options, login: str) -> str:
    repo = opts.repo or slug(opts.name)
    return repo if "/" in repo else f"{login}/{repo}"


def problems(opts: Options, login: str) -> dict[str, str]:
    """Option name -> what is wrong with it. Checked before anything is written."""
    out: dict[str, str] = {}
    if not opts.name or len(opts.name) > 60:
        out["name"] = "Give the jam a name of up to 60 characters."
    elif BAD_NAME.search(opts.name):
        out["name"] = 'The name cannot contain " \\ % < > | ^ or @.'
    folder = Path(opts.folder).expanduser()
    if not opts.folder or not folder.is_absolute():
        out["folder"] = "Enter a full folder path."
    elif folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        out["folder"] = "This folder already has files in it. Choose a new one."
    if not re.fullmatch(r"[A-Za-z][A-Za-z -]{0,29}", opts.noun):
        out["noun"] = "Use letters only, up to 30."
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?-[a-z0-9]+", opts.engine_version):
        out["engine_version"] = "Use a Godot release name such as 4.8-stable."
    if opts.starter not in STARTERS:
        out["starter"] = f"Choose one of: {', '.join(STARTERS)}."
    if "@@" in opts.pitch:
        out["pitch"] = "The description cannot contain @@."
    if opts.build_game and not opts.pitch:
        out["pitch"] = "Describe the game so Claude knows what to build."
    if opts.build_game and not opts.install_engine:
        out["build_game"] = "The first build is tested in Godot, so Godot must be installed too."
    bad = [f for f in opts.friends if not LOGIN.fullmatch(f)]
    if bad:
        out["friends"] = f"Not a GitHub login: {', '.join(bad)}"
    if not 0 <= opts.small <= opts.medium <= opts.large or opts.clean_landing < 0:
        out["points"] = "Points must go up from small to large, and none may be negative."
    if opts.max_open_prs < 1:
        out["max_open_prs"] = "Allow at least one open PR."
    if opts.claude_review and not opts.actions:
        out["claude_review"] = "The automatic Claude review needs GitHub Actions."
    if opts.github:
        if not login:
            out["github"] = "Log in to GitHub first, or switch the GitHub repository off."
        elif not REPO.fullmatch(opts.repo or slug(opts.name)):
            out["repo"] = "Use letters, digits, dots, dashes and underscores."
        elif gh_text("repo", "view", full_repo(opts, login), "--json", "name"):
            out["repo"] = f"{full_repo(opts, login)} already exists on GitHub. Choose another name."
    elif opts.actions:
        out["actions"] = "GitHub Actions need a GitHub repository."
    return out


def refresh_path() -> None:
    """Pick up folders that an installer added to PATH since this program started (Windows only)."""
    if os.name != "nt":
        return
    import winreg
    current = os.environ.get("PATH", "").split(os.pathsep)
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        with contextlib.suppress(OSError), winreg.OpenKey(hive, key) as handle:
            stored = os.path.expandvars(winreg.QueryValueEx(handle, "Path")[0])
            current += [p for p in stored.split(os.pathsep) if p and p not in current]
    os.environ["PATH"] = os.pathsep.join(current)


def find_python() -> str:
    """A real Python 3.11+ on PATH, or "". Skips the Microsoft Store placeholder, which cannot run code."""
    for name in ("python", "python3") if os.name == "nt" else ("python3", "python"):
        exe = shutil.which(name)
        if exe:
            code = "import sys; sys.exit(sys.version_info < (3, 11))"
            if subprocess.run([exe, "-c", code], capture_output=True).returncode == 0:
                return exe
    return ""


class LineWriter(io.TextIOBase):
    """A text stream that hands over complete lines."""

    def __init__(self, emit: Callable[[str], None]) -> None:
        self.emit, self.rest = emit, ""

    def write(self, text: str) -> int:
        *lines, self.rest = (self.rest + text).split("\n")
        for line in lines:
            self.emit(line)
        return len(text)

    def finish(self) -> None:
        if self.rest:
            self.emit(self.rest)
            self.rest = ""


@dataclass
class JobStep:
    title: str
    run: Callable[[], None]
    state: str = "pending"  # pending, running, done, warning, failed


class Job:
    """Runs steps in order on a background thread. Everything the steps print goes into `log`."""

    def __init__(self, kind: str, steps: list[JobStep], info: dict[str, Any] | None = None) -> None:
        self.kind, self.steps, self.info = kind, steps, info or {}
        self.log: list[str] = []
        self.thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def start(self) -> None:
        """Start, or continue from the step that failed."""
        for step in self.steps:
            if step.state == "failed":
                step.state = "pending"
        self.thread = threading.Thread(target=self.work, daemon=True)
        self.thread.start()

    def work(self) -> None:
        for step in self.steps:
            if step.state != "pending":
                continue
            step.state = "running"
            self.log.append(f"== {step.title}")
            out = LineWriter(self.log.append)
            state, message = "done", ""
            with contextlib.redirect_stdout(out):
                try:
                    step.run()
                except StepWarning as exc:
                    state, message = "warning", str(exc)
                except (Exception, SystemExit) as exc:  # shown to the user, who can fix the cause and retry
                    state, message = "failed", str(exc) or type(exc).__name__
            out.finish()
            if message:
                self.log.append(f"{'Note' if state == 'warning' else 'Failed'}: {message}")
            step.state = state
            if state == "failed":
                return

    def snapshot(self, since: int = 0) -> dict[str, Any]:
        steps = [{"title": s.title, "state": s.state} for s in self.steps]
        log = self.log[since:]
        return {"kind": self.kind, "steps": steps, "log": log, "next": since + len(log), "info": self.info,
                "running": self.running, "failed": any(s.state == "failed" for s in self.steps),
                "finished": all(s.state in ("done", "warning") for s in self.steps)}


def stream(argv: list[str], cwd: Path | None = None) -> None:
    """Run a command, print its output as it comes, and raise when it fails."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    assert proc.stdout is not None
    last = ""
    for line in proc.stdout:
        # Progress bars redraw one line with carriage returns; keep what the line ended up saying.
        line = line.rstrip().split("\r")[-1].strip()
        if len(line) > 2:
            print(line)
            last = line
    if proc.wait() != 0:
        raise RuntimeError(f"{Path(argv[0]).stem} {' '.join(argv[1:3])} stopped with an error: {last}")


BUILD_PROMPT = """You are building the first playable version of a game jam's shared game, in this Godot project.

The host describes the game like this:

<game>
{pitch}
</game>

Read README.md, AGENTS.md, jamwitch.toml, core/, slices/ and tests/ first. Then build a small, complete base
game that friends can extend with slices:

- Put the game in core/. core/main.tscn stays the main scene. Replace the placeholder that lists slices.
- Decide which kinds of content slices can add (for example weapons, enemies or levels), and make the game
  really use them through JamRegistry.get_kind / get_def and announce events with JamRegistry.emit_event.
- Every numeric field of a kind needs a cap in jamwitch.toml, as [balance.kinds.<kind>] entries with min and max.
  Change nothing else in jamwitch.toml.
- Add one or two example slices under {slices}/starter/ that show each kind. Leave {slices}/starter/hello as it is.
- core/ must never reference {slices}/. Use statically typed GDScript, at most 400 lines per file.
- Draw everything in code or with built-in nodes; no downloaded assets, addons or packages.
- Leave the existing files in tests/ alone. The main scene must also run headless without errors.
- In README.md, rewrite the section "The game right now" to describe what you built, the controls, and the
  kinds and fields slices can register. Keep the host's intent.

You cannot run commands. The project's checks run in Godot when you finish, and you will be shown any failure.
"""

ARENA_BUILD_PROMPT = """You are reshaping a game jam's shared game, in this Godot project. It already has a working top-down
survivors arena: core/ holds the game, core/content/ its heroes, weapons, enemies, bosses, relics and waves,
and {slices}/starter/ the example slices.

The host describes the game they want like this:

<game>
{pitch}
</game>

Read README.md, AGENTS.md, jamwitch.toml, core/, {slices}/ and tests/ first. Then change the existing game until
it matches the description, keeping it small, complete and playable, so friends can extend it with slices:

- Reshape what works instead of building from nothing. core/main.tscn stays the main scene.
- Slices add content through JamRegistry and hear events sent with JamRegistry.emit_event. Keep that working.
- tests/arena_test.gd checks the arena's basics (damage, the level-up draft, waves) and must keep passing.
- Every numeric field of a kind needs a cap in jamwitch.toml, as [balance.kinds.<kind>] entries with min and max.
  Change nothing else in jamwitch.toml.
- Keep example slices under {slices}/starter/ for each kind, up to date with your changes. Leave
  {slices}/starter/hello as it is.
- core/ must never reference {slices}/. Use statically typed GDScript, at most 400 lines per file.
- Draw new things in code, with built-in nodes or with the art already in assets/; no downloaded assets, addons
  or packages.
- Leave the existing files in tests/ alone. The main scene must also run headless without errors.
- In README.md, rewrite the section "The game right now" to describe what the game is now, the controls, and the
  kinds and fields slices can register. Keep the host's intent.

You cannot run commands. The project's checks run in Godot when you finish, and you will be shown any failure.
"""

REPAIR_PROMPT = """The checks failed. Fix the cause in the project files, under the same rules as before.

{output}
"""


def run_claude(root: Path, prompt: str, resume: bool) -> None:
    """One headless Claude Code turn that can only read and edit files inside the jam folder."""
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code is not installed.")
    argv = [exe, "-p", "--restricted", "--strict-mcp-config", "--permission-mode", "acceptEdits",
            "--output-format", "stream-json", "--verbose", *(["--continue"] if resume else [])]
    proc = subprocess.Popen(argv, cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    assert proc.stdin is not None and proc.stdout is not None
    timer = threading.Timer(CLAUDE_TIMEOUT, proc.kill)
    timer.start()
    error = "it ended without a result"
    try:
        proc.stdin.write(prompt)
        proc.stdin.close()
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                if line.strip():
                    print(line.strip())
                    error = line.strip()
                continue
            if event.get("type") == "assistant":
                for part in event["message"]["content"]:
                    if part.get("type") == "text":
                        print(part["text"])
                    elif part.get("type") == "tool_use" and part["name"] in ("Write", "Edit"):
                        print(f"{part['name']}: {Path(part['input'].get('file_path', '?')).name}")
            elif event.get("type") == "result":
                error = str(event.get("result") or "unknown error") if event.get("is_error") else ""
        proc.wait()
    finally:
        timer.cancel()
    if error:
        raise RuntimeError(f"Claude Code stopped: {error}")


class Creation:
    """The steps that turn `Options` into a jam. Each step can be run again after a failure."""

    def __init__(self, opts: Options, login: str) -> None:
        self.opts, self.login = opts, login
        self.root = Path(opts.folder).expanduser().resolve()
        self.repo = full_repo(opts, login) if opts.github else ""
        self.handles: dict[str, str] = {}
        taken = {STARTER, default_handle(login)}
        for friend in opts.friends:
            if friend.lower() == login.lower():
                continue
            handle, n = default_handle(friend), 2
            while handle in taken:
                handle, n = f"{default_handle(friend)}_{n}", n + 1
            taken.add(handle)
            self.handles[friend] = handle

    def job(self) -> Job:
        o = self.opts
        steps = [JobStep("Create the jam files", self.files)]
        if o.install_engine:
            steps += [JobStep(f"Install Godot {o.engine_version}", self.engine),
                      JobStep("Test the new project in Godot", self.verify)]
        steps.append(JobStep("Save the first commit", self.first_commit))
        if o.build_game:
            steps.append(JobStep("Build the first playable version with Claude", self.build_game))
        if o.github:
            steps += [JobStep(f"Create {self.repo} on GitHub", self.create_repo),
                      JobStep("Set up the pull request rules", self.protect)]
            if self.handles:
                steps.append(JobStep("Invite your friends", self.invite))
        if o.install_tools:
            steps.append(JobStep("Install the jam commands", self.tools))
        info = {"options": asdict(o), "root": str(self.root), "repo": self.repo, "handles": self.handles}
        return Job("create", steps, info)

    @property
    def cfg(self) -> Config:
        return load(self.root)

    def git(self, *args: str) -> str:
        proc = subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
        if proc.returncode != 0:
            raise RuntimeError(f"git {args[0]} failed: {(proc.stderr or proc.stdout).strip()}")
        return proc.stdout.strip()

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        if self.git("status", "--porcelain"):
            self.git("commit", "-q", "-m", message)

    def files(self) -> None:
        o, path = self.opts, self.root / CONFIG_NAME
        if not path.exists():
            scaffold.create(self.root, name=o.name, owner=self.login, repo=self.repo, noun=o.noun, main=MAIN,
                            engine_version=o.engine_version, actions=o.actions, starter=o.starter)
        text = path.read_text(encoding="utf-8")
        flag = {True: "true", False: "false"}
        for section, key, value in (
                ("points", "enabled", flag[o.points]), ("points", "small", str(o.small)),
                ("points", "medium", str(o.medium)), ("points", "large", str(o.large)),
                ("points", "clean_landing", str(o.clean_landing)), ("limits", "max_open_prs", str(o.max_open_prs)),
                ("balance", "strict", flag[o.balance_strict]), ("inspector", "claude_review", flag[o.claude_review]),
                *(("participants", toml_string(who), toml_string(handle)) for who, handle in self.handles.items())):
            text = set_value(text, section, key, value)
        path.write_text(text, encoding="utf-8", newline="\n")
        cfg = self.cfg
        scaffold.render(cfg)
        if o.pitch:
            scaffold.describe_game(cfg, o.pitch)
        board.render(cfg, board.load(cfg))
        print(f"Created {cfg.name} in {self.root}")

    def engine(self) -> None:
        get_adapter(self.cfg.engine).provision(self.cfg)

    def ladder(self) -> str:
        """Run the checks. Returns "" when they pass, else their output."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ladder.run(self.cfg, self.root)
        print(out.getvalue().rstrip())
        return out.getvalue() if code else ""

    def verify(self) -> None:
        if self.ladder():
            raise StepWarning("The new project did not pass its own checks in Godot. The details are above.")

    def first_commit(self) -> None:
        if not (self.root / ".git").exists():
            self.git("init", "-q", "-b", MAIN)
        for key, ask, fallback in (
                ("user.name", ".login", "Jam host"),
                ("user.email", '"\\(.id)+\\(.login)@users.noreply.github.com"', "host@localhost")):
            if subprocess.run(["git", "config", key], cwd=self.root, capture_output=True).returncode != 0:
                self.git("config", key, (gh_text("api", "user", "--jq", ask) if self.login else "") or fallback)
                print(f"git had no {key}, so one was set for this jam only.")
        self.commit(f"Create {self.opts.name}")

    def build_game(self) -> None:
        template = ARENA_BUILD_PROMPT if self.cfg.starter == "arena" else BUILD_PROMPT
        before, prompt = asdict(self.cfg), template.format(pitch=self.opts.pitch, slices=self.cfg.slices_dir)
        failure = ""
        for attempt in range(REPAIRS + 1):
            try:
                run_claude(self.root, prompt, resume=attempt > 0)
            except RuntimeError as exc:
                raise StepWarning(f"{exc}. The jam continues without a first build; anything already written is in "
                                  "the folder, not committed.") from exc
            self.restore_rules()
            failure = self.build_failure(before)
            if not failure:
                self.commit("Build the first playable version")
                return
            prompt = REPAIR_PROMPT.format(output=failure)
        raise StepWarning("The first build still fails its checks, so it was not committed. It is in the folder for "
                          "you to finish or discard; the details are above.")

    def restore_rules(self) -> None:
        paths = [p for p in (*HANDS_OFF, ".github") if (self.root / p).exists() or p in HANDS_OFF]
        tracked = [p for p in paths if self.git("ls-files", "--", p)]
        self.git("checkout", "HEAD", "--", *tracked)

    def build_failure(self, before: dict[str, Any]) -> str:
        try:
            after = asdict(self.cfg)
        except (ConfigError, KeyError, TypeError, ValueError) as exc:
            print(f"jamwitch.toml: {exc}")
            return f"jamwitch.toml cannot be read: {exc}"
        changed = [k for k in after if k not in AGENT_MAY_SET and after[k] != before[k]]
        if changed:
            print(f"jamwitch.toml: changed settings that belong to the host: {', '.join(changed)}")
            return f"jamwitch.toml: put these settings back as they were in the original file: {', '.join(changed)}"
        return self.ladder()

    def create_repo(self) -> None:
        o = self.opts
        if not gh_text("repo", "view", self.repo, "--json", "name"):
            stream(["gh", "repo", "create", self.repo, "--public" if o.public else "--private",
                    "--description", f"{o.name}: a vibecode game jam"], cwd=self.root)
        if "origin" not in self.git("remote").split():
            self.git("remote", "add", "origin", f"https://github.com/{self.repo}.git")
        # Use the gh login for this push, whatever credential helper git has.
        helper = "credential.https://github.com.helper="
        try:
            stream(["git", "-c", helper, "-c", helper + "!gh auth git-credential", "push", "-u", "origin", MAIN],
                   cwd=self.root)
        except RuntimeError as exc:
            hint = (" If it mentions the workflow scope, run `gh auth refresh -s workflow` and retry."
                    if o.actions else "")
            raise RuntimeError(f"{exc}{hint}") from exc

    def protect(self) -> None:
        if run_commands(github_commands(self.cfg), dry_run=False):
            raise StepWarning("Some GitHub rules could not be set; the reasons are above. The jam works without them, "
                              "but GitHub will not enforce what is missing.")

    def invite(self) -> None:
        if run_commands([invite_command(self.cfg, who) for who in self.handles], dry_run=False):
            raise StepWarning("Not everyone could be invited. Check the logins, then use `jamwitch invite <login>`.")

    def tools(self) -> None:
        python = find_python()
        if not python:
            raise StepWarning("Python 3.11 or newer was not found. Install it, then run the jam's launcher with "
                              "`setup` to get the `jamwitch` command.")
        if subprocess.run([python, "-c", "import jamwitch"], cwd=self.root, capture_output=True).returncode == 0:
            print("The jamwitch command is already installed.")
            return
        try:
            stream([python, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements-jam.txt"],
                   cwd=self.root)
        except RuntimeError as exc:
            raise StepWarning(f"{exc}. This program can still do everything the `jamwitch` command does.") from exc
