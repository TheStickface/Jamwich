# Jamwich

`jamwich` is a Python package (CLI `jamwich`, Python 3.11+, no runtime dependencies, MIT) for running a vibecode game jam with friends. A host (the owner) creates a jam repo from the packaged template and invites participants; each participant and their AI agent add isolated "slices" to one shared game through parallel pull requests. The package supplies the PR gates, verification ladder, balance budget, points board and leaderboard, the owner-run `/inspect-pr` skill and the onboarding commands.

This repository is the tooling, not a jam. `jamwich/template/` is what a jam is made from, and `jamwich/starters/<name>/` is a game laid over it.

## Setup and tests

```bash
pip install -e ".[dev]"
pytest
```

- Tests in `tests/test_ladder_godot.py` run the real engine. They are skipped unless Godot was installed with `jamwich provision` or `JAMWICH_GODOT` points to a Godot binary. A pass with skips has not exercised the GDScript.
- The arena starter has its own GDScript tests (`tests/arena_test.gd` in a jam); they run as part of that jam's ladder, from `tests/test_ladder_godot.py`.
- `jamwich provision` needs a jam (a `jamwich.toml` in or above the current folder). Create a scratch one with `jamwich new <folder>`, outside this repo.
- The `jam` fixture in `tests/conftest.py` scaffolds a jam in a temporary git repo, with `host` as owner and `pal` as participant. Use it for anything that needs config or git history.

## Map

| Path | Owns |
| --- | --- |
| `jamwich/cli.py` | Argument parser and entry point; `check`, `play` (and `--device`), `editor`, `provision`, `scope` |
| `jamwich/config.py` | The `jamwich.toml` schema, validation and in-place `set_value` edits |
| `jamwich/gates.py` | Deterministic PR gates (roster, paths, code patterns, launchers, deps label, open PR limit) |
| `jamwich/ladder.py` | The verification steps: scope lint, adapter engine checks, registry dump, balance |
| `jamwich/balance.py` | Numeric caps and ratio caps on what slices register |
| `jamwich/scope.py` | Line caps and forbidden cross-domain path references |
| `jamwich/inspect_pr.py` | `jamwich inspect`: local PR checking, commit statuses, "Jam check" comments |
| `jamwich/ci.py` | Glue for the Actions inspector, the merge-worktree ladder, verdict rendering |
| `jamwich/board.py` | Points, `board/points.json`, `BOARD.md` |
| `jamwich/leaderboard.py` | Leaderboard SVG, published to a `leaderboard` branch |
| `jamwich/scaffold.py` | Creating a jam from the template and re-rendering generated files |
| `jamwich/join.py`, `jamwich/slices.py`, `jamwich/submit.py` | The participant's commands: `join`, `slice new` (renaming is in `adapters/godot/slice_copy.py`), `submit` |
| `jamwich/invites.py` | The message and agent prompt a host sends to friends, shared by the setup page and `invite` |
| `jamwich/setup_repo.py` | `new`, `init`, `invite`, `render`, `doctor`; GitHub repo setup |
| `jamwich/wizard.py` | Creating a whole jam from one set of `Options`: validation, resumable steps (`Job`), the first build by an AI agent |
| `jamwich/agents.py` | The AI agents that can do the first build: how each is found, installed and run unattended |
| `jamwich/ui.py`, `jamwich/ui.html` | `jamwich ui`: the localhost server and its one page |
| `scripts/build_app.py` | Packages the CLI and UI as one file with PyInstaller |
| `jamwich/android.py` | `jamwich android`: finding the JDK and Android SDK, adb devices, build/install/run, the `play --device` screen shapes |
| `jamwich/util.py` | Glob matching and git/gh subprocess helpers |
| `jamwich/adapters/base.py` | The `EngineAdapter` protocol and `get_adapter` |
| `jamwich/adapters/godot/` | Godot provisioning, headless runner, project check, parse gate, patterns, Android export (`export.py`) |
| `jamwich/template/` | Files of a new jam, including the slice contract, registry autoload, the mobile kit (`core/mobile/`), tests, skill and workflows |
| `jamwich/starters/arena/` | The default starter: a survivors arena (`core/`, art, an example slice, a test), its balance caps (`_config.toml`) and its README section (`_readme.md`) |

## Invariants

- **A PR cannot change the rules it is judged by.** `jamwich inspect` and the workflows take config and tooling from the main checkout, and `ladder --root <tree>` uses the config of the checkout it is run from, not of the tree under test. `jamwich check` is different: it is the participant's own pre-push run and reads their working checkout.
- **PR content is data until the ladder.** Gates read PRs through git objects and never execute them. Running the ladder on a PR is what executes its code, and it happens only after the gates pass.
- **The ladder does run some scripts from the tree under test** (`tests/smoke_test.gd`, `tests/dump_registry.gd`, `tests/*_test.gd`). The template protects existing test files from changes; keep it that way.
- **Untrusted text stays inert** in posted output: indented code blocks, `ci.clean()`, random `GITHUB_OUTPUT` delimiters, control characters stripped from the SVG.
- **Nothing automatic approves, merges or awards points.** Landing is the owner's job through `/inspect-pr`.
- **`submit` opens a PR and stops there.** It pushes only after the check passes, never force-pushes, and never labels, approves or merges.
- **Local first.** Everything works without CI. Actions are opt-in (`[automation] actions`); `scaffold.render` writes the workflows only when it is on and removes them when it is off.
- **The setup page is local and private.** `jamwich ui` binds to 127.0.0.1 and checks the token and `Host` on every request, because it can create repos and run programs. Paths it opens come from the job, never from the request.
- **The first build cannot change the rules.** An agent may be able to run commands, so git history and `wizard.HANDS_OFF` files are restored and new files in `wizard.RULE_DIRS` removed, other `jamwich.toml` settings must be unchanged, and only a build that passes the ladder is committed.
- **Packaged app.** With PyInstaller there is no `python -m jamwich`; start the tool again through `util.self_command()`. A new data file needs an entry in both `pyproject.toml` and `scripts/build_app.py`.
- **No favourite agent.** Shared rules go in `AGENTS.md` and `.agents/skills/`; the `.claude` skill, `CLAUDE.md` and `GEMINI.md` in the template only point there. `config.AGENT_FILES` are always protected. The automatic review in Actions is the one Claude-only part.
- **Android is for playtesting, and local.** `jamwich android` makes a debug build of the working checkout on the builder's own computer; nothing builds or publishes on GitHub, and Jamwich itself is not an Android app. `export_presets.cfg` is generated from `[android]` (written only while `enabled` is on, like the workflows) and owner-only. A jam without the section has no Android build.
- **Touch goes through input actions.** The kit in `core/mobile/` presses InputMap actions, so game code never branches on the device. `JamMobile` reads `--jam-touch` and `--jam-safe-area=` after `--`; the Godot adapter's `play_args` writes them. They may change how the game is shown and controlled, never how it plays.
- **Godot reports a failed export with exit code 0.** `export.export` judges by the output file and the log. The export can also restart adb, so `run` waits for the device to come back before installing.
- **Engine boundary.** Engine-specific behavior belongs behind `EngineAdapter`; gates and ladder reach it through `get_adapter`.
- **Template naming.** `dot-x` in the template becomes `.x` in a jam. `@@NAME@@` placeholders are filled from `scaffold.values()` (`jamwich.toml` has its own dict in `scaffold.create`); an unknown one raises `KeyError`. Template and starter files are read as UTF-8 text, except `scaffold.BINARY_SUFFIXES`, which are copied byte for byte (add a new binary type there and in `.gitattributes`).
- **Starters.** `create` defaults to `blank`; `jamwich new` and the wizard default to `arena`. The choice is stored as `[jam] starter`, because `render` and `init` must pick the same README text. A starter file replaces the template file at the same path, and only `scaffold.GENERATED` and the README are ever re-rendered. The shared registry loads `core/content/base_content.gd` when a game has one; it must keep working when there is none.
- **Generated vs. game files.** Only `scaffold.GENERATED` (plus `README.md` on request, or by `init` without `--keep-readme`) is rewritten after creation. Game files are never re-rendered, so template changes to them do not reach existing jams that way.
- **Comment headings are an interface.** `board.FAIL_HEADING` is `## Jam Inspector: FAIL`; an owner comment starting with it costs the clean landing bonus. It must match `ci.HEADING` (`## Jam Inspector`) and the template `inspect-pr` skill. `inspect_pr.HEADING` is `## Jam check` and must never count against anyone.
- **Other string contracts.** `JAM_REGISTRY_DUMP` (dump script and Godot adapter), `JAMWICH_PARSE_OK` (`parse_gate.gd` and adapter), the smoke marker (config and smoke test), `LADDER OK` / `LADDER FAIL` (parsed by `ci.merge_ladder`), and the `gates` commit status (required by branch protection in `setup_repo.py`).

## Conventions

- Standard library only at runtime; `pytest` is the only dev dependency (`pyinstaller`, in the `app` extra, only builds the app).
- Type hints throughout, `from __future__ import annotations`, a module docstring saying what the module does.
- A command module exposes `add_parser(sub)` (`setup_repo` has `add_parsers`) and sets `fn=`. Handlers are `fn(cfg, args) -> int`; a parser with `no_config=True` gets `fn(args)`.
- `ConfigError` and `RuntimeError` become a `jamwich:` message with exit code 2; user-facing stops elsewhere raise `SystemExit`.
- Files written into a jam use LF, except `.bat` (CRLF).
- External effects go through `git` and `gh` subprocesses; `init` and `invite` support `--dry-run`.
- The version is in both `pyproject.toml` and `jamwich/__init__.py`. The install source in `jamwich/__init__.py` pins the `v<version>` tag, so a release needs that tag. Record changes in `CHANGELOG.md`.

## Known limits and open work

- Fork-based contribution is not supported: config rejects any `[contrib] mode` other than `branches`, and the gates fail cross-repository PRs.
- The Android build needs a JDK and the Android SDK that Jamwich does not install, and has only been run on Windows with an emulator. There is no iOS or web build, and no release (signed, store-ready) build.
- Godot is the only adapter. Some core code still assumes it: `doctor` imports the Godot provisioner directly, `scaffold.set_project_name` edits `project.godot`, and the template is a Godot project.
- The leaderboard image lives on a branch of the jam repo, so it shows in the README only for public repos.
- Branch protection on a private repo needs a paid GitHub plan.
- Jam repos install the tooling from this repository rather than a package index, so participants need read access to it while it is private.
- The `blank` starter has no game; the main scene lists what slices registered. `arena` is the only game starter.
- Godot writes `.uid` files next to scripts on first import; the template and starters do not ship them.
- This repository has no CI workflows of its own; run `pytest` locally.
