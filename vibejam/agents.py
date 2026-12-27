"""The AI coding agents that can build a jam's first version without anyone at the keyboard.

Every agent gets its instructions on stdin, works in the jam folder and reports success with its exit code.
To support another one, add it to AGENTS; until then people can enter its command themselves (CUSTOM).
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

CUSTOM = "custom"
PROMPT_FILE = ".vibejam-prompt.md"
TIMEOUT = 45 * 60


@dataclass(frozen=True)
class Agent:
    title: str
    exe: str
    args: tuple[str, ...]
    site: str
    npm: str
    winget: str = ""
    brew: tuple[str, ...] = ()
    note: str = ""


AGENTS = {
    # Restricted mode has no command tools, ignores user settings and keeps file tools inside the folder.
    "claude": Agent("Claude Code", "claude",
                    ("-p", "--restricted", "--strict-mcp-config", "--permission-mode", "acceptEdits",
                     "--output-format", "stream-json", "--verbose"),
                    "claude.com/claude-code", "@anthropic-ai/claude-code", winget="Anthropic.ClaudeCode"),
    # The sandbox allows edits and commands inside the folder, without network, and keeps .git read-only.
    "codex": Agent("Codex", "codex", ("exec", "--sandbox", "workspace-write", "-"),
                   "developers.openai.com/codex", "@openai/codex", brew=("--cask", "codex")),
    # auto_edit approves file edits; without a terminal, everything that would ask, such as commands, is denied.
    "gemini": Agent("Gemini CLI", "gemini", ("--approval-mode", "auto_edit", "--skip-trust"),
                    "geminicli.com", "@google/gemini-cli", brew=("gemini-cli",),
                    note="Google has moved free accounts to Antigravity CLI."),
}


def title(key: str) -> str:
    return AGENTS[key].title if key in AGENTS else "your agent"


def split_command(command: str) -> list[str]:
    """A typed command as arguments. Backslashes stay, so Windows paths work. Raises ValueError on open quotes."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=False)
    lexer.whitespace_split, lexer.escape, lexer.commenters = True, "", ""
    return list(lexer)


def problem(key: str, command: str) -> tuple[str, str] | None:
    """(option name, what is wrong) when this agent cannot be started."""
    if key == CUSTOM:
        try:
            argv = split_command(command)
        except ValueError:
            return "agent_command", "A quote in this command is not closed."
        if not argv:
            return "agent_command", "Enter the command that starts your agent."
        return None if shutil.which(argv[0]) else ("agent_command", f"{argv[0]} was not found on this computer.")
    if key not in AGENTS:
        return "agent", "Choose the agent that builds the game."
    return None if shutil.which(AGENTS[key].exe) else ("agent", f"{AGENTS[key].title} is not installed.")


def stop(proc: subprocess.Popen) -> None:
    """Kill an agent and what it started: on Windows most agents run behind a .cmd shim."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    proc.kill()


def show(line: str) -> str | None:
    """Print a line of agent output. Returns an error text when it is Claude Code's failed final result."""
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        event = None
    if not isinstance(event, dict) or "type" not in event:
        print(line)
    elif event["type"] == "assistant":
        for part in event["message"]["content"]:
            if part.get("type") == "text":
                print(part["text"])
            elif part.get("type") == "tool_use" and part["name"] in ("Write", "Edit"):
                print(f"{part['name']}: {Path(part['input'].get('file_path', '?')).name}")
    elif event["type"] == "result" and event.get("is_error"):
        return str(event.get("result") or "unknown error")
    return None


def run(key: str, command: str, root: Path, prompt: str) -> None:
    """One unattended turn in `root`. Raises RuntimeError when the agent does not finish."""
    wrong = problem(key, command)
    if wrong:
        raise RuntimeError(wrong[1].rstrip("."))
    prompt_file = root / PROMPT_FILE
    argv = split_command(command) if key == CUSTOM else [AGENTS[key].exe, *AGENTS[key].args]
    argv = [shutil.which(argv[0]) or argv[0], *(a.replace("{prompt_file}", PROMPT_FILE) for a in argv[1:])]
    if "{prompt_file}" in command and key == CUSTOM:
        prompt_file.write_text(prompt, encoding="utf-8")
    try:
        proc = subprocess.Popen(argv, cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        assert proc.stdin is not None and proc.stdout is not None
        timer = threading.Timer(TIMEOUT, stop, [proc])
        timer.start()
        error, last = None, "no output"
        try:
            try:
                proc.stdin.write(prompt)
                proc.stdin.close()
            except OSError:
                pass  # it does not read stdin, or stopped early; the exit code tells which
            for line in proc.stdout:
                if line.strip():
                    last = line.strip()
                    error = show(line.rstrip()) or error
            code = proc.wait()
        finally:
            timer.cancel()
    finally:
        prompt_file.unlink(missing_ok=True)
    if error or code != 0:
        raise RuntimeError(f"{title(key)} stopped: {(error or last)[:400]}")
