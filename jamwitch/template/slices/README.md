# Slices (`@@SLICES@@/`)

Each @@NOUN@@ (and their AI agent) builds inside an isolated folder:

```text
@@SLICES@@/<handle>/<idea>/slice.gd
```

Your handle is listed next to your GitHub login under `[participants]` in `jamwitch.toml`.

Rules for conflict-free parallel PRs:
- Keep all code, scenes and assets for your idea inside your own slice folder.
- Extend `JamSlice` in `slice.gd`. `JamRegistry` discovers it at startup, so never edit `core/` to add your feature.
- Leave `starter/hello/` in place: it is the reference slice, and the smoke test depends on it.
- Before opening a PR, commit and run `jamwitch check`.

Balance limits and PR rules: [main README](../README.md) and [AGENTS.md](../AGENTS.md).
