# Changelog

## 0.2.0

Renamed from VibeJam-Core to Jamwich: the package and command are `jamwich`, a jam's settings file is
`jamwich.toml`, Godot installs go in `~/.jamwich`, and the environment variables start with `JAMWICH_`.

Starters: a new jam now begins as a working top-down survivors arena that slices extend with heroes, weapons
(including custom ones), relics, enemies and bosses, and whose events they can listen to. `jamwich new
--starter blank` gives the old empty project. The registry can load a game's own content before the slices.

`jamwich ui`: a guided page that creates a whole jam, from the settings to the GitHub repo and invitations,
with an optional first build by an AI agent (Claude Code, Codex, Gemini CLI or a custom command).
`scripts/build_app.py` packages it as one runnable file.

Jams are no longer tied to one AI agent: the inspector skill lives in `.agents/skills/`, `GEMINI.md` joins `CLAUDE.md`
in pointing to `AGENTS.md`, and files that steer agents are always owner-only, also in existing jams.

Android playtesting: `jamwich android doctor/build/install/run` builds a jam as a debug Android app and puts it
on a plugged-in phone or emulator, and `jamwich play --device phone` shows the phone layout on a desktop. New
jams carry what this needs: an `[android]` section that `export_presets.cfg` is generated from, mobile project
settings, slice discovery that works inside an exported app, and a small kit in `core/mobile/` (touch stick and
buttons that press input actions, a safe-area container) that the arena starter uses and the ladder tests.
Everything is local; nothing is built or published on GitHub.

Joining a jam: `jamwich join` checks a participant's computer, installs the engine and names their folder (launcher
`setup` runs it), `jamwich slice new` starts a slice with its own ids, and `jamwich submit` checks, pushes and opens
the PR. Jams carry an `add-slice` skill that takes any AI agent through those steps. The host's message to friends
includes a ready prompt for each person and names the GitHub CLI; `jamwich invite` prints it too, and can commit and
push the roster.

Launcher fix: `sh launcher.sh` stopped at once with "Not a directory" on Mac and Linux. Jams made before this keep
their old launchers; copy `launcher.sh` and `launcher.bat` from a new jam to get the fix and the `join` step.

Install fix: new jams pin this release. The v0.1.0 tag they pinned before holds the package under its old name,
so `jamwich` could not be installed from it. In a jam that has the old pin, change it in both `jamwich.toml` and
`requirements-jam.txt`.

## 0.1.0

First version. The jam machinery was extracted from the BozyJam project and generalized: config-driven
gates, points board and leaderboard, unattended inspector, `/inspect-pr` skill, a Godot adapter with its
own engine provisioning and verification ladder, a generic slice contract, and the `vibejam` onboarding CLI.

Everything runs locally by default (`vibejam check`, `vibejam inspect`, `vibejam leaderboard --publish`).
The GitHub Actions workflows are an opt-in (`vibejam init --actions`).

The jam README and `BOARD.md` carry a scoring guide generated from the `[points]` settings.
