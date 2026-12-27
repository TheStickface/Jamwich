# Changelog

## Unreleased

Renamed from VibeJam-Core to JamWitch: the package and command are `jamwitch`, a jam's settings file is
`jamwitch.toml`, Godot installs go in `~/.jamwitch`, and the environment variables start with `JAMWITCH_`.

Starters: a new jam now begins as a working top-down survivors arena that slices extend with heroes, weapons
(including custom ones), relics, enemies and bosses, and whose events they can listen to. `jamwitch new
--starter blank` gives the old empty project. The registry can load a game's own content before the slices.

`jamwitch ui`: a guided page that creates a whole jam, from the settings to the GitHub repo and invitations,
with an optional first build by Claude Code. `scripts/build_app.py` packages it as one runnable file.

## 0.1.0

First version. The jam machinery was extracted from the BozyJam project and generalized: config-driven
gates, points board and leaderboard, unattended inspector, `/inspect-pr` skill, a Godot adapter with its
own engine provisioning and verification ladder, a generic slice contract, and the `vibejam` onboarding CLI.

Everything runs locally by default (`vibejam check`, `vibejam inspect`, `vibejam leaderboard --publish`).
The GitHub Actions workflows are an opt-in (`vibejam init --actions`).

The jam README and `BOARD.md` carry a scoring guide generated from the `[points]` settings.
