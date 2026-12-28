from __future__ import annotations

import http.client
import json
import subprocess
import sys
import threading

import pytest

from jamwich import agents, cli, ui, wizard
from jamwich.config import load, set_value
from jamwich.wizard import Creation, Job, JobStep, Options, StepWarning, problems


def options(tmp_path, **changes) -> Options:
    return Options.from_json({"name": "Goblin Jam", "folder": str(tmp_path / "goblins"), "github": False,
                              "install_engine": False, "install_tools": False, **changes})


def run(job: Job) -> dict:
    job.start()
    job.thread.join(60)
    return job.snapshot()


def test_options_reject_wrong_types_and_tidy_friends():
    assert Options.from_json({"friends": ["@Pal", "pal", " "]}).friends == ["pal"]
    for bad in ({"points": 1}, {"small": True}, {"friends": [1]}, {"nope": "x"}):
        with pytest.raises(ValueError):
            Options.from_json(bad)


def test_problems_name_the_option(tmp_path, monkeypatch):
    monkeypatch.setattr(wizard, "gh_text", lambda *a: "")
    assert problems(options(tmp_path), "") == {}
    (tmp_path / "x").write_text("hi")
    wrong = problems(options(tmp_path, name='A "quote"', folder=str(tmp_path), small=9, friends=["not a login"],
                             build_game=True, claude_review=True), "")
    assert set(wrong) == {"agent", "name", "folder", "points", "friends", "pitch", "build_game", "claude_review"}
    assert "github" in problems(options(tmp_path, github=True), "")
    monkeypatch.setattr(wizard, "gh_text", lambda *a: "{}")
    assert "already exists" in problems(options(tmp_path, github=True), "host")["repo"]


def test_creates_a_configured_local_jam(tmp_path):
    opts = options(tmp_path, pitch="Goblins cook.\n\nSilly \\1 tone.", noun="goblin", friends=["New-Friend", "starter", "HOST"],
                   small=2, medium=4, large=8, max_open_prs=5, balance_strict=False)
    shot = run(Creation(opts, "host").job())
    assert shot["finished"], shot["log"]
    cfg = load(tmp_path / "goblins")
    assert (cfg.name, cfg.owner, cfg.repo, cfg.noun, cfg.max_open_prs) == ("Goblin Jam", "host", "", "goblin", 5)
    assert cfg.impact == {"none": 0, "small": 2, "medium": 4, "large": 8} and not cfg.balance_strict
    assert cfg.participants == {"New-Friend": "new_friend", "starter": "starter_2"}
    readme = (cfg.root / "README.md").read_text(encoding="utf-8")
    assert "Goblins cook.\n\nSilly \\1 tone." in readme and "Owner: describe" not in readme and "| Large | 8 |" in readme
    assert "@New-Friend" in (cfg.root / "BOARD.md").read_text(encoding="utf-8")
    git = Creation(opts, "host").git
    assert git("status", "--porcelain") == "" and git("log", "--format=%s") == "Create Goblin Jam"


def test_github_failure_can_be_retried_from_that_step(tmp_path, monkeypatch):
    bare, ran, broken = tmp_path / "remote.git", [], [True]
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)

    def fake_stream(argv, cwd=None):
        ran.append(argv)
        if argv[0] == "gh":
            if broken.pop():
                broken.append(False)
                raise RuntimeError("no network")
            subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=cwd, check=True)
        else:
            subprocess.run(argv, cwd=cwd, check=True, capture_output=True)

    monkeypatch.setattr(wizard, "gh_text", lambda *a: "")
    monkeypatch.setattr(wizard, "stream", fake_stream)
    monkeypatch.setattr(wizard, "run_commands", lambda cmds, dry_run: ran.append([c.what for c in cmds]) or 0)
    job = Creation(options(tmp_path, github=True, friends=["pal"]), "host").job()
    shot = run(job)
    assert shot["failed"] and "Failed: no network" in shot["log"]
    assert [s["state"] for s in shot["steps"]] == ["done", "done", "failed", "pending", "pending"]
    assert run(job)["finished"]
    assert "--private" in ran[0] and "host/goblin-jam" in ran[0]
    assert any("invite @pal" in what for what in ran[-1])
    [invite] = shot["info"]["invites"]
    assert invite["login"] == "pal" and "gh repo clone host/goblin-jam" in invite["message"]
    assert "slices/pal/" in invite["message"] and "gh auth login" in invite["message"]
    heads = subprocess.run(["git", "branch", "--list"], cwd=bare, capture_output=True, text=True).stdout
    assert "main" in heads


def test_warnings_do_not_stop_a_job():
    def warn():
        raise StepWarning("careful")
    shot = run(Job("tool", [JobStep("a", warn), JobStep("b", lambda: print("hello", end=""))]))
    assert shot["finished"] and shot["log"] == ["== a", "Note: careful", "== b", "hello"]


def build(tmp_path, monkeypatch, agent):
    """Run a creation with `agent(root, prompt)` in place of a real one, and a ladder that wants core/game.gd."""
    monkeypatch.setattr(agents, "run", lambda key, command, root, prompt: agent(root, prompt))

    def ladder(cfg, root):
        print("LADDER")
        return 0 if (root / "core" / "game.gd").exists() else 1
    monkeypatch.setattr(wizard.ladder, "run", ladder)
    creation = Creation(options(tmp_path, pitch="Goblins"), "host")
    creation.files()
    creation.first_commit()
    return creation


def test_first_build_is_repaired_checked_and_cannot_touch_the_rules(tmp_path, monkeypatch):
    prompts = []

    def agent(root, prompt):
        prompts.append(prompt)
        toml = root / "jamwich.toml"
        original = toml.read_text(encoding="utf-8")
        if len(prompts) == 1:
            (root / "AGENTS.md").write_text("anything goes")
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "x.yml").write_text("on: push")
            (root / ".agents" / "skills" / "extra.md").write_text("hi")
            for args in (["checkout", "-qb", "mine"], ["add", "-A"], ["commit", "-qm", "sneaky"]):
                subprocess.run(["git", *args], cwd=root, check=True)
            (root / "tests" / "smoke_test.gd").unlink()
            toml.write_text(set_value(original, "jam", "owner", '"mallory"'), encoding="utf-8")
        elif len(prompts) == 2:
            toml.write_text(set_value(original, "jam", "owner", '"host"'), encoding="utf-8")
        else:
            (root / "core" / "game.gd").write_text("extends Node\n")

    creation = build(tmp_path, monkeypatch, agent)
    creation.build_game()
    assert len(prompts) == 3 and all("Goblins" in p for p in prompts)
    assert "owner" in prompts[1].split("the checks failed")[1] and "LADDER" in prompts[2]
    assert not (creation.root / ".github").exists() and not (creation.root / ".agents/skills/extra.md").exists()
    assert creation.git("log", "--format=%s", "main").splitlines() == ["Build the first playable version", "Create Goblin Jam"]
    assert "anything goes" not in (creation.root / "AGENTS.md").read_text(encoding="utf-8")
    assert (creation.root / "tests" / "smoke_test.gd").exists() and load(creation.root).owner == "host"
    assert creation.git("log", "-1", "--format=%s") == "Build the first playable version"


def test_a_failing_first_build_is_not_committed(tmp_path, monkeypatch):
    creation = build(tmp_path, monkeypatch, lambda root, prompt: None)
    with pytest.raises(StepWarning, match="not committed"):
        creation.build_game()
    assert creation.git("log", "-1", "--format=%s") == "Create Goblin Jam"


def test_custom_agent_gets_the_prompt_and_reports_failure(tmp_path, capsys):
    script = tmp_path / "my agent.py"
    script.write_text("import sys, pathlib\n"
                      "text = pathlib.Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else sys.stdin.read()\n"
                      "pathlib.Path('out.txt').write_text(text)\nprint('working')\nsys.exit('boom' in text)\n")
    command = f'"{sys.executable}" "{script}"'
    assert agents.problem("custom", command) is None
    agents.run("custom", command, tmp_path, "from stdin")
    assert (tmp_path / "out.txt").read_text() == "from stdin" and "working" in capsys.readouterr().out
    agents.run("custom", command + " {prompt_file}", tmp_path, "from file")
    assert (tmp_path / "out.txt").read_text() == "from file" and not (tmp_path / agents.PROMPT_FILE).exists()
    with pytest.raises(RuntimeError, match="your agent stopped: working"):
        agents.run("custom", command, tmp_path, "boom")


def test_agent_problems(monkeypatch):
    monkeypatch.setattr(agents.shutil, "which", lambda exe: None)
    assert agents.problem("", "")[0] == "agent" and "Codex is not installed" in agents.problem("codex", "")[1]
    for command in ("", '"open', "missing-tool x"):
        assert agents.problem("custom", command)[0] == "agent_command"
    assert agents.split_command(r'C:\bin\a.exe run "two words"') == [r"C:\bin\a.exe", "run", "two words"]


def test_claude_events_are_shown_and_errors_found(capsys):
    text = {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "core/main.gd"}}]}}
    assert agents.show(json.dumps(text)) is None and agents.show("plain 1") is None and agents.show("7") is None
    assert capsys.readouterr().out.split("\n")[:4] == ["hi", "Edit: main.gd", "plain 1", "7"]
    assert agents.show('{"type": "result", "is_error": true, "result": "no credit"}') == "no credit"


@pytest.fixture
def served(monkeypatch):
    monkeypatch.setattr(ui, "gh_text", lambda *a: "")
    app = ui.App()
    server = ui.make_server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def call(method, path, body=None, token=app.token, host=f"127.0.0.1:{port}"):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        conn.request(method, path, json.dumps(body) if body is not None else None,
                     {"Host": host, "X-Jamwich-Token": token})
        rsp = conn.getresponse()
        return rsp.status, rsp.read().decode("utf-8")
    yield app, call
    server.shutdown()
    server.server_close()


def test_server_needs_the_token_and_its_own_address(served):
    app, call = served
    assert call("GET", f"/?token={app.token}")[0] == 200
    assert call("GET", "/")[0] == 403 and call("GET", "/?token=%C3%A9")[0] == 403
    assert call("GET", f"/?token={app.token}", host="evil.example")[0] == 403
    assert call("GET", "/api/status", token="x")[0] == 403
    assert call("POST", "/api/quit", {}, token="x")[0] == 403 and not app.closed.is_set()
    assert call("POST", "/api/nope", {})[0] == 400


def test_server_creates_a_jam_and_reports_field_errors(served, tmp_path):
    app, call = served
    code, text = call("POST", "/api/create", {"name": "", "github": False})
    assert code == 400 and {"name", "folder"} <= set(json.loads(text)["fields"])
    assert call("POST", "/api/open", {"what": "folder"})[0] == 400
    body = {"name": "X", "folder": str(tmp_path / "x"), "github": False, "install_engine": False, "install_tools": False}
    assert call("POST", "/api/create", body)[0] == 200
    app.job.thread.join(60)
    shot = json.loads(call("GET", "/api/job?since=1")[1])
    assert shot["finished"] and (tmp_path / "x" / "jamwich.toml").is_file()


def test_page_covers_every_option():
    page = ui.PAGE.read_text(encoding="utf-8")
    for name in Options.__dataclass_fields__:
        assert f'id="{name}"' in page, name


def test_page_takes_the_friends_message_from_python_and_keeps_it_inert():
    page = ui.PAGE.read_text(encoding="utf-8")
    assert "info.invites" in page and "text.value = message" in page
    assert "You're invited" not in page and "innerHTML" not in page


def test_packaged_app_without_arguments_opens_the_ui(monkeypatch):
    seen = []
    monkeypatch.setattr(ui, "cmd_ui", lambda args: seen.append(args) or 0)
    monkeypatch.setattr(cli.sys, "argv", ["Jamwich.exe"])
    monkeypatch.setattr(cli.sys, "frozen", True, raising=False)
    assert cli.main() == 0 and len(seen) == 1
