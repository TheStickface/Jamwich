"""`vibejam ui`: a guided setup page in the browser, served from this computer only.

The page can create repos and run programs, so the server listens on 127.0.0.1, answers only requests
addressed to it by that name, and needs a random token that is handed to the browser it opens.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import webbrowser
from dataclasses import asdict
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import SOURCE_REPO, __version__
from .agents import AGENTS
from .setup_repo import gh_text
from .wizard import Creation, Job, JobStep, Options, find_python, problems, refresh_path, stream

PAGE = Path(__file__).with_name("ui.html")
MAX_BODY = 200_000
DEVICE_PAGE = "https://github.com/login/device"
WINGET = {"git": "Git.Git", "gh": "GitHub.cli", "python": "Python.Python.3.12"}
BREW = {"git": ("git",), "gh": ("gh",), "python": ("python@3.12",)}
TITLES = {"git": "Git", "gh": "GitHub CLI", "python": "Python"}


class Refused(Exception):
    """A request the page should show as an error; `fields` maps option names to messages."""

    def __init__(self, message: str, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.fields = fields or {}


def installer(tool: str) -> list[str] | None:
    agent = AGENTS.get(tool)
    winget, brew = (agent.winget, agent.brew) if agent else (WINGET[tool], BREW[tool])
    if os.name == "nt" and winget and shutil.which("winget"):
        return ["winget", "install", "--id", winget, "-e", "--source", "winget", "--disable-interactivity",
                "--accept-source-agreements", "--accept-package-agreements"]
    if sys.platform == "darwin" and brew and shutil.which("brew"):
        return ["brew", "install", *brew]
    npm = shutil.which("npm")
    return [npm, "install", "-g", agent.npm] if agent and npm else None


def log_in() -> None:
    """Without a terminal, gh prints a one-time code and the address to enter it at, then waits."""
    print("Enter the code below on the GitHub page that opens. This page continues once you have.")
    webbrowser.open(DEVICE_PAGE)
    stream(["gh", "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web",
            "--scopes", "workflow"])


class App:
    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(24)
        self.job: Job | None = None
        self.lock = threading.Lock()
        self.closed = threading.Event()

    def begin(self, job: Job) -> dict[str, Any]:
        with self.lock:
            if self.job and self.job.running:
                raise Refused("Something is still running. Wait for it to finish.")
            self.job = job
            job.start()
        return job.snapshot()

    def status(self) -> dict[str, Any]:
        refresh_path()
        login = gh_text("api", "user", "--jq", ".login")
        found = {"git": bool(shutil.which("git")), "gh": bool(shutil.which("gh")), "python": bool(find_python())}
        return {
            "version": __version__, "login": login,
            "tools": {name: {"title": TITLES[name], "ok": ok, "can_install": bool(installer(name))}
                      for name, ok in found.items()},
            "agents": {key: {"title": a.title, "ok": bool(shutil.which(a.exe)), "can_install": bool(installer(key)),
                             "site": a.site, "note": a.note} for key, a in AGENTS.items()},
            "home": str(Path.home() / "VibeJams"), "sep": os.sep, "defaults": asdict(Options()),
            "source": SOURCE_REPO,
            "source_private": bool(login) and gh_text("api", f"repos/{SOURCE_REPO}", "--jq", ".private") != "false",
            "job": self.job.snapshot() if self.job and self.job.kind == "create" else None,
        }

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            opts = Options.from_json(body)
        except ValueError as exc:
            raise Refused(str(exc)) from exc
        if not shutil.which("git"):
            raise Refused("Install Git first.")
        login = gh_text("api", "user", "--jq", ".login")
        wrong = problems(opts, login)
        if wrong:
            raise Refused("Some answers need another look.", wrong)
        return self.begin(Creation(opts, login).job())

    def retry(self, _body: dict[str, Any]) -> dict[str, Any]:
        if not self.job or not self.job.snapshot()["failed"]:
            raise Refused("There is nothing to retry.")
        return self.begin(self.job)

    def tool(self, body: dict[str, Any]) -> dict[str, Any]:
        name = body.get("name")
        if name == "login":
            return self.begin(Job("tool", [JobStep("Log in to GitHub", log_in)]))
        argv = installer(name) if name in TITLES or name in AGENTS else None
        if not argv:
            raise Refused("This cannot be installed from here.")
        return self.begin(Job("tool", [JobStep(f"Install {TITLES.get(name) or AGENTS[name].title}", partial(stream, argv))]))

    def open(self, body: dict[str, Any]) -> dict[str, Any]:
        """Open the finished jam's folder, game or editor. The path comes from the job, never from the page."""
        job, what = self.job, body.get("what")
        if not job or job.kind != "create" or job.running:
            raise Refused("There is no finished jam to open.")
        root = Path(job.info["root"])
        if what == "folder":
            if os.name == "nt":
                os.startfile(root)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(root)])
        elif what in ("play", "editor"):
            from . import cli
            from .config import load
            run = cli.cmd_play if what == "play" else cli.cmd_editor
            threading.Thread(target=run, args=(load(root), argparse.Namespace()), daemon=True).start()
        else:
            raise Refused("Unknown action.")
        return {"ok": True}

    def quit(self, _body: dict[str, Any]) -> dict[str, Any]:
        if self.job and self.job.running and self.job.kind == "create":
            raise Refused("Your jam is still being created. Wait for it to finish.")
        self.closed.set()
        return {"ok": True}


def make_server(app: App, port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def reply(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            for key, value in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                               ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"),
                               ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                                "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")):
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def json(self, data: object, code: int = 200) -> None:
            self.reply(code, json.dumps(data).encode(), "application/json")

        def allowed(self, given: str) -> bool:
            host = self.headers.get("Host", "")
            return (host == f"127.0.0.1:{self.server.server_address[1]}"
                    and secrets.compare_digest(given.encode(), app.token.encode()))

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/":
                if not self.allowed(query.get("token", "")):
                    return self.reply(403, b"Open this page from the VibeJam window.", "text/plain")
                return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if not self.allowed(self.headers.get("X-VibeJam-Token", "")):
                return self.json({"error": "not allowed"}, 403)
            if url.path == "/api/status":
                return self.json(app.status())
            if url.path == "/api/job" and app.job:
                since = query.get("since", "0")
                return self.json(app.job.snapshot(int(since) if since.isdecimal() else 0))
            return self.json({"error": "not found"}, 404)

        def do_POST(self) -> None:
            if not self.allowed(self.headers.get("X-VibeJam-Token", "")):
                return self.json({"error": "not allowed"}, 403)
            action = {"/api/create": app.create, "/api/retry": app.retry, "/api/tool": app.tool,
                      "/api/open": app.open, "/api/quit": app.quit}.get(self.path)
            length = self.headers.get("Content-Length", "0")
            if not action or not length.isdecimal() or int(length) > MAX_BODY:
                return self.json({"error": "bad request"}, 400)
            try:
                body = json.loads(self.rfile.read(int(length)) or b"{}")
                if not isinstance(body, dict):
                    raise Refused("bad request")
                return self.json(action(body))
            except Refused as exc:
                return self.json({"error": str(exc), "fields": exc.fields}, 400)
            except (Exception, SystemExit) as exc:  # the page shows it; the server keeps running
                return self.json({"error": f"{type(exc).__name__}: {exc}"}, 500)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def cmd_ui(args: argparse.Namespace) -> int:
    app = App()
    server = make_server(app, args.port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/?token={app.token}"
    print(f"VibeJam is open in your browser. If it is not, go to:\n\n    {url}\n\n"
          "Keep this window open while you use it. Close it, or press Ctrl+C, to quit.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        while not app.closed.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass
    server.shutdown()
    return 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("ui", help="create a jam step by step in your browser")
    parser.add_argument("--port", type=int, default=0, help="port on 127.0.0.1 (default: any free one)")
    parser.add_argument("--no-browser", action="store_true", help="print the address instead of opening it")
    parser.set_defaults(fn=cmd_ui, no_config=True)
