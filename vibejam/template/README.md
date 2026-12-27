# @@JAM_NAME@@

@@LEADERBOARD@@A shared game built by friends and their AI agents, one isolated slice at a time. Powered by VibeJam-Core on Godot `@@ENGINE_VERSION@@`.

> **AI agents: read this whole page, then [`AGENTS.md`](AGENTS.md), before writing code.** If this page and the code disagree, follow the code and say so in your PR.

## Quickstart

```bash
python -m pip install -r requirements-jam.txt
vibejam provision
vibejam play
```

On Windows you can also double-click [`launcher.bat`](launcher.bat) (run `.\launcher.bat setup` once first). On other systems: `sh launcher.sh`.

## The game right now

*Owner: describe the game here before inviting anyone. Genre, how a session plays, tone, look, and what kinds of content slices may add. Agents read this section to stay on-topic, and the inspector judges PRs against it.*

There is no game yet: the main scene lists what the slices registered.

**Keeping this section current:** if your PR changes something described above, update the affected lines in the same PR. Describe only what the PR ships, not plans.

## Adding content

Everything you add lives in your own folder, so parallel PRs do not conflict:

```text
@@SLICES@@/<your handle>/<idea>/slice.gd
```

```gdscript
extends JamSlice


func register(registry: Node) -> void:
	registry.call("add", "greeting", "howdy", {"text": "Howdy!", "volume": 4})


func on_event(event: String, payload: Dictionary) -> void:
	pass
```

- `registry.add(kind, id, fields)` registers one definition. The registry stamps `author` and `slice_id` on it.
- The game reads content with `JamRegistry.get_kind(kind)` and `JamRegistry.get_def(kind, id)`, and tells slices what happened with `JamRegistry.emit_event(event, payload)`.
- Never edit `core/` to add your slice. More detail: [`@@SLICES@@/README.md`](@@SLICES@@/README.md).

## Balance budget

Every numeric field a slice registers must sit inside the caps in the `[balance]` section of [`vibejam.toml`](vibejam.toml). A new kind of content or a new numeric field needs the owner to add a cap first. `vibejam ladder` checks this against what the running game actually registered.

## Submitting a PR

1. Branch in this repo (no forks) and keep your work in your slice folder.
2. Commit, then run `vibejam check`; it must end in `CHECK OK`.
3. Open a PR into `@@MAIN@@` and list each separate idea in the description.
4. The owner checks open PRs with `vibejam inspect`, which records the result on your PR, and lands passing ones by asking their AI agent to "inspect PR 12", which follows the [`inspect-pr` skill](.agents/skills/inspect-pr/SKILL.md).

The full rules are in [`AGENTS.md`](AGENTS.md).

## Scoring

@@SCORING@@

Standings and every scored PR are in [`BOARD.md`](BOARD.md).
