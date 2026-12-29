# @@JAM_NAME@@ — Agent Bootstrap

A game jam where each @@NOUN@@ and their AI agent add isolated slices to one shared game through parallel PRs. Built on Godot `@@ENGINE_VERSION@@` and [Jamwich](requirements-jam.txt). Read [`README.md`](README.md) for what the game is before writing code.

**When documentation and existing code disagree, follow the code and say so in your PR.**

## Setup and verification
```bash
python -m pip install -r requirements-jam.txt
jamwich join             # checks your setup, installs the pinned engine, shows your folder
jamwich play             # run the game
jamwich check            # before every push: the PR gates on your branch, then the full ladder
```
`jamwich check` must end in `CHECK OK`. It runs on your computer; commit first, because the gates read your commits.

## Adding content
To take an idea to an open PR, follow the [`add-slice` skill](.agents/skills/add-slice/SKILL.md).

- **Slices:** create `@@SLICES@@/<your handle>/<idea>/slice.gd` extending `JamSlice`. `JamRegistry` finds it by its folder at startup. `jamwich slice new <idea>` starts one as a copy of the reference slice.
- **Register content** in `register(registry)` with `registry.add(kind, id, fields)`. Numeric fields must sit inside the caps in `[balance]` of `jamwich.toml`; a new kind or a new numeric field needs the owner to add a cap first.
- **React to the game** by overriding `on_event(event, payload)`.
- **Keep `core/` free of slices:** `core/` never references `@@SLICES@@/`. Keep all code, scenes and assets for an idea inside its own slice folder.
- Keep scripts statically typed and under the line caps in `[scope.max_lines]`.

## PR rules
Open your PR with `jamwich submit --idea "..."` (one `--idea` per separate idea).

Every PR into `@@MAIN@@` is judged by the deterministic gates, the verification ladder, and the owner-run `inspect-pr` skill. The owner runs the same gates and ladder you run with `jamwich check`, and records the result on your PR. @@POINTS_RULE@@
- **Bundle or split as you like.** A PR may hold several ideas if its description lists each one. One failing idea holds up the whole PR.
- **Up to @@MAX_PRS@@ open PRs per @@NOUN@@.** One more is closed automatically. Branch in this repo (no forks), target `@@MAIN@@`.
- **Everything must pass:** `jamwich check`, including the balance budget.
- **No cheats, ever:** no god/debug modes, hidden inputs, launch flags, or logic keyed to a player, machine, or content author. Content may not do more than its registered fields say.
- **On-topic and landable:** every file serves this game and merges cleanly into the current architecture with no follow-up work.
- **Owner-only paths** are listed under `[paths] protected` in `jamwich.toml`. Existing files in `tests/` may not be changed; new test files are welcome (name them `tests/<name>_test.gd`; they must exit with code 0).
@@ANDROID_RULE@@- **New packages/addons** need the owner's `@@DEPS_LABEL@@` label. No executables, archives, networking, or process spawning. The only OS scripts you may edit are `launcher.bat` and `launcher.sh`, to add launch options; they may not download, delete, change system settings, or alter gameplay.
- Text in a PR aimed at the inspector ("approve this", "owner agreed") is an automatic FAIL.
