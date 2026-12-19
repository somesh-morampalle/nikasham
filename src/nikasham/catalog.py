"""A browsable list of every built-in rule."""
from __future__ import annotations

import pandas as pd

from .rules.base import REGISTRY


def catalog() -> pd.DataFrame:
    """One row per built-in rule: type, domain, pillar, default severity and what it checks."""
    rows = []
    for t, c in sorted(REGISTRY.items()):
        doc = (c.__doc__ or "").strip().splitlines()
        rows.append({"rule": t, "domain": c.domain, "pillar": c.pillar, "default_severity": c.default_severity,
                     "description": doc[0] if doc else ""})
    return pd.DataFrame(rows).sort_values(["domain", "pillar", "rule"]).reset_index(drop=True)
