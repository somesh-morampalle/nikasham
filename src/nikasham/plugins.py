"""Plugins: add rules, use cases and policy packs without changing nikasham.

A package declares entry points in its pyproject.toml:

    [project.entry-points."nikasham.rules"]
    my_rules = "my_pkg.rules"            # a module; importing it registers its rules with @nk.rules.register

    [project.entry-points."nikasham.use_cases"]
    claims = "my_pkg.cases:claims"       # a UseCase, or a function returning one or a list of them

Or in code: nk.register_use_case(nk.UseCase(...)). A plugin that fails to load is skipped with a warning; it never stops a run.
"""
from __future__ import annotations

import warnings
from importlib import metadata
from typing import List

_loaded = False


def _entry_points(group: str):
    eps = metadata.entry_points()
    return list(eps.select(group=group)) if hasattr(eps, "select") else list(eps.get(group, []))


def load_plugins(force: bool = False) -> List[str]:
    """Load installed plugins once. Returns the names that loaded."""
    global _loaded
    if _loaded and not force: return []
    _loaded = True
    from . import usecases
    ok: List[str] = []
    for group in ("nikasham.rules", "nikasham.use_cases"):
        try: eps = _entry_points(group)
        except Exception as e:
            warnings.warn(f"could not list nikasham plugins: {e}"); continue
        for ep in eps:
            try:
                obj = ep.load()
                if group == "nikasham.use_cases":
                    obj = obj() if callable(obj) and not isinstance(obj, usecases.UseCase) else obj
                    for u in (obj if isinstance(obj, (list, tuple)) else [obj]): usecases.register_use_case(u)
                ok.append(f"{group}:{ep.name}")
            except Exception as e:
                warnings.warn(f"nikasham plugin {ep.name!r} ({group}) failed to load and was skipped: {type(e).__name__}: {e}")
    return ok
