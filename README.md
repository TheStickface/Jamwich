# Jamwich

Run a vibecode game jam with friends. Everyone, with their AI agent, adds isolated **slices** to one shared game through parallel pull requests. Jamwich supplies the rules and the machinery that keep that fair and conflict-free:

- **A slice contract.** Each participant works in `slices/<handle>/<idea>/`. The game discovers slices by folder, so nobody edits shared code to add content.
- **Deterministic PR gates.** Owner-only paths, no executables or archives, no process spawning, networking or machine-identity calls, a per-person open PR limit, and approval for new packages.
- **A verification ladder.** Scope lint, project check, parse gate, smoke test, and a balance budget checked against what the running game actually registered.
- **Runs on your computer.** Nothing needs a CI service: participants run `jamwich check` before they push, and the owner runs `jamwich inspect` to check open PRs and record the result on GitHub. GitHub Actions workflows are an opt-in.
- **An AI inspector.** An `inspect-pr` skill the owner's own AI agent follows to review and land PRs, plus an optional read-only review in Actions.
- **Any AI agent.** Rules live in `AGENTS.md` and skills in `.agents/skills/`, which Codex, Gemini CLI, OpenCode and others read; Claude Code and Gemini CLI get small files that point there.
- **A points board and live leaderboard**, which can be switched off.

Godot 4 is the first supported engine. The jam machinery is engine-neutral; engine checks live in an adapter.

## Start a jam

### With the app

Start `Jamwich` (one file, no Python needed to open it), or run `jamwich ui` if you have the command installed. It opens a guided page in your browser that:

1. checks for Git, the GitHub CLI, Python and AI agents, installs what is missing where it can (winget on Windows, Homebrew on macOS), and logs you in to GitHub;
2. takes the jam's name, a description of the game, the starter it begins with, your friends' GitHub logins, and the settings for points, limits and checks;
3. creates the jam: files, Godot, first commit, GitHub repo, pull request rules and invitations.

You can have an AI agent build the first version from your description: it reshapes the arena starter, or writes a small base game in a blank project. Use Claude Code, Codex, Gemini CLI, or any other through its own command. Its changes to the jam's rules and git history are undone, and the result is committed only if it passes the ladder in Godot. The three built-in agents are started in a mode that limits them: Claude Code and Gemini CLI can edit files but not run commands, and Codex runs in its workspace sandbox without network access. An agent you start with your own command has whatever permissions that command gives it. If a step fails, fix the cause and retry from that step.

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
pip install "jamwich @ git+https://github.com/TheStickface/Jamwich@v0.2.0"
jamwich new my-jam --name "My Jam"
cd my-jam
git init -b main
gh repo create my-jam --private --source . --push
jamwich init        # configures the jam and protects main
jamwich invite <friend's GitHub login>
```

`jamwich init --dry-run` shows every change first. Then describe your game in the jam's `README.md`, commit, and push. Participants read that page and `AGENTS.md`, and so do their agents.

## Join a jam

Participants do not need the app or the setup page. The host's message has everything:

1. Accept the GitHub invitation, install Git, Python 3.11+ and the GitHub CLI, and log in with `gh auth login`.
2. Clone the jam and run `.\launcher.bat setup` (Mac or Linux: `sh launcher.sh setup`). It installs the tools and runs `jamwich join`.
3. Paste the prompt from the message into any AI agent, with your idea. The jam's `add-slice` skill takes it from there to a pull request, and asks you to play the result first.

## Commands

| Command | What it does |
| --- | --- |
| `jamwich ui` | Create a jam step by step in the browser |
| `jamwich new <folder> [--starter arena\|blank]` | Create a jam from the template |
| `jamwich init` | Write `jamwich.toml`, regenerate the docs and workflows, and set up the GitHub repo |
| `jamwich invite <login> [--push]` | Add a participant to the roster, invite them to the repo and print the message to send them; `--push` also commits the roster and pushes main, with any other unpushed commits on it |
| `jamwich join` | For participants: check this computer, install the engine and show your folder |
| `jamwich slice new <idea>` | For participants: start a slice in your folder as a copy of the reference slice, with its own ids |
| `jamwich doctor` | Report what is still missing from the setup |
| `jamwich provision` | Install the pinned engine build, checked against its published SHA-512 |
| `jamwich play [--device phone]`, `jamwich editor` | Run the game (optionally in a phone-shaped window with touch controls), or open it in the engine's editor |
| `jamwich android doctor/build/install/run` | Build the game as an Android app and put it on a plugged-in phone or emulator |
| `jamwich check` | For participants, before pushing: the PR gates on your branch, then the ladder |
| `jamwich submit --idea TEXT` | For participants: run `check`, push your branch and open its PR (repeat `--idea` for each idea) |
| `jamwich inspect --all [--ladder]` | For the owner: check open PRs, set the `gates` status and comment on failures |
| `jamwich ladder [--root PATH]` | Run every verification step; ends in `LADDER OK` or `LADDER FAIL` |
| `jamwich gates diff --base A --head B --author LOGIN` | Run the PR gates on two local refs |
| `jamwich gates pr --pr N` | Run the PR gates on a GitHub PR |
| `jamwich board award/render/audit` | Award points for a merged PR and rebuild `BOARD.md` |
| `jamwich leaderboard --publish` | Draw the leaderboard image and push it to the `leaderboard` branch |
| `jamwich render` | Rewrite the generated files after editing `jamwich.toml` |

## Playtesting on Android

A new jam can be tried on a phone from the first day. Nothing here runs on GitHub, and the app is a debug build for testers, not a store release.

- `jamwich play --device phone` (or `tablet`, `fold`, `phone-portrait`) runs the game on your computer in a window of that shape, with the touch controls on and the mouse as your finger.
- `jamwich android run` builds the app from your checkout, installs it on the phone or emulator that `adb` sees, and starts it. `build` only makes `build/android/<name>.apk`; `install` puts the last build on a device.
- `jamwich android doctor` lists what the computer still needs. Jamwich downloads the engine's Android export templates itself (once, about 1.3 GB, checked against the published SHA-512, into the engine's own templates folder). A JDK 17 or newer and the Android SDK are yours to install; Android Studio brings both, and they are found through the engine's editor settings, `JAVA_HOME` and `ANDROID_HOME`, or Android Studio's usual folders.

What makes a jam ready for this:

- **Settings.** `[android]` in `jamwich.toml` holds the app id, the architectures and what to leave out of the app. `export_presets.cfg` is generated from it and owner-only. `enabled = false` followed by `jamwich render` removes it.
- **A mobile kit in the game**, in `core/mobile/`: `JamTouchControls` (a thumbstick and buttons that press ordinary input actions, so game code does not change), `JamSafeArea` (keeps HUD clear of notches) and `JamMobile` (is this a touch device, and where are the screen's unsafe edges). The arena starter uses all three; a game of your own adds a stick and buttons in a few lines. `tests/mobile_test.gd` checks the kit in the ladder.
- **Project settings**: landscape orientation, a 1280x720 stretched viewport and ETC2/ASTC texture import.
- **Slice discovery** that also works inside an exported app.

A jam made before this has none of it. To add it, copy `core/mobile/`, `tests/mobile_test.gd` and `_sorted_dirs` in `core/autoloads/jam_registry.gd` from a new jam, add the project settings and the `[android]` section, then run `jamwich render`.

## Starters

A new jam starts as one of these (`jamwich new --starter`, or "Start from" in the app):

- **`arena`** (default): a working top-down survivors game with heroes, weapons, relics, enemies, bosses and ten waves. Slices add to it, including custom weapons, and listen to its events. Art and sound are from the CC0 Ninja Adventure pack (about 3 MB).
- **`blank`**: no game. The main scene lists what the slices registered, for you to build on.

The choice is recorded as `[jam] starter` in `jamwich.toml`, so regenerated docs match it.

## How a jam repo is laid out

```text
jamwich.toml                  the jam: owner, roster, limits, protected paths, points, balance caps
AGENTS.md, README.md          rules and game description that people and agents read
core/                         the shared game; contracts/jam_slice.gd and autoloads/jam_registry.gd
slices/<handle>/<idea>/       one folder per idea; slice.gd extends JamSlice
tests/                        smoke_test.gd, dump_registry.gd, and any *_test.gd
.github/workflows/            only with Actions switched on: PR gates, unattended inspector, leaderboard
.agents/skills/inspect-pr/    the owner's landing procedure
```

A slice registers content by kind, and the owner caps every numeric field in `jamwich.toml`:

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

1. A participant commits and runs `jamwich check`: the gates on their branch, then the ladder. `jamwich submit` does the same, then pushes and opens the PR.
2. The owner runs `jamwich inspect --all` from an up-to-date main checkout. The gates read each PR as data, using the config and tooling from main, so a PR cannot change the rules it is judged by. The result is recorded as the `gates` commit status, which branch protection can require, and failures get a "Jam check" comment.
3. `jamwich inspect --all --ladder` also runs each passing PR's code through the ladder, in a throwaway merge worktree on the owner's computer. The gates block process spawning, networking and native extensions before any PR code runs, but read the diff of a PR you do not trust first.
4. The owner lands PRs by asking their AI agent to "inspect PR 12" (`/inspect-pr 12` in Claude Code, `$inspect-pr 12` in Codex), which awards points and republishes the leaderboard.

### Optional: GitHub Actions

`jamwich init --actions` adds three workflows that do steps 2 and 3 on every push, plus the leaderboard. They are free on public repos; private repos spend Actions minutes. The workflows use `pull_request_target`, so the workflow files, the config and the tooling always come from the main branch. The only job that runs PR code is the ladder, which holds no secrets and drops the repository token first. The unattended inspector posts a PASS, FAIL or INCOMPLETE comment and never approves, merges or awards points. `jamwich init --actions --claude-review` adds a read-only AI review to it, which runs on Claude only for now; store your token as the command explains.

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

Tests that run the real engine are skipped unless Godot is installed (`jamwich provision`) or `JAMWICH_GODOT` points to a Godot binary.

MIT licensed.
