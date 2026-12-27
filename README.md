# JamWitch

Run a vibecode game jam with friends. Everyone, with their AI agent, adds isolated **slices** to one shared game through parallel pull requests. JamWitch supplies the rules and the machinery that keep that fair and conflict-free:

- **A slice contract.** Each participant works in `slices/<handle>/<idea>/`. The game discovers slices by folder, so nobody edits shared code to add content.
- **Deterministic PR gates.** Owner-only paths, no executables or archives, no process spawning, networking or machine-identity calls, a per-person open PR limit, and approval for new packages.
- **A verification ladder.** Scope lint, project check, parse gate, smoke test, and a balance budget checked against what the running game actually registered.
- **Runs on your computer.** Nothing needs a CI service: participants run `jamwitch check` before they push, and the owner runs `jamwitch inspect` to check open PRs and record the result on GitHub. GitHub Actions workflows are an opt-in.
- **An AI inspector.** An `/inspect-pr` skill the owner uses to review and land PRs, plus an optional read-only Claude review in Actions.
- **A points board and live leaderboard**, which can be switched off.

Godot 4 is the first supported engine. The jam machinery is engine-neutral; engine checks live in an adapter.

## Start a jam

### With the app

Start `JamWitch` (one file, no Python needed to open it), or run `jamwitch ui` if you have the command installed. It opens a guided page in your browser that:

1. checks for Git, the GitHub CLI, Python and Claude Code, installs what is missing where it can (winget on Windows, Homebrew on macOS), and logs you in to GitHub;
2. takes the jam's name, a description of the game, the starter it begins with, your friends' GitHub logins, and the settings for points, limits and checks;
3. creates the jam: files, Godot, first commit, GitHub repo, pull request rules and invitations.

You can have Claude Code build the first version from your description: it reshapes the arena starter, or writes a small base game in a blank project. It can only read and edit files in the jam folder, its changes to the jam's rules are undone, and the result is committed only if it passes the ladder in Godot. If a step fails, fix the cause and retry from that step.

The page is served to this computer only and stops when you close the app's window.

To build the app for your system, into `dist/`:

```bash
pip install -e ".[app]"
python scripts/build_app.py
```

The app is not code-signed, so Windows or macOS may warn before opening a copy that was downloaded.

### With commands

You need Python 3.11+, git, and the [GitHub CLI](https://cli.github.com) logged in.

```bash
pip install "jamwitch @ git+https://github.com/TheStickface/VibeJam-Core@v0.1.0"
jamwitch new my-jam --name "My Jam"
cd my-jam
git init -b main
gh repo create my-jam --private --source . --push
jamwitch init        # configures the jam and protects main
jamwitch invite <friend's GitHub login>
```

`jamwitch init --dry-run` shows every change first. Then describe your game in the jam's `README.md`, commit, and push. Participants read that page and `AGENTS.md`, and so do their agents.

## Commands

| Command | What it does |
| --- | --- |
| `jamwitch ui` | Create a jam step by step in the browser |
| `jamwitch new <folder> [--starter arena\|blank]` | Create a jam from the template |
| `jamwitch init` | Write `jamwitch.toml`, regenerate the docs and workflows, and set up the GitHub repo |
| `jamwitch invite <login>` | Add a participant to the roster and invite them to the repo |
| `jamwitch doctor` | Report what is still missing from the setup |
| `jamwitch provision` | Install the pinned engine build, checked against its published SHA-512 |
| `jamwitch play`, `jamwitch editor` | Run the game, or open it in the engine's editor |
| `jamwitch check` | For participants, before pushing: the PR gates on your branch, then the ladder |
| `jamwitch inspect --all [--ladder]` | For the owner: check open PRs, set the `gates` status and comment on failures |
| `jamwitch ladder [--root PATH]` | Run every verification step; ends in `LADDER OK` or `LADDER FAIL` |
| `jamwitch gates diff --base A --head B --author LOGIN` | Run the PR gates on two local refs |
| `jamwitch gates pr --pr N` | Run the PR gates on a GitHub PR |
| `jamwitch board award/render/audit` | Award points for a merged PR and rebuild `BOARD.md` |
| `jamwitch leaderboard --publish` | Draw the leaderboard image and push it to the `leaderboard` branch |
| `jamwitch render` | Rewrite the generated files after editing `jamwitch.toml` |

## Starters

A new jam starts as one of these (`jamwitch new --starter`, or "Start from" in the app):

- **`arena`** (default): a working top-down survivors game with heroes, weapons, relics, enemies, bosses and ten waves. Slices add to it, including custom weapons, and listen to its events. Art and sound are from the CC0 Ninja Adventure pack (about 3 MB).
- **`blank`**: no game. The main scene lists what the slices registered, for you to build on.

The choice is recorded as `[jam] starter` in `jamwitch.toml`, so regenerated docs match it.

## How a jam repo is laid out

```text
jamwitch.toml                  the jam: owner, roster, limits, protected paths, points, balance caps
AGENTS.md, README.md          rules and game description that people and agents read
core/                         the shared game; contracts/jam_slice.gd and autoloads/jam_registry.gd
slices/<handle>/<idea>/       one folder per idea; slice.gd extends JamSlice
tests/                        smoke_test.gd, dump_registry.gd, and any *_test.gd
.github/workflows/            only with Actions switched on: PR gates, unattended inspector, leaderboard
.claude/skills/inspect-pr/    the owner's landing procedure
```

A slice registers content by kind, and the owner caps every numeric field in `jamwitch.toml`:

```gdscript
extends JamSlice


func register(registry: Node) -> void:
	registry.call("add", "weapon", "spoon", {"damage": 4, "cooldown": 0.8})
```

```toml
[balance.kinds.weapon]
damage = { min = 1, max = 60 }
cooldown = { min = 0.2, max = 10 }
```

## How PRs are judged

By default everything runs locally and costs nothing:

1. A participant commits and runs `jamwitch check`: the gates on their branch, then the ladder.
2. The owner runs `jamwitch inspect --all` from an up-to-date main checkout. The gates read each PR as data, using the config and tooling from main, so a PR cannot change the rules it is judged by. The result is recorded as the `gates` commit status, which branch protection can require, and failures get a "Jam check" comment.
3. `jamwitch inspect --all --ladder` also runs each passing PR's code through the ladder, in a throwaway merge worktree on the owner's computer. The gates block process spawning, networking and native extensions before any PR code runs, but read the diff of a PR you do not trust first.
4. The owner lands PRs with `/inspect-pr`, which awards points and republishes the leaderboard.

### Optional: GitHub Actions

`jamwitch init --actions` adds three workflows that do steps 2 and 3 on every push, plus the leaderboard. They are free on public repos; private repos spend Actions minutes. The workflows use `pull_request_target`, so the workflow files, the config and the tooling always come from the main branch. The only job that runs PR code is the ladder, which holds no secrets and drops the repository token first. The unattended inspector posts a PASS, FAIL or INCOMPLETE comment and never approves, merges or awards points. `jamwitch init --actions --claude-review` adds a read-only Claude review to it; store your token as the command explains.

## Limits in this version

- Participants need write access and push branches to the jam repo. Fork-based jams with untrusted contributors are not supported yet.
- Godot is the only engine adapter.
- The live leaderboard image is served from a branch of the jam repo, so it shows in the README only for public repos.
- Branch protection on a private repo needs a paid GitHub plan. Without it, GitHub does not stop anyone with write access from pushing to main.
- A jam repo installs this tooling from this repository, so participants need read access to it while it is private.
- The only game starter is the 2D arena. For any other kind of game, start blank and build or describe it first.

## Development

```bash
pip install -e ".[dev]"
pytest
```

Tests that run the real engine are skipped unless Godot is installed (`jamwitch provision`) or `JAMWITCH_GODOT` points to a Godot binary.

MIT licensed.
