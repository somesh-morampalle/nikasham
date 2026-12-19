from __future__ import annotations

import re

from ..rules.base import Rule, register

D = "governance"


@register
class RequireMetadata(Rule):
    """Asset-level metadata fields must be filled in: fields=['owner', 'description', ...]."""
    type, domain, pillar, default_severity = "require_metadata", D, "Ownership & documentation", "medium"
    def evaluate(self, ctx):
        fields = self.params["fields"]; miss = [f for f in fields if not getattr(ctx.meta, f, None)]
        return self._result(not miss, len(fields), len(miss), "all present" if not miss else "missing: " + ", ".join(miss), missing=miss)


@register
class ColumnDescriptions(Rule):
    """At least min_ratio of columns must have a description (default 0.8)."""
    type, domain, pillar, default_severity = "column_descriptions", D, "Ownership & documentation", "medium"
    def evaluate(self, ctx):
        cols = list(ctx.df.columns); have = [c for c in cols if ctx.meta.column(c).description]
        ratio = len(have) / max(len(cols), 1); need = self.params.get("min_ratio", 0.8)
        return self._result(ratio >= need, len(cols), len(cols) - len(have), f"{len(have)} of {len(cols)} columns documented ({ratio:.0%}, need {need:.0%})",
                            pass_rate=ratio, undocumented=[c for c in cols if c not in have])


@register
class PiiClassified(Rule):
    """Every detected personal-data column must carry a classification, tag or pii flag in metadata."""
    type, domain, pillar, default_severity = "pii_classified", D, "Classification", "high"
    def evaluate(self, ctx):
        det = [d for d in ctx.detections if d.confidence >= 0.5]
        bad = []
        for d in det:
            cm = ctx.meta.column(d.column)
            if not (cm.classification or cm.tags or cm.pii): bad.append(d)
        return self._result(not bad, len(det), len(bad),
                            "no personal data detected" if not det else ("classified: all " + str(len(det)) if not bad else "unclassified: " + ", ".join(d.column for d in bad[:8])),
                            columns=[d.column for d in bad])


@register
class NamingConvention(Rule):
    """Column names must match a pattern (default: lower snake_case)."""
    type, domain, pillar, default_severity = "naming_convention", D, "Standards", "low"
    def evaluate(self, ctx):
        pat = re.compile(self.params.get("pattern", r"^[a-z][a-z0-9_]*$")); bad = [c for c in ctx.df.columns if not pat.match(str(c))]
        n = len(ctx.df.columns)
        return self._result(not bad, n, len(bad), "all names follow the convention" if not bad else "off-convention: " + ", ".join(map(str, bad[:8])), columns=bad)


@register
class RetentionDefined(Rule):
    """The table must say how long data is kept (retention_days), optionally within max_days."""
    type, domain, pillar, default_severity = "retention_defined", D, "Retention", "medium"
    def evaluate(self, ctx):
        d, mx = ctx.meta.retention_days, self.params.get("max_days")
        if d is None: return self._result(False, 1, 1, "no retention period declared", pass_rate=0.0)
        if mx and d > mx: return self._result(False, 1, 1, f"{d} days is above the {mx}-day limit", pass_rate=0.0)
        return self._result(True, 1, 0, f"retention: {d} days")


@register
class ContractMatch(Rule):
    """The dataset must match the contract in metadata (contract: {columns: {id: int, ...}})."""
    type, domain, pillar, default_severity = "contract_match", D, "Contract", "high"
    def evaluate(self, ctx):
        from ..rules.quality import SchemaMatch
        cols = (ctx.meta.contract or {}).get("columns")
        if not cols: return self._result(False, 1, 1, "no contract declared in metadata", pass_rate=0.0)
        r = SchemaMatch(columns=cols, strict=bool(self.params.get("strict"))).evaluate(ctx)
        r.rule_id, r.name, r.domain, r.pillar, r.severity = self.rule_id, self.name, D, self.pillar, self.severity
        return r


@register
class LineageDeclared(Rule):
    """The table must declare at least one upstream source in its metadata."""
    type, domain, pillar, default_severity = "lineage_declared", D, "Lineage", "low"
    def evaluate(self, ctx):
        n = len(ctx.meta.upstream); return self._result(n > 0, 1, 0 if n else 1, f"{n} upstream source(s) declared" if n else "no upstream lineage declared")
