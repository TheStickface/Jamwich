"""Balance budget: every numeric field a slice registers must sit inside the owner's caps.

The input is the registry dump, {kind: {id: fields}}. Nested tables are flattened to dotted names,
so `stat_modifiers = {damage = 2}` is checked as `stat_modifiers.damage`.
"""

from __future__ import annotations

from typing import Any

from .config import Config

IGNORED_FIELDS = ("author", "slice_id")


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def flatten(fields: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in fields.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, name + "."))
        else:
            out[name] = value
    return out


def product(fields: dict[str, Any], names: list[str]) -> float:
    total = 1.0
    for name in names:
        total *= float(fields[name])
    return total


def check_content(content: dict[str, dict[str, dict[str, Any]]], cfg: Config) -> list[str]:
    fails: list[str] = []
    for kind, defs in content.items():
        budget = cfg.balance_kinds.get(kind)
        if budget is None:
            if cfg.balance_strict and defs:
                fails.append(f"kind '{kind}' has no budget in [balance.kinds] (the owner must add one)")
            continue
        for def_id, raw in defs.items():
            owner = f"{kind} '{def_id}'"
            fields = flatten(raw)
            for name, value in fields.items():
                if name in IGNORED_FIELDS:
                    continue
                rng = budget.get(name)
                if rng is None:
                    if cfg.balance_strict and is_number(value):
                        fails.append(f"{owner}: numeric field '{name}' has no budget entry (the owner must add one)")
                elif not is_number(value):
                    fails.append(f"{owner}: {name} is not a number ({value!r})")
                elif value < rng["min"] or value > rng["max"]:
                    fails.append(f"{owner}: {name}={value} outside budget [{rng['min']}, {rng['max']}]")
            for ratio in (r for r in cfg.ratios if r.kind == kind):
                try:
                    value = product(fields, ratio.num) / max(product(fields, ratio.den), 1e-9)
                except (KeyError, TypeError, ValueError):
                    continue
                if value > ratio.max:
                    fails.append(f"{owner}: {ratio.label} {value:.2f} exceeds cap {ratio.max:g}")
    return fails
