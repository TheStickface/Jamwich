# Changelog

## Unreleased

`vibejam ui`: a guided page that creates a whole jam, from the settings to the GitHub repo and invitations,
with an optional first build by Claude Code. `scripts/build_app.py` packages it as one runnable file.

## 0.1.0

First version. The jam machinery was extracted from the BozyJam project and generalized: config-driven
gates, points board and leaderboard, unattended inspector, `/inspect-pr` skill, a Godot adapter with its
own engine provisioning and verification ladder, a generic slice contract, and the `vibejam` onboarding CLI.

Everything runs locally by default (`vibejam check`, `vibejam inspect`, `vibejam leaderboard --publish`).
The GitHub Actions workflows are an opt-in (`vibejam init --actions`).

The jam README and `BOARD.md` carry a scoring guide generated from the `[points]` settings.
