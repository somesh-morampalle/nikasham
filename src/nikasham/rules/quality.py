"""Data quality rules, grouped by the standard pillars."""
from __future__ import annotations

from typing import Callable, Optional

import numpy as np
import pandas as pd
from pandas.api import types as pdt

from ..model import parse_duration
from .base import Rule, RowRule, register

# ---------------------------------------------------------------- Completeness
@register
class NotNull(RowRule):
    """Value must be present."""
    type, pillar = "not_null", "Completeness"
    def check(self, df, ctx): return df[self.column].notna(), None

@register
class NotEmpty(RowRule):
    """Text must not be blank or whitespace-only."""
    type, pillar = "not_empty", "Completeness"
    def check(self, df, ctx):
        s = df[self.column]
        return s.astype("string").str.strip().ne(""), s.notna()

@register
class RowCountBetween(Rule):
    """The number of rows must lie between min and max."""
    type, pillar = "row_count_between", "Completeness"
    def evaluate(self, ctx):
        n = ctx.df.shape[0]; lo, hi = self.params.get("min"), self.params.get("max")
        ok = (lo is None or n >= lo) and (hi is None or n <= hi)
        return self._result(ok, 1, 0 if ok else 1, f"{n:,} rows (expected {lo if lo is not None else '0'}–{hi if hi is not None else '∞'})")

@register
class RequiredColumns(Rule):
    """The listed columns must all exist in the table."""
    type, pillar = "required_columns", "Completeness"
    def evaluate(self, ctx):
        cols = list(self.params["columns"]); miss = [c for c in cols if c not in ctx.df.columns]
        return self._result(not miss, len(cols), len(miss), "all required columns present" if not miss else f"missing: {', '.join(miss)}", missing=miss)

# ---------------------------------------------------------------- Uniqueness
@register
class Unique(RowRule):
    """Column (or combination of columns) must be unique. Use columns=[...] for a composite key."""
    type, pillar = "unique", "Uniqueness"
    def check(self, df, ctx):
        cols = self.params.get("columns") or [self.column]
        for c in cols:
            if c not in df.columns: raise KeyError(c)
        sub = df[cols]
        considered = sub.notna().all(axis=1)
        return ~sub.duplicated(keep=False), considered

@register
class NoDuplicateRows(RowRule):
    """No row may be an exact copy of an earlier row."""
    type, pillar = "no_duplicate_rows", "Uniqueness"
    def check(self, df, ctx): return ~df.duplicated(keep="first"), None

# ---------------------------------------------------------------- Validity
PATTERNS = {
    "email": r"^[\w.+'-]+@[\w-]+(\.[\w-]+)+$",
    "phone": r"^\+?\d[\d\s().-]{7,17}\d$",
    "url": r"^https?://[^\s/$.?#].[^\s]*$",
    "uuid": r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
    "ipv4": r"^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$",
    "iso_date": r"^\d{4}-\d{2}-\d{2}$",
    "zip_us": r"^\d{5}(-\d{4})?$",
    "pincode_in": r"^[1-9]\d{5}$",
    "postcode_uk": r"^[A-Za-z]{1,2}\d[A-Za-z\d]? ?\d[A-Za-z]{2}$",
}

@register
class Regex(RowRule):
    """Text must match a regular expression."""
    type, pillar = "regex", "Validity"
    def check(self, df, ctx):
        s = df[self.column]
        return s.astype("string").str.match(self.params["pattern"], na=False), s.notna()

@register
class Format(RowRule):
    """Text must look like a known format: email, phone, url, uuid, ipv4, iso_date, zip_us, pincode_in, postcode_uk."""
    type, pillar = "format", "Validity"
    def check(self, df, ctx):
        kind = self.params["kind"]
        if kind not in PATTERNS: raise ValueError(f"unknown format {kind!r}; choose from {sorted(PATTERNS)}")
        s = df[self.column]
        return s.astype("string").str.match(PATTERNS[kind], na=False), s.notna()

@register
class InSet(RowRule):
    """Values must come from an allowed list (values=[...])."""
    type, pillar = "in_set", "Validity"
    def check(self, df, ctx):
        s = df[self.column]; return s.isin(list(self.params["values"])), s.notna()

@register
class LengthBetween(RowRule):
    """Text length must lie between min and max characters."""
    type, pillar = "length_between", "Validity"
    def check(self, df, ctx):
        s = df[self.column]; n = s.astype("string").str.len()
        lo, hi = self.params.get("min"), self.params.get("max")
        ok = pd.Series(True, index=df.index)
        if lo is not None: ok &= n >= lo
        if hi is not None: ok &= n <= hi
        return ok, s.notna()

_DTYPES = {"int": pdt.is_integer_dtype, "float": pdt.is_float_dtype, "numeric": pdt.is_numeric_dtype,
           "str": pdt.is_string_dtype, "string": pdt.is_string_dtype, "bool": pdt.is_bool_dtype,
           "datetime": pdt.is_datetime64_any_dtype}

@register
class DType(Rule):
    """Column must have a given type: int, float, numeric, str, bool, datetime."""
    type, pillar = "dtype", "Validity"
    def evaluate(self, ctx):
        if self.column not in ctx.df.columns: return self._missing(self.column)
        want = self.params["dtype"]; fn = _DTYPES.get(want)
        if fn is None: raise ValueError(f"dtype must be one of {sorted(_DTYPES)}")
        ok = fn(ctx.df[self.column])
        return self._result(ok, 1, 0 if ok else 1, f"type is {ctx.df[self.column].dtype}" + ("" if ok else f", expected {want}"))

@register
class DateFormat(RowRule):
    """Text must parse as a date with the given strptime format, e.g. '%Y-%m-%d'."""
    type, pillar = "date_format", "Validity"
    def check(self, df, ctx):
        s = df[self.column]
        return pd.to_datetime(s.astype("string"), format=self.params["format"], errors="coerce").notna(), s.notna()

# ---------------------------------------------------------------- Accuracy
@register
class Between(RowRule):
    """Numbers (or dates) must lie between min and max (inclusive)."""
    type, pillar = "between", "Accuracy"
    def check(self, df, ctx):
        s = df[self.column]
        if not (pdt.is_numeric_dtype(s) or pdt.is_datetime64_any_dtype(s)): s = pd.to_numeric(s, errors="coerce")
        lo, hi = self.params.get("min"), self.params.get("max")
        ok = pd.Series(True, index=df.index)
        if lo is not None: ok &= s >= (pd.Timestamp(lo) if pdt.is_datetime64_any_dtype(s) else lo)
        if hi is not None: ok &= s <= (pd.Timestamp(hi) if pdt.is_datetime64_any_dtype(s) else hi)
        return ok, s.notna()

@register
class Outliers(RowRule):
    """Flag extreme values. method='iqr' (default k=1.5) or 'zscore' (default k=3)."""
    type, pillar = "outliers", "Accuracy"
    def check(self, df, ctx):
        s = pd.to_numeric(df[self.column], errors="coerce")
        if self.params.get("method", "iqr") == "zscore":
            k = self.params.get("k", 3.0); sd = s.std()
            ok = ((s - s.mean()).abs() <= k * sd) if sd else pd.Series(True, index=df.index)
        else:
            k = self.params.get("k", 1.5); q1, q3 = s.quantile(.25), s.quantile(.75); iqr = q3 - q1
            ok = (s >= q1 - k * iqr) & (s <= q3 + k * iqr)
        return ok, s.notna()

@register
class MatchesReference(RowRule):
    """Values must exist in reference data (a list, or a reference registered on the Dataset)."""
    type, pillar = "matches_reference", "Accuracy"
    def check(self, df, ctx):
        ref = self.params["reference"]
        if isinstance(ref, str):
            r = ctx.references[ref]; ref_vals = r[self.params.get("ref_column", self.column)] if isinstance(r, pd.DataFrame) else r
        else:
            ref_vals = pd.Series(list(ref))
        s = df[self.column]; return s.isin(set(ref_vals.dropna())), s.notna()

@register
class MeanBetween(Rule):
    """The average of a numeric column must lie between min and max."""
    type, pillar = "mean_between", "Accuracy"
    def evaluate(self, ctx):
        if self.column not in ctx.df.columns: return self._missing(self.column)
        m = pd.to_numeric(ctx.df[self.column], errors="coerce").mean()
        lo, hi = self.params.get("min", -np.inf), self.params.get("max", np.inf)
        ok = bool(lo <= m <= hi); return self._result(ok, 1, 0 if ok else 1, f"mean = {m:,.4g} (expected {lo}–{hi})")

# ---------------------------------------------------------------- Consistency
_OPS = {"<": "lt", "<=": "le", ">": "gt", ">=": "ge", "==": "eq", "!=": "ne"}

@register
class ColumnCompare(RowRule):
    """Compare two columns row by row: column <op> other, e.g. start_date <= end_date."""
    type, pillar = "column_compare", "Consistency"
    def check(self, df, ctx):
        other, op = self.params["other"], self.params.get("op", "<=")
        a, b = df[self.column], df[other]
        return getattr(a, _OPS[op])(b), a.notna() & b.notna()

@register
class ConditionalExpr(RowRule):
    """If <when> then <then> must hold. Both are pandas expressions, e.g. when="status == 'closed'", then="closed_at.notna()"."""
    type, pillar = "conditional", "Consistency"
    def check(self, df, ctx):
        return df.eval(self.params["then"], engine="python"), df.eval(self.params["when"], engine="python")

@register
class Expression(RowRule):
    """Any row-level pandas expression that must be true, e.g. 'quantity * unit_price == total'."""
    type, pillar = "expression", "Consistency"
    def check(self, df, ctx): return df.eval(self.params["expr"], engine="python"), None

@register
class ConsistentFormat(RowRule):
    """Text style must be uniform: case='lower'|'upper'|'title', strip=True (no stray spaces)."""
    type, pillar = "consistent_format", "Consistency"
    def check(self, df, ctx):
        s = df[self.column].astype("string"); ok = pd.Series(True, index=df.index)
        case = self.params.get("case")
        if case: ok &= s == getattr(s.str, case)()
        if self.params.get("strip", False): ok &= s == s.str.strip()
        return ok, df[self.column].notna()

@register
class SchemaMatch(Rule):
    """Columns and types must match a contract: columns={'id': 'int', 'email': 'str'}; strict=True forbids extras."""
    type, pillar = "schema_match", "Consistency"
    def evaluate(self, ctx):
        want = self.params["columns"]; df = ctx.df; problems = []
        for c, t in want.items():
            if c not in df.columns: problems.append(f"missing {c}")
            elif t and _DTYPES.get(t) and not _DTYPES[t](df[c]): problems.append(f"{c}: {df[c].dtype} is not {t}")
        if self.params.get("strict"):
            problems += [f"unexpected {c}" for c in df.columns if c not in want]
        return self._result(not problems, len(want), len(problems), "schema matches" if not problems else "; ".join(problems[:6]), problems=problems)

@register
class Custom(RowRule):
    """Your own Python function: fn(df) -> boolean Series (True = row is fine)."""
    type, pillar = "custom", "Validity"
    def __init__(self, fn: Optional[Callable] = None, *, column=None, **kw):
        super().__init__(column, **kw); self.fn = fn or kw.get("fn")
        if self._name is None: self._name = getattr(fn, "__name__", "custom rule")
        self.rule_id = f"custom({self._name})"
    def check(self, df, ctx): return pd.Series(self.fn(df), index=df.index), None

# ---------------------------------------------------------------- Timeliness
@register
class Freshness(Rule):
    """Newest value in a timestamp column must be recent: max_age='24h' / '7d'."""
    type, pillar = "freshness", "Timeliness"
    def evaluate(self, ctx):
        if self.column not in ctx.df.columns: return self._missing(self.column)
        s = pd.to_datetime(ctx.df[self.column], errors="coerce", utc=True).dt.tz_localize(None)
        if s.notna().sum() == 0: return self._result(False, 1, 1, "no valid timestamps", pass_rate=0.0)
        age = (pd.Timestamp(ctx.now) - s.max()).total_seconds(); limit = parse_duration(self.params["max_age"])
        ok = age <= limit
        return self._result(ok, 1, 0 if ok else 1, f"newest record is {age / 3600:,.1f}h old (limit {limit / 3600:,.1f}h)", age_hours=age / 3600)

@register
class NoFutureDates(RowRule):
    """Dates must not be later than today."""
    type, pillar = "no_future_dates", "Timeliness"
    def check(self, df, ctx):
        s = pd.to_datetime(df[self.column], errors="coerce", utc=True).dt.tz_localize(None)
        return s <= pd.Timestamp(ctx.now), s.notna()

# ---------------------------------------------------------------- Integrity
@register
class ForeignKey(RowRule):
    """Every value must exist in another table's key (a registered reference or a list)."""
    type, pillar = "foreign_key", "Integrity"
    def check(self, df, ctx):
        ref = self.params["reference"]
        if isinstance(ref, str):
            r = ctx.references[ref]; vals = r[self.params.get("ref_column", self.column)] if isinstance(r, pd.DataFrame) else r
        else: vals = pd.Series(list(ref))
        s = df[self.column]; return s.isin(set(vals.dropna())), s.notna()

@register
class PrimaryKey(RowRule):
    """Never null and unique."""
    type, pillar = "primary_key", "Integrity"
    def check(self, df, ctx):
        cols = self.params.get("columns") or [self.column]
        sub = df[cols]; return sub.notna().all(axis=1) & ~sub.duplicated(keep=False), None

# ---------------------------------------------------------------- Stability
def psi(expected: pd.Series, actual: pd.Series, bins: int = 10) -> float:
    """Population Stability Index. <0.1 stable, 0.1–0.25 moderate shift, >0.25 major shift."""
    e, a = expected.dropna(), actual.dropna()
    if e.empty or a.empty: return 0.0
    if pdt.is_numeric_dtype(e):
        edges = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
        if len(edges) < 3: edges = np.array([-np.inf, np.inf])
        edges[0], edges[-1] = -np.inf, np.inf
        ep = np.histogram(e, edges)[0] / len(e); ap = np.histogram(a, edges)[0] / len(a)
    else:
        cats = sorted(set(e.astype(str)) | set(a.astype(str)))
        ep = e.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).values
        ap = a.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).values
    ep, ap = np.clip(ep, 1e-6, None), np.clip(ap, 1e-6, None)
    return float(np.sum((ap - ep) * np.log(ap / ep)))

@register
class Drift(Rule):
    """Compare a column with a reference dataset. method='psi' (default, threshold 0.2) or 'ks' (p-value threshold 0.05)."""
    type, pillar = "drift", "Stability"
    def evaluate(self, ctx):
        if self.column not in ctx.df.columns: return self._missing(self.column)
        ref = self.params["reference"]
        r = ctx.references[ref] if isinstance(ref, str) else ref
        r = r[self.params.get("ref_column", self.column)] if isinstance(r, pd.DataFrame) else pd.Series(r)
        method = self.params.get("method", "psi")
        if method == "ks":
            from scipy.stats import ks_2samp
            stat, p = ks_2samp(pd.to_numeric(r, errors="coerce").dropna(), pd.to_numeric(ctx.df[self.column], errors="coerce").dropna())
            thr = self.params.get("threshold", 0.05); ok = p >= thr
            return self._result(ok, 1, 0 if ok else 1, f"KS statistic {stat:.3f}, p-value {p:.4f} (drift if p < {thr})", ks=stat, p_value=p)
        thr = self.params.get("threshold", 0.2); v = psi(r, ctx.df[self.column]); ok = v < thr
        return self._result(ok, 1, 0 if ok else 1, f"PSI = {v:.3f} (drift if ≥ {thr})", psi=v)
