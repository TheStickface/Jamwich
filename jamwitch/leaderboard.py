"""Draw the live leaderboard image shown at the top of README.md and BOARD.md.

  jamwitch leaderboard --publish            draw it and push it to the `leaderboard` branch
  jamwitch leaderboard --out FILE           draw it to a file

Ranked by points (board/points.json), then by commits in merged and open PRs. Each row also lists that
participant's newest PR commits, leaving out merge and fixup commits.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from . import board
from .config import TIERS, Config
from .util import gh_json

QUERY = """
query($owner: String!, $name: String!, $base: String!, $endCursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(first: 100, after: $endCursor, baseRefName: $base, states: [OPEN, MERGED]) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number state author { login }
        commits(last: 20) {
          totalCount nodes { commit { oid messageHeadline committedDate parents { totalCount } } }
        }
      }
    }
  }
}
"""
PANEL, BORDER, GOLD, SILVER, BRONZE = "#1F2A44", "#7C8DB5", "#F2B134", "#C9D1D9", "#C98B5A"
WIDTH, TOP, ROW, LINE = 840, 118, 52, 22
RECENT, HEADLINE_CHARS = 3, 80


def fetch_prs(cfg: Config, repo: str) -> list[dict]:
    owner, name = repo.split("/")
    pages: list = gh_json("api", "graphql", "--paginate", "--slurp", "-f", f"query={QUERY}",  # type: ignore[assignment]
                          "-f", f"owner={owner}", "-f", f"name={name}", "-f", f"base={cfg.main_branch}", cwd=cfg.root)
    return [pr for page in pages for pr in page["data"]["repository"]["pullRequests"]["nodes"]]


def recent_commits(prs: list[dict]) -> list[dict]:
    found: dict[str, dict] = {}
    for pr in prs:
        for commit in (node["commit"] for node in pr["commits"]["nodes"]):
            # Commit messages are untrusted: drop control characters, which would also break the SVG.
            title = "".join(c if c.isprintable() else " " for c in commit["messageHeadline"]).strip()
            if commit["parents"]["totalCount"] > 1 or title.startswith(("fixup!", "squash!")):
                continue
            if len(title) > HEADLINE_CHARS:
                title = title[:HEADLINE_CHARS - 3].rstrip() + "..."
            found[commit["oid"]] = {"title": title, "pr": pr["number"], "date": commit["committedDate"]}
    return sorted(found.values(), key=lambda c: c["date"], reverse=True)[:RECENT]


def standings(cfg: Config, state: dict, prs: list[dict]) -> list[dict]:
    totals = board.point_totals(cfg, state) if cfg.points_enabled else {login: 0 for login in cfg.roster()}
    rows = {login.lower(): {"login": login, "points": points, "commits": 0, "open": 0, "last": "", "prs": []}
            for login, points in totals.items()}
    for pr in prs:
        row = rows.get(((pr["author"] or {}).get("login") or "").lower())
        if row is None:
            continue
        row["prs"].append(pr)
        row["commits"] += pr["commits"]["totalCount"]
        for node in pr["commits"]["nodes"]:
            row["last"] = max(row["last"], node["commit"]["committedDate"][:10])
        if pr["state"] == "OPEN":
            row["open"] += 1
    ranked = sorted(rows.values(), key=lambda r: (-r["points"], -r["commits"], r["login"].lower()))
    for i, row in enumerate(ranked):
        row["recent"] = recent_commits(row["prs"])
        prev = ranked[i - 1] if i else None
        tied = prev and (prev["points"], prev["commits"]) == (row["points"], row["commits"])
        row["rank"] = prev["rank"] if tied and prev else i + 1
    return ranked


def text(x: int, y: int, value: object, size: int = 18, fill: str = "#FFFFFF", extra: str = "") -> str:
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(str(value))}</text>'


def row_height(row: dict) -> int:
    return ROW + (LINE * len(row["recent"]) + 6 if row["recent"] else 0)


def draw(cfg: Config, rows: list[dict]) -> str:
    height = TOP + sum(row_height(row) for row in rows) + 46
    right, bold = 'text-anchor="end"', 'font-weight="700"'
    title = f"{cfg.name} leaderboard"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        f'role="img" aria-label="{escape(title, {chr(34): "&quot;"})}" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
        f'<rect x="2" y="2" width="{WIDTH - 4}" height="{height - 4}" rx="16" fill="{PANEL}" '
        f'stroke="{BORDER}" stroke-width="4"/>',
        f'<clipPath id="titles"><rect x="78" y="0" width="650" height="{height}"/></clipPath>',
        text(32, 54, title, 30, extra=bold),
    ]
    columns = [(560, "Commits"), (670, "Open PRs"), (808, "Last commit")]
    if cfg.points_enabled:
        columns.insert(0, (440, "Points"))
    for x, label in columns:
        out.append(text(x, 98, label, 14, extra=right))
    y = TOP
    for row in rows:
        active = row["points"] or row["commits"]
        medal = {1: GOLD, 2: SILVER, 3: BRONZE}.get(row["rank"]) if active else None
        out.append(f'<rect x="20" y="{y}" width="{WIDTH - 40}" height="{row_height(row) - 8}" rx="10" fill="#000000" '
                   f'fill-opacity="{0.38 if row["rank"] == 1 and active else 0.2}"/>')
        if medal:
            out.append(f'<circle cx="48" cy="{y + 22}" r="15" fill="{medal}"/>')
        out.append(text(48, y + 28, row["rank"], 17, "#000000" if medal else "#FFFFFF", f'text-anchor="middle" {bold}'))
        out.append(text(78, y + 29, row["login"], 20, extra=bold))
        if cfg.points_enabled:
            out.append(text(440, y + 30, row["points"], 24, extra=f"{right} {bold}"))
        out.append(text(560, y + 29, row["commits"], extra=right))
        out.append(text(670, y + 29, row["open"] or "-", extra=right))
        out.append(text(808, y + 29, row["last"] or "-", 16, extra=right))
        for n, commit in enumerate(row["recent"]):
            line = y + ROW + LINE * n
            out.append(text(78, line, commit["title"], 14, extra='clip-path="url(#titles)"'))
            out.append(text(808, line, f"#{commit['pr']}", 14, extra=right))
        y += row_height(row)
    if cfg.points_enabled:
        tiers = ", ".join(f"{tier} {cfg.impact[tier]}" for tier in TIERS)
        bonus = f", clean landing +{cfg.clean_bonus}" if cfg.clean_bonus else ""
        footer = f"Per idea landed: {tiers}{bonus}. Ties break on commits."
    else:
        footer = "Ranked by commits in merged and open PRs."
    out.append(text(32, height - 20, footer, 14))
    return "\n".join([*out, "</svg>"]) + "\n"


def publish(cfg: Config, svg: str) -> None:
    """Replace the `leaderboard` branch with one parentless commit holding the image.

    It has its own branch so that refreshing it never adds commits to main or makes open PRs out of date.
    """
    root = cfg.root

    def git(*args: str, stdin: str | None = None) -> str:
        proc = subprocess.run(["git", *args], cwd=root, input=stdin, capture_output=True, text=True, encoding="utf-8")
        if proc.returncode != 0:
            raise SystemExit(f"git {args[0]} failed: {proc.stderr.strip()}")
        return proc.stdout.strip()

    with tempfile.TemporaryDirectory() as folder:
        image = Path(folder) / "leaderboard.svg"
        image.write_text(svg, encoding="utf-8", newline="\n")
        blob = git("hash-object", "-w", str(image))
    tree = git("mktree", stdin=f"100644 blob {blob}\tleaderboard.svg\n")
    commit = git("-c", "user.name=jam-leaderboard", "-c", "user.email=leaderboard@localhost",
                 "commit-tree", tree, "-m", "Update leaderboard")
    git("push", "--quiet", "--force", "origin", f"{commit}:refs/heads/leaderboard")


def cmd_leaderboard(cfg: Config, args: argparse.Namespace) -> int:
    repo = args.repo or cfg.repo
    if not repo:
        raise SystemExit("No repository is set: pass --repo owner/name, or run `jamwitch init`.")
    if not args.out and not args.publish:
        raise SystemExit("Nothing to do: pass --out FILE, --publish, or both.")
    rows = standings(cfg, board.load(cfg), fetch_prs(cfg, repo))
    svg = draw(cfg, rows)
    if args.out:
        Path(args.out).write_text(svg, encoding="utf-8", newline="\n")
    if args.publish:
        publish(cfg, svg)
        print("Published to the leaderboard branch.")
    for row in rows:
        print(f"{row['rank']}. {row['login']}: {row['points']} points, {row['commits']} commits")
    return 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("leaderboard", help="draw the leaderboard image")
    parser.add_argument("--repo", default="", help="owner/name (default: the jam's repository)")
    parser.add_argument("--out", default="", help="write the image to this file")
    parser.add_argument("--publish", action="store_true", help="push the image to the leaderboard branch")
    parser.set_defaults(fn=cmd_leaderboard)
