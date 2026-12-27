from __future__ import annotations

import tomllib

import pytest

from vibejam import balance, board, ci, scope
from vibejam.config import ConfigError, load, parse, set_value


def test_template_config_loads(jam):
    cfg = jam.cfg
    assert cfg.name == "Test Jam" and cfg.owner == "host" and cfg.repo == "host/test-jam"
    assert cfg.roster() == {"pal": "pal", "host": "host"}
    assert cfg.handle_of("PAL") == "pal" and cfg.handle_of("nobody") is None
    assert cfg.impact == {"none": 0, "small": 1, "medium": 3, "large": 5}


def test_set_value_replaces_and_inserts():
    text = '[jam]\nname = "A"  # note\n\n[participants]\n\n[limits]\nmax_open_prs = 3\n'
    text = set_value(text, "jam", "name", '"B"')
    text = set_value(text, "participants", "some-one", '"some_one"')
    data = tomllib.loads(text)
    assert data["jam"]["name"] == "B" and data["participants"] == {"some-one": "some_one"}
    assert data["limits"]["max_open_prs"] == 3


def test_fork_mode_is_rejected(tmp_path):
    with pytest.raises(ConfigError, match="not supported yet"):
        parse({"contrib": {"mode": "forks"}}, tmp_path)


def test_balance_ranges_strictness_and_ratios(jam, tmp_path):
    cfg = jam.cfg
    ok = {"greeting": {"a": {"text": "hi", "volume": 3, "author": "pal", "slice_id": "pal/a"}}}
    assert balance.check_content(ok, cfg) == []
    bad = {"greeting": {"a": {"volume": 11, "reach": 2, "mods": {"power": 1}}, "b": {"volume": "loud"}},
           "weapon": {"w": {"damage": 1}}}
    fails = balance.check_content(bad, cfg)
    assert any("volume=11 outside budget [0, 10]" in f for f in fails)
    assert any("'reach' has no budget entry" in f for f in fails)
    assert any("'mods.power' has no budget entry" in f for f in fails)
    assert any("volume is not a number" in f for f in fails)
    assert any("kind 'weapon' has no budget" in f for f in fails)

    data = tomllib.loads((jam.root / "vibejam.toml").read_text(encoding="utf-8"))
    data["balance"] = {"strict": False, "kinds": {"weapon": {"damage": {"min": 1, "max": 60}}},
                       "ratios": [{"kind": "weapon", "label": "sheet DPS", "num": ["damage", "count"],
                                   "den": ["cooldown"], "max": 120}]}
    loose = parse(data, tmp_path)
    assert balance.check_content({"weapon": {"w": {"damage": 50, "count": 2, "cooldown": 1.0, "extra": 9}}}, loose) == []
    fails = balance.check_content({"weapon": {"w": {"damage": 50, "count": 3, "cooldown": 1.0}}, "other": {"x": {"n": 1}}}, loose)
    assert fails == ["weapon 'w': sheet DPS 150.00 exceeds cap 120"]


def test_scope_line_caps_and_forbidden_references(jam):
    assert scope.check(jam.cfg, jam.root) == []
    jam.write("core/big.gd", "\n".join(f"# line {i}" for i in range(401)) + "\n")
    jam.write("core/peek.gd", 'const S := preload("res://slices/starter/hello/slice.gd")\n')
    jam.write("slices/pal/x/slice.gd", 'const M := preload("res://core/main.gd")\n')
    fails = scope.check(jam.cfg, jam.root)
    assert any(f.startswith("core/big.gd: 401 lines") for f in fails)
    assert any(f.startswith("core/peek.gd:1: `core` may not reference") for f in fails)
    assert len(fails) == 2


def test_points_math_and_board_render(jam):
    cfg = jam.cfg
    new = board.parse_idea(cfg, "medium", "a new   hero")
    grown = board.parse_idea(cfg, "medium-from-small", "finished the relic")
    assert new == {"impact": "medium", "reason": "a new hero"}
    assert board.idea_points(cfg, new, True) == 4 and board.idea_points(cfg, new, False) == 3
    assert board.idea_points(cfg, grown, True) == 2
    with pytest.raises(SystemExit):
        board.parse_idea(cfg, "small-from-large", "x")
    with pytest.raises(SystemExit):
        board.parse_idea(cfg, "huge", "x")

    owner_fail = [{"author": {"login": "host"}, "body": "## Jam Inspector: FAIL  (commit abc)"}]
    bot_fail = [{"author": {"login": "github-actions"}, "body": "## Jam Inspector: FAIL  (commit abc)"}]
    assert not board.is_clean_landing(cfg, owner_fail) and board.is_clean_landing(cfg, bot_fail)

    state = {"history": [{"pr": 2, "login": "pal", "title": "Hero", "merged_at": "2026-01-02T00:00:00Z",
                          "merge_commit": "", "clean_landing": True, "ideas": [new, grown]}]}
    assert board.point_totals(cfg, state) == {"pal": 6, "host": 0}
    board.save(cfg, state)
    text = (jam.root / "BOARD.md").read_text(encoding="utf-8")
    assert "## Scoring" in text and "| Medium | 3 | A complete new playable piece" in text
    assert "Clean landing: +1 for each new idea" in text and "points first, then commits" in text
    assert "| 1 | @pal | 6 |" in text and "| 2 | @host | 0 |" in text and "**+6** for 2 ideas" in text
    assert board.load(cfg) == state


REVIEW = {"verdict": "pass", "fixes": [], "landed": "Adds a wave greeting.",
          "ideas": [{"impact": "small", "already_scored": "none", "reason": "a new greeting @host"}],
          **{c: {"ok": True, "note": "fine"} for c in ci.CHECKS}}


def test_review_parsing_and_verdicts(jam):
    import json
    cfg = jam.cfg
    review = ci.parse_review(cfg, json.dumps(REVIEW))
    assert review is not None
    assert ci.parse_review(cfg, "") is None and ci.parse_review(cfg, "{}") is None
    assert ci.parse_review(cfg, json.dumps({**REVIEW, "ideas": []})) is None
    lowered = {**REVIEW, "ideas": [{"impact": "small", "already_scored": "large", "reason": "x"}]}
    assert ci.parse_review(cfg, json.dumps(lowered)) is None

    assert ci.decide(review, "ok") == "PASS" and ci.decide(review, "fail") == "FAIL"
    assert ci.decide(review, "conflict") == "FAIL" and ci.decide(review, "") == "INCOMPLETE"
    assert ci.decide(None, "ok") == "INCOMPLETE"
    assert ci.decide(None, "ok", review_enabled=False) == "PASS"
    assert ci.decide(None, "", review_enabled=False) == "INCOMPLETE"
    failed = {**review, "no_cheats": {"ok": False, "note": "god mode"}}
    assert ci.decide(failed, "ok") == "FAIL"


def test_verdict_comment(jam):
    cfg = jam.cfg
    verdict, body = ci.render(cfg, 7, "abcdef1234", REVIEW, "ok", "", "https://example/run")
    assert verdict == "PASS" and body.startswith("## Jam Inspector: PASS  (commit abcdef1)")
    assert "Suggested points: 1" in body and "@host decides: ask your AI agent to `inspect PR 7`" in body
    assert "a new greeting @\u200bhost" in body  # reviewer text cannot ping anyone

    verdict, body = ci.render(cfg, 7, "abcdef1234", REVIEW, "fail", "[FAIL] smoke test\nboom", "https://example/run")
    assert verdict == "FAIL" and "    [FAIL] smoke test" in body and "vibejam ladder" in body
    assert body.startswith(board.FAIL_HEADING)

    verdict, body = ci.render(cfg, 7, "abcdef1234", None, "ok", "", "https://example/run", review_enabled=False)
    assert verdict == "PASS" and "no automatic review is set up" in body and "Suggested points" not in body


def test_local_check_comment(jam):
    from vibejam import gates, inspect_pr
    cfg = jam.cfg
    clean_report = gates.Report()
    passed, body = inspect_pr.render(cfg, "abcdef1234", clean_report, "ok", "")
    assert passed and body.startswith("## Jam check: PASS  (commit abcdef1)")
    assert not body.startswith(board.FAIL_HEADING)  # an automatic check never costs a clean landing

    bad = gates.Report()
    bad.fails.append("`x.gd`: spawns processes: `OS.execute(\"a\")` ``` @someone")
    passed, body = inspect_pr.render(cfg, "abcdef1234", bad, "blocked", "")
    assert not passed and "## Jam check: FAIL" in body and "Not run: fix the gates first" in body
    report_lines = [ln for ln in body.splitlines() if "spawns processes" in ln]
    assert report_lines and all(ln.startswith("    ") for ln in report_lines)  # PR text stays inside a code block
    assert not board.is_clean_landing(cfg, [{"author": {"login": "host"}, "body": "## Jam Inspector: FAIL"}])
    assert board.is_clean_landing(cfg, [{"author": {"login": "host"}, "body": body}])

    passed, body = inspect_pr.render(cfg, "abcdef1234", clean_report, "fail", "[FAIL] balance budget\n    too loud")
    assert not passed and "    [FAIL] balance budget" in body and "vibejam ladder" in body
    passed, body = inspect_pr.render(cfg, "abcdef1234", clean_report, "conflict", "core/main.gd")
    assert not passed and "Rebase onto main" in body


def test_clean_strips_links_tokens_and_markup():
    out = ci.clean("see https://evil.example/x  ghp_abcdef123 <b> | ![img]")
    assert "http" not in out and "ghp_" not in out and "<" not in out and "\\|" in out
