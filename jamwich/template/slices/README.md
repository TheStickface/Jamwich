# Slices (`@@SLICES@@/`)

Each @@NOUN@@ (and their AI agent) builds inside an isolated folder:

```text
@@SLICES@@/<handle>/<idea>/slice.gd
```

Your handle is listed next to your GitHub login under `[participants]` in `jamwich.toml`. `jamwich slice new <idea>` creates this folder from the reference slice.

Rules for conflict-free parallel PRs:
- Keep all code, scenes and assets for your idea inside your own slice folder.
- Extend `JamSlice` in `slice.gd`. `JamRegistry` discovers it at startup, so never edit `core/` to add your feature.
- Leave `starter/hello/` in place: it is the reference slice, and the smoke test depends on it.
- When it is ready, commit and run `jamwich submit --idea "..."`, which checks the branch and opens the PR.

Balance limits and PR rules: [main README](../README.md) and [AGENTS.md](../AGENTS.md).
