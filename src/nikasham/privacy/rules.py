"""Privacy rules: policy-pack checks plus simple 'pii_protected' / 'no_pii' rules."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
from pandas.api import types as pdt

from ..rules.base import Rule, register
from .regions import to_area, to_country

PROTECTED = ("masked", "hashed", "encrypted", "tokenized", "removed", "anonymised", "anonymized")
IDENTIFYING = ["direct_identifier", "contact", "government_id", "financial", "online_identifier"]


def _protection(ctx, d) -> str | None:
    p = ctx.meta.column(d.column).protection or d.protection
    return None if p in (None, "none") else p


def _scope(ctx, categories) -> List:
    return [d for d in ctx.detections if d.category in categories and d.confidence >= 0.5]


@register
class PiiProtected(Rule):
    """Personal data columns must be masked / hashed / encrypted / tokenized (declared in metadata or detected in the values)."""
    type, domain, pillar, default_severity = "pii_protected", "privacy", "Protection", "high"
    def evaluate(self, ctx):
        cats = self.params.get("categories") or IDENTIFYING; ok_set = set(self.params.get("accepted") or PROTECTED)
        cols = _scope(ctx, cats); bad = [d for d in cols if _protection(ctx, d) not in ok_set]
        msg = ("no personal data in scope" if not cols else f"{len(bad)} of {len(cols)} personal-data columns unprotected: " + ", ".join(d.column for d in bad[:8])
               if bad else f"all {len(cols)} personal-data columns protected")
        return self._result(not bad, len(cols), len(bad), msg, columns=[d.column for d in bad])


@register
class NoPii(Rule):
    """The dataset must hold no personal data (e.g. an open or analytics zone)."""
    type, domain, pillar, default_severity = "no_pii", "privacy", "Minimisation", "high"
    def evaluate(self, ctx):
        cols = [d for d in ctx.detections if d.confidence >= 0.5 and _protection(ctx, d) not in PROTECTED]
        return self._result(not cols, max(len(ctx.df.columns), 1), len(cols),
                            "no personal data found" if not cols else "personal data in: " + ", ".join(d.column for d in cols[:8]),
                            columns=[d.column for d in cols])


@register
class PolicyCheck(Rule):
    """One check from a policy pack (created for you by nikasham.run)."""
    type, domain = "policy_check", "privacy"

    def __init__(self, pack, spec: Dict[str, Any]):
        self.pack, self.spec = pack, spec
        super().__init__(None, severity=spec.get("severity", "high"), name=f"{pack.short} · {spec['title']}")
        self.pillar = spec.get("pillar") or {"protect": "Protection", "special": "Special categories", "require_metadata": "Accountability",
                                             "transfer": "Cross-border", "minors": "Children", "retention": "Retention"}[spec["type"]]
        self.rule_id = f"{pack.id}.{spec['id']}"

    def to_dict(self): return {"policy_check": {"pack": self.pack.id, "check": self.spec["id"]}}

    def evaluate(self, ctx):
        r = getattr(self, "_" + self.spec["type"])(ctx)
        r.policy, r.reference = self.pack.id, self.spec.get("reference") or self.pack.reference
        return r

    # ---- check types ----
    def _protect(self, ctx):
        cols = _scope(ctx, self.spec["categories"]); ok = set(self.spec.get("accepted") or PROTECTED)
        bad = [d for d in cols if _protection(ctx, d) not in ok]
        msg = ("no personal data in scope" if not cols else (f"unprotected: " + ", ".join(f"{d.column} ({d.entity})" for d in bad[:8]) if bad
                                                              else f"all {len(cols)} columns protected"))
        return self._result(not bad, len(cols), len(bad), msg, columns=[d.column for d in bad], entities=[d.entity for d in bad])

    def _special(self, ctx):
        cols = _scope(ctx, self.spec["categories"])
        if not cols: return self._result(True, 0, 0, "no special-category data found")
        issues, bad = [], [d for d in cols if _protection(ctx, d) not in PROTECTED]
        need = self.spec.get("requires", "lawful_basis")
        if not getattr(ctx.meta, need, None): issues.append(f"'{need}' (explicit basis) not declared")
        if bad: issues.append("unprotected: " + ", ".join(d.column for d in bad[:6]))
        failed = len(bad) + (0 if getattr(ctx.meta, need, None) else 1)
        return self._result(not issues, len(cols) + 1, failed,
                            "; ".join(issues) if issues else f"{len(cols)} special-category column(s) protected with {need} declared",
                            columns=[d.column for d in cols])

    def _require_metadata(self, ctx):
        fields = self.spec["fields"]; missing = [f for f in fields if not getattr(ctx.meta, f, None)]
        return self._result(not missing, len(fields), len(missing), "all required metadata present" if not missing else "missing: " + ", ".join(missing), missing=missing)

    def _retention(self, ctx):
        d, mx = ctx.meta.retention_days, self.spec.get("max_days")
        if d is None: return self._result(False, 1, 1, "retention period not defined", pass_rate=0.0)
        if mx and d > mx: return self._result(False, 1, 1, f"retention {d} days exceeds the {mx}-day limit", pass_rate=0.0)
        return self._result(True, 1, 0, f"retention defined: {d} days")

    def _transfer(self, ctx):
        spec = self.spec
        if not ctx.storage_region:
            return self._result(False, 1, 1, "storage region not declared, so the cross-border position cannot be shown", pass_rate=0.0)
        area, country = to_area(ctx.storage_region), to_country(ctx.storage_region)
        if area is None: return self._result(False, 1, 1, f"cannot map storage region '{ctx.storage_region}' to a country", pass_rate=0.0)
        allowed = {a.upper() for a in spec.get("allowed", [])}
        if area.upper() in allowed or (country or "").upper() in allowed:
            return self._result(True, 1, 0, f"stored in {ctx.storage_region} ({area}): permitted destination")
        safeguards = getattr(ctx.meta, "transfer_safeguards", None)
        cond = {k.upper(): v for k, v in (spec.get("conditional") or {}).items()}
        note = cond.get(area.upper()) or cond.get((country or "").upper()) or spec.get("conditional_default")
        if note and safeguards:
            return self._result(True, 1, 0, f"stored in {ctx.storage_region} ({area}) with declared safeguards: {', '.join(map(str, safeguards)) if isinstance(safeguards, list) else safeguards}")
        if note: return self._result(False, 1, 1, f"stored in {ctx.storage_region} ({area}): allowed only with safeguards. {note} Declare them as metadata 'transfer_safeguards'.", pass_rate=0.0)
        return self._result(False, 1, 1, f"stored in {ctx.storage_region} ({area}): not a permitted destination under this pack", pass_rate=0.0)

    def _minors(self, ctx):
        limit = self.spec["age_below"]; ages = None
        for d in ctx.detections:
            if d.entity == "AGE" and d.column in ctx.df.columns:
                ages = pd.to_numeric(ctx.df[d.column], errors="coerce"); break
            if d.entity == "DATE_OF_BIRTH" and d.column in ctx.df.columns:
                dob = pd.to_datetime(ctx.df[d.column], errors="coerce")
                ages = (pd.Timestamp(ctx.now) - dob).dt.days / 365.25; break
        if ages is None: return self._result(True, 0, 0, "no age or date-of-birth column to check")
        n = int((ages < limit).sum()); consent = getattr(ctx.meta, "parental_consent", None)
        if n and not consent:
            return self._result(False, int(ages.notna().sum()), n, f"{n:,} subject(s) under {limit} and 'parental_consent' is not declared", minors=n)
        return self._result(True, int(ages.notna().sum()), 0, f"{n:,} subject(s) under {limit}" + (" with parental consent declared" if n else ""), minors=n)
