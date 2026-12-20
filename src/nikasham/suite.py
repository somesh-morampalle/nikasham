"""Suite: a named list of rules (build in code or load from YAML) and the run() function."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Union

import yaml

from .context import Context
from .dataset import Dataset
from .meta import load_meta
from .model import Result
from .rules.base import REGISTRY, Rule


class Suite:
    def __init__(self, name: str = "suite", rules: Optional[Iterable[Rule]] = None, policies: Optional[Sequence] = None,
                 governance: Optional[str] = "standard"):
        self.name, self.rules = name, list(rules or [])
        self.policies, self.governance = list(policies or []), governance

    def add(self, *rules: Rule) -> "Suite":
        self.rules.extend(rules); return self

    # ---- YAML ----
    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "governance": self.governance, "policies": [getattr(p, "id", p) for p in self.policies],
                "rules": [r.to_dict() for r in self.rules if r.type != "custom"]}

    def to_yaml(self, path: Optional[str] = None) -> str:
        text = yaml.safe_dump(self.to_dict(), sort_keys=False, width=100, allow_unicode=True)
        if path: Path(path).write_text(text)
        return text

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Suite":
        rules = []
        for item in d.get("rules", []):
            (typ, body), = item.items()
            if typ not in REGISTRY: raise ValueError(f"unknown rule type {typ!r}")
            body = dict(body or {}); col = body.pop("column", None)
            rules.append(REGISTRY[typ](col, **body))
        return cls(d.get("name", "suite"), rules, d.get("policies", []), d.get("governance", "standard"))

    @classmethod
    def from_yaml(cls, src: Union[str, Path]) -> "Suite":
        text = str(src)
        if "\n" not in text and len(text) < 1024:          # a path, not YAML text
            p = Path(text)
            if p.exists(): text = p.read_text()
        return cls.from_dict(yaml.safe_load(text))

    def __repr__(self): return f"Suite({self.name!r}, rules={len(self.rules)}, policies={self.policies}, governance={self.governance!r})"


def run(data, suite: Optional[Suite] = None, *, metadata=None, regions: Optional[List[str]] = None,
        policies: Optional[Sequence] = None, storage_region: Optional[str] = None, governance: Optional[str] = "__suite__",
        references: Optional[Dict[str, Any]] = None, detector=None, now: Optional[dt.datetime] = None, name: Optional[str] = None,
        live: Optional[bool] = None, pace: float = 0.03):
    """Run quality rules, governance checks and privacy policies on a dataset and return a Report.

    data: DataFrame or Dataset.  regions: where data subjects live, e.g. ["EU", "IN"] (picks the policy packs).
    policies: explicit pack ids, e.g. ["gdpr", "dpdp"].  storage_region: where the data is stored ("IN", "eastus", "eu-west-1").
    governance: "basic" | "standard" | "strict" | None (default: the suite's setting, else "standard").
    live: show a moving progress view with a running trust score. None = automatic (on in a terminal or Jupyter, off in CI and pipes).
    pace: seconds to pause between checks so the movement is visible (never more than 1.5 s in total). Use live=False for none.
    """
    from .privacy.packs import load_pack, packs_for_regions
    from .privacy.rules import PolicyCheck
    from .governance.baseline import baseline
    from .report.report import Report

    ds = data if isinstance(data, Dataset) else Dataset(data, name or "dataset", metadata)
    if metadata is not None and isinstance(data, Dataset): ds.meta = load_meta(metadata)
    if name: ds.name = name
    for k, v in (references or {}).items(): ds.add_reference(k, v)
    suite = suite or Suite(ds.name)
    gov = suite.governance if governance == "__suite__" else governance
    regions = list(regions or ds.meta.subject_regions or [])

    packs, seen = [], set()
    for p in list(suite.policies) + list(policies or []) :
        pk = load_pack(p)
        if pk.id not in seen: packs.append(pk); seen.add(pk.id)
    for pk in packs_for_regions(regions):
        if pk.id not in seen: packs.append(pk); seen.add(pk.id)

    ctx = Context(ds.df, ds.meta, regions, storage_region, ds.references, detector, now)
    rules: List[Rule] = list(suite.rules) + (baseline(gov) if gov else [])
    for pk in packs: rules += [PolicyCheck(pk, c) for c in pk.checks]

    return Report(ds, evaluate(rules, ctx, ds.name, live, pace), ctx, packs, suite)


def evaluate(rules: List[Rule], ctx: Context, name: str = "dataset", live: Optional[bool] = None, pace: float = 0.03) -> List[Result]:
    """Evaluate rules one by one with the live view. A broken rule becomes a failed check, never an exception."""
    from . import live as _live
    view = _live.start(live, name, len(rules), pace)
    counts: Dict[str, int] = {}
    results: List[Result] = []
    for r in rules:
        base = r.rule_id; counts[base] = counts.get(base, 0) + 1
        try:
            res = r.evaluate(ctx)
        except Exception as e:  # a broken rule must not hide the others
            res = r._result(False, 1, 1, f"rule error: {type(e).__name__}: {e}", pass_rate=0.0, error=str(e))
        if counts[base] > 1: res.rule_id = f"{base}#{counts[base]}"
        results.append(res)
        if view:
            try: view.push(r, res)
            except Exception:                         # a display problem must never fail the run
                try: view.finish()
                except Exception: pass
                view = None
    if view: view.finish()
    return results
