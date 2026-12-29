"""`jamwich slice new`: start a slice from the jam's reference slice.

The new slice is a copy of the richest slice in the starter's folder, with its content ids made unique
to the new folder. Its numbers come along, so it is inside the jam's balance caps from the start.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from .adapters.base import EngineAdapter, get_adapter
from .config import Config
from .scope import project_files
from .setup_repo import gh_text

SKIP_SUFFIXES = (".uid", ".import")  # the engine writes these again for the copy


def idea_name(idea: str) -> str:
    """`idea` as a snake_case folder name."""
    name = re.sub(r"[^a-z0-9]+", "_", idea.strip().lower()).strip("_")
    if not name or "/" in idea or "\\" in idea or idea.strip().startswith("."):
        raise SystemExit(f'"{idea}" is not a usable idea name. Use a short name such as ice_cream_cannon.')
    return name


def read_slice(adapter: EngineAdapter, folder: Path) -> tuple[dict[str, str], dict[str, bytes]]:
    """A slice folder as (code and scenes as text, everything else as bytes), keyed by relative path."""
    texts: dict[str, str] = {}
    others: dict[str, bytes] = {}
    for rel in project_files(folder, []):
        if rel.endswith(SKIP_SUFFIXES):
            continue
        if rel.endswith(adapter.code_suffixes):
            texts[rel] = (folder / rel).read_text(encoding="utf-8")
        else:
            others[rel] = (folder / rel).read_bytes()
    return texts, others


def reference_slice(cfg: Config, adapter: EngineAdapter) -> Path:
    """The starter slice that registers the most content; the first by name when that is a tie."""
    base = cfg.root / cfg.slices_dir / cfg.starter_handle
    found = sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    counts = {p: len(adapter.content_ids(read_slice(adapter, p)[0])) for p in found}
    best = max(found, key=lambda p: counts[p], default=None)
    if best is None or not counts[best]:
        raise SystemExit(f"No reference slice to copy: nothing in {cfg.slices_dir}/{cfg.starter_handle}/ "
                         "registers content.")
    return best


def cmd_new(cfg: Config, args: argparse.Namespace) -> int:
    idea = idea_name(args.idea)
    author = args.author or gh_text("api", "user", "--jq", ".login")
    if not author:
        raise SystemExit("Pass --author with your GitHub login, or log in with `gh auth login`.")
    handle = cfg.handle_of(author)
    if not handle:
        raise SystemExit(f"@{author} is not on the roster ([participants] in jamwich.toml). "
                         f"Ask @{cfg.owner} to run: jamwich invite {author}")
    target = cfg.root / cfg.slices_dir / handle / idea
    rel = target.relative_to(cfg.root).as_posix()
    if target.exists():
        raise SystemExit(f"{rel} already exists. Pick another idea name, or edit that slice.")

    adapter = get_adapter(cfg.engine)
    source = reference_slice(cfg, adapter)
    texts, others = read_slice(adapter, source)
    old = source.relative_to(cfg.root).as_posix()
    texts = {name: text.replace(f"{old}/", f"{rel}/") for name, text in texts.items()}
    texts = adapter.rename_slice(cfg.root, texts, f"{handle}_{idea}")

    for name, data in [*((n, t.encode("utf-8")) for n, t in texts.items()), *others.items()]:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(data)

    print(f"Created from {old}:")
    for name in sorted([*texts, *others]):
        print(f"  {rel}/{name}")
    print("The names and numbers are placeholders copied from the reference slice: change them to your idea.")
    return 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("slice", help="start a new slice in your folder")
    ssub = parser.add_subparsers(dest="slice_cmd", required=True)
    new = ssub.add_parser("new", help="copy the reference slice under a new name")
    new.add_argument("idea")
    new.add_argument("--author", default="", help="your GitHub login (default: the gh login)")
    new.set_defaults(fn=cmd_new)
