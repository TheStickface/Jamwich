# VibeJam-Core

Run a vibecode game jam with friends. Everyone, with their AI agent, adds isolated **slices** to one shared game through parallel pull requests. VibeJam-Core supplies the rules and the machinery that keep that fair and conflict-free:

- **A slice contract.** Each participant works in `slices/<handle>/<idea>/`. The game discovers slices by folder, so nobody edits shared code to add content.
- **Deterministic PR gates.** Owner-only paths, no executables or archives, no process spawning, networking or machine-identity calls, a per-person open PR limit, and approval for new packages.
- **A verification ladder.** Scope lint, project check, parse gate, smoke test, and a balance budget checked against what the running game actually registered.
- **An optional AI inspector.** A read-only Claude review on every PR, plus an `/inspect-pr` skill the owner uses to land PRs.
- **A points board and live leaderboard**, which can be switched off.

Godot 4 is the first supported engine. The jam machinery is engine-neutral; engine checks live in an adapter.

## Start a jam

You need Python 3.11+, git, and the [GitHub CLI](https://cli.github.com) logged in.

```bash
pip install "vibejam-core @ git+https://github.com/TheStickface/VibeJam-Core@v0.1.0"
vibejam new my-jam --name "My Jam"
cd my-jam
git init -b main
gh repo create my-jam --private --source . --push
vibejam init        # configures the jam, protects main, switches the inspector on
vibejam invite <friend's GitHub login>
```

`vibejam init --dry-run` shows every change first. Then describe your game in the jam's `README.md`, commit, and push. Participants read that page and `AGENTS.md`, and so do their agents.

## Commands

| Command | What it does |
| --- | --- |
| `vibejam new <folder>` | Create a jam from the template |
| `vibejam init` | Write `vibejam.toml`, regenerate the docs and workflows, and set up the GitHub repo |
| `vibejam invite <login>` | Add a participant to the roster and invite them to the repo |
| `vibejam doctor` | Report what is still missing from the setup |
| `vibejam provision` | Install the pinned engine build, checked against its published SHA-512 |
| `vibejam play`, `vibejam editor` | Run the game, or open it in the engine's editor |
| `vibejam ladder [--root PATH]` | Run every verification step; ends in `LADDER OK` or `LADDER FAIL` |
| `vibejam gates diff --base A --head B --author LOGIN` | Run the PR gates on two local refs |
| `vibejam gates pr --pr N` | Run the PR gates on a GitHub PR |
| `vibejam board award/render/audit` | Award points for a merged PR and rebuild `BOARD.md` |
| `vibejam render` | Rewrite the generated files after editing `vibejam.toml` |

## How a jam repo is laid out

```text
vibejam.toml                  the jam: owner, roster, limits, protected paths, points, balance caps
AGENTS.md, README.md          rules and game description that people and agents read
core/                         the shared game; contracts/jam_slice.gd and autoloads/jam_registry.gd
slices/<handle>/<idea>/       one folder per idea; slice.gd extends JamSlice
tests/                        smoke_test.gd, dump_registry.gd, and any *_test.gd
.github/workflows/            PR gates, unattended inspector, leaderboard
.claude/skills/inspect-pr/    the owner's landing procedure
```

A slice registers content by kind, and the owner caps every numeric field in `vibejam.toml`:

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

Workflows use `pull_request_target`, so the workflow files, the config and this tooling always come from the main branch: a PR cannot change the rules it is judged by. PR content is read as data. The only job that runs PR code is the ladder, which holds no secrets and drops the repository token first.

The unattended inspector posts a PASS, FAIL or INCOMPLETE comment. It never approves, merges or awards points; the owner lands PRs with `/inspect-pr`. The Claude review is off by default. To use it, run `vibejam init --claude-review` and store your token as the command explains.

## Limits in this version

- Participants need write access and push branches to the jam repo. Fork-based jams with untrusted contributors are not supported yet.
- Godot is the only engine adapter.
- The live leaderboard image is served from a branch of the jam repo, so it shows in the README only for public repos.
- The template ships no game: the main scene lists what the slices registered. The owner builds or describes the game first.

## Development

```bash
pip install -e ".[dev]"
pytest
```

Tests that run the real engine are skipped unless Godot is installed (`vibejam provision`) or `VIBEJAM_GODOT` points to a Godot binary.

MIT licensed.
