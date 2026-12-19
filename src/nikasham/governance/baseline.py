"""Ready-made governance rule sets: basic, standard, strict."""
from __future__ import annotations

from typing import List

from ..rules.base import Rule
from . import rules as g


def baseline(level: str = "standard") -> List[Rule]:
    """basic: owner + description. standard: + classification, retention, column docs, naming.
    strict: + steward, domain, lineage, contract, 90% column docs."""
    if level not in ("basic", "standard", "strict"):
        raise ValueError("level must be basic, standard or strict")
    out: List[Rule] = [g.RequireMetadata(fields=["owner", "description"], name="Owner and description declared", severity="high")]
    if level in ("standard", "strict"):
        out += [g.PiiClassified(name="Personal-data columns are classified"),
                g.RetentionDefined(name="Retention period declared"),
                g.ColumnDescriptions(min_ratio=0.9 if level == "strict" else 0.5, name="Columns are documented"),
                g.NamingConvention(name="Column naming convention")]
    if level == "strict":
        out += [g.RequireMetadata(fields=["steward", "domain", "classification", "source_system"], name="Stewardship and domain declared"),
                g.LineageDeclared(name="Upstream lineage declared"), g.ContractMatch(name="Data contract matches")]
    return out
