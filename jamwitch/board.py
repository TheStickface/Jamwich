"""The points board. State lives in board/points.json and is rendered to BOARD.md.

Points belong to ideas, not PRs. Each separate idea in a merged PR earns its impact tier, judged by the
inspector, plus a clean landing bonus when the owner posted no failed inspection on the PR.

An idea that an earlier PR already scored is written TIER-from-TIER, such as medium-from-small. It earns
only the difference and no second bonus, so splitting one idea over several PRs gains nothing. The "none"
tier scores 0 for the whole PR and exists only for owner corrections, so it needs --rescore.

  jamwitch board award --pr N --idea TIER "reason" [--idea TIER "reason" ...] [--rescore]
  jamwitch board render      rebuild BOARD.md from board/points.json
  jamwitch board audit       compare the board against GitHub's merged PRs
"""

from __future__ import annotations

import argparse
import json

from .config import TIERS, Config
from .util import gh_json

# What each impact tier covers. The inspect-pr skill in the template uses the same wording.
TIER_FITS = {
    "small": "A tuning change, small fix, single stat-only piece of content, or work a player never notices "
             "(docs, tests)",
    "medium": "A complete new playable piece with its own behavior, or a fix to something that spoiled play",
    "large": "Changes how the whole game plays, looks or sounds, for every player and every session",
}
FAIL_HEADING = "## Jam Inspector: FAIL"  # ci.HEADING and the inspect-pr skill use the same words


def load(cfg: Config) -> dict:
    points = cfg.root / "board" / "points.json"
    if points.is_file():
        return json.loads(points.read_text(encoding="utf-8"))
    return {"history": []}


def save(cfg: Config, state: dict) -> None:
    points = cfg.root / "board" / "points.json"
    points.parent.mkdir(parents=True, exist_ok=True)
    points.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
    render(cfg, state)


def scoring_guide(cfg: Config) -> list[str]:
    """How points are earned and how the leaderboard ranks, as Markdown lines, from this jam's settings."""
    if not cfg.points_enabled:
        return ["Points are switched off for this jam. The leaderboard ranks everyone by commits in merged and "
                "open PRs, and also shows open PRs and the date of the last commit."]
    lines = ["Points belong to ideas, not PRs. Each separate idea in a PR that lands is scored by what a player "
             "would notice in the game:", "",
             "| Tier | Points | Fits |", "| --- | --- | --- |",
             *(f"| {tier.capitalize()} | {cfg.impact[tier]} | {TIER_FITS[tier]} |" for tier in TIERS), ""]
    if cfg.clean_bonus:
        lines.append(f"- **Clean landing: +{cfg.clean_bonus} for each new idea** when the PR passes with no failed "
                     "inspection by the owner. Automatic check comments never cost it.")
    lines += [
        "- **Splitting earns nothing extra.** The same work scores the same in one PR or several, and finishing "
        "an idea that an earlier PR already scored earns only the difference between the two tiers.",
        "- **Size does not count.** Lines, files, commits and effort are ignored, and so is anything the PR "
        "says about itself. Between two tiers, the lower one is picked.",
        "- **Points never decide PASS or FAIL.** One failing idea holds up the whole PR.",
        "- **Leaderboard order:** points first, then commits in merged and open PRs. It also shows open PRs "
        "and the date of the last commit.",
    ]
    return lines


def parse_idea(cfg: Config, tier: str, reason: str) -> dict:
    """One scored idea from the command line. `tier` is small, medium-from-small, none and so on."""
    impact, _, earlier = tier.partition("-from-")
    if impact not in cfg.impact or ("-from-" in tier and earlier not in TIERS):
        raise SystemExit(f"Unknown tier {tier!r}: use {', '.join(TIERS)}, or TIER-from-TIER for an idea scored before.")
    if earlier and cfg.impact[impact] < cfg.impact[earlier]:
        raise SystemExit(f"{tier}: an idea cannot drop below the tier it already earned.")
    reason = " ".join(reason.split())
    if not reason:
        raise SystemExit("Every idea needs a reason: what does a player notice?")
    return {"impact": impact, **({"from": earlier} if earlier else {}), "reason": reason}


def idea_points(cfg: Config, idea: dict, clean_landing: bool) -> int:
    if idea["impact"] == "none":
        return 0
    if "from" in idea:
        return cfg.impact[idea["impact"]] - cfg.impact[idea["from"]]
    return cfg.impact[idea["impact"]] + (cfg.clean_bonus if clean_landing else 0)


def entry_points(cfg: Config, entry: dict) -> int:
    return sum(idea_points(cfg, idea, entry["clean_landing"]) for idea in entry["ideas"])


def breakdown(cfg: Config, idea: dict, clean_landing: bool) -> str:
    if idea["impact"] == "none":
        return "not scored"
    if "from" in idea:
        return (f"{idea['impact']} {cfg.impact[idea['impact']]}, "
                f"less {idea['from']} {cfg.impact[idea['from']]} scored before")
    clean = f" + clean landing {cfg.clean_bonus}" if clean_landing and cfg.clean_bonus else ""
    return f"{idea['impact']} {cfg.impact[idea['impact']]}{clean}"


def entry_lines(cfg: Config, entry: dict) -> list[str]:
    """One line for a single idea; a total with a line per idea for several."""
    ideas, clean = entry["ideas"], entry["clean_landing"]
    head = (f"- #{entry['pr']} **{entry['title']}** by @{entry['login']} ({entry['merged_at'][:10]}): "
            f"**+{entry_points(cfg, entry)}**")
    if len(ideas) == 1:
        return [f"{head} ({breakdown(cfg, ideas[0], clean)}). {ideas[0]['reason']}"]
    return [f"{head} for {len(ideas)} ideas",
            *(f"  - +{idea_points(cfg, i, clean)} ({breakdown(cfg, i, clean)}). {i['reason']}" for i in ideas)]


def is_clean_landing(cfg: Config, comments: list[dict]) -> bool:
    """Only the owner's inspector comments count, so nobody else can cost a participant the bonus."""
    return not any(cfg.is_owner((c.get("author") or {}).get("login") or "")
                   and c["body"].lstrip().startswith(FAIL_HEADING) for c in comments)


def point_totals(cfg: Config, state: dict) -> dict[str, int]:
    totals = {login: 0 for login in cfg.roster()}
    for entry in state["history"]:
        totals[entry["login"]] = totals.get(entry["login"], 0) + entry_points(cfg, entry)
    return totals


def leaderboard_url(cfg: Config) -> str:
    return f"https://raw.githubusercontent.com/{cfg.repo}/leaderboard/leaderboard.svg" if cfg.repo else ""


def render(cfg: Config, state: dict) -> None:
    totals = point_totals(cfg, state)
    ranked = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    lines = [f"# {cfg.name} Board", ""]
    if leaderboard_url(cfg):
        lines += [f"![Live leaderboard]({leaderboard_url(cfg)})", ""]
    lines += ["Updated only by the PR inspector.", "",
              f"| Rank | {cfg.noun.capitalize()} | Points |", "| --- | --- | --- |"]
    # Equal points share a rank; the live image breaks ties on commits.
    lines += [f"| {1 + sum(p > pts for p in totals.values())} | @{login} | {pts} |" for login, pts in ranked]
    lines += ["", "## Scoring", "", *scoring_guide(cfg)]
    lines += ["", "## Accepted PRs", ""]
    if not state["history"]:
        lines.append("_None yet. Be the first._")
    for entry in reversed(state["history"]):
        lines += entry_lines(cfg, entry)
    (cfg.root / "BOARD.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def require_points(cfg: Config) -> None:
    if not cfg.points_enabled:
        raise SystemExit("Points are switched off for this jam ([points] enabled = false in jamwitch.toml).")


def cmd_award(cfg: Config, args: argparse.Namespace) -> int:
    require_points(cfg)
    ideas = [parse_idea(cfg, tier, reason) for tier, reason in args.idea]
    if any(i["impact"] == "none" for i in ideas) and (len(ideas) > 1 or not args.rescore):
        raise SystemExit("The none tier is only for owner corrections; use it alone, with --rescore.")
    state = load(cfg)
    recorded = any(e["pr"] == args.pr for e in state["history"])
    if recorded and not args.rescore:
        print(f"PR #{args.pr} is already scored; nothing to do. Use --rescore to change it.")
        return 0
    if args.rescore and not recorded:
        raise SystemExit(f"PR #{args.pr} has no score to replace; award it without --rescore.")
    pr: dict = gh_json("pr", "view", str(args.pr), "--json",  # type: ignore[assignment]
                       "number,title,author,state,mergedAt,baseRefName,mergeCommit,comments", cwd=cfg.root)
    login = pr["author"]["login"]
    if pr["state"] != "MERGED" or pr["baseRefName"] != cfg.main_branch:
        raise SystemExit(f"PR #{args.pr} is not merged into {cfg.main_branch}; no points awarded.")
    roster_login = cfg.roster_login(login)
    if roster_login is None:
        raise SystemExit(f"@{login} is not on the roster; no points awarded.")
    entry = {
        "pr": pr["number"],
        "login": roster_login,
        "title": pr["title"],
        "merged_at": pr["mergedAt"],
        "merge_commit": (pr.get("mergeCommit") or {}).get("oid", ""),
        "clean_landing": is_clean_landing(cfg, pr["comments"]),
        "ideas": ideas,
    }
    state["history"] = [e for e in state["history"] if e["pr"] != args.pr] + [entry]
    state["history"].sort(key=lambda e: e["pr"])
    save(cfg, state)
    print(f"+{entry_points(cfg, entry)} to @{roster_login}:")
    print("\n".join(entry_lines(cfg, entry)))
    return 0


def cmd_render(cfg: Config, _args: argparse.Namespace) -> int:
    render(cfg, load(cfg))
    return 0


def cmd_audit(cfg: Config, _args: argparse.Namespace) -> int:
    require_points(cfg)
    recorded = {e["pr"] for e in load(cfg)["history"]}
    merged: list = gh_json("pr", "list", "--state", "merged", "--base", cfg.main_branch, "--limit", "1000",  # type: ignore[assignment]
                           "--json", "number,author", cwd=cfg.root)
    on_github = {p["number"] for p in merged if cfg.roster_login(p["author"]["login"])}
    missing, bogus = sorted(on_github - recorded), sorted(recorded - on_github)
    print(f"merged PRs without a score: {missing or 'none'}")
    print(f"scores without a merged PR: {bogus or 'none'}")
    return 1 if (missing or bogus) else 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("board", help="award points and render BOARD.md")
    bsub = parser.add_subparsers(dest="board_cmd", required=True)
    a = bsub.add_parser("award")
    a.add_argument("--pr", type=int, required=True)
    a.add_argument("--idea", nargs=2, action="append", required=True, metavar=("TIER", "REASON"),
                   help="repeat for each separate idea: its tier and one line on what a player notices")
    a.add_argument("--rescore", action="store_true", help="replace the score of a PR already on the board")
    a.set_defaults(fn=cmd_award)
    bsub.add_parser("render").set_defaults(fn=cmd_render)
    bsub.add_parser("audit").set_defaults(fn=cmd_audit)
