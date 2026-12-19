"""Masking and protection helpers: redact, partial, hash, tokenize, generalize, drop."""
from __future__ import annotations

import hashlib
import hmac
import re
from typing import Dict, Iterable, Optional

import pandas as pd
from pandas.api import types as pdt

STRATEGIES = ("redact", "partial", "hash", "tokenize", "generalize", "null", "drop")


def _partial(v: str) -> str:
    v = str(v)
    if "@" in v:
        u, d = v.split("@", 1); return (u[:1] + "***") + "@" + d
    digits = re.sub(r"\D", "", v)
    if len(digits) >= 8:
        keep = digits[-4:]; return re.sub(r"\d", "*", v[:-4]) + keep if v[-4:].isdigit() else "*" * (len(v) - 4) + v[-4:]
    return v[:1] + "*" * max(len(v) - 1, 2)


def protect_series(s: pd.Series, strategy: str, salt: str = "", entity: Optional[str] = None) -> pd.Series:
    if strategy == "null": return pd.Series([None] * len(s), index=s.index, dtype="object")
    if strategy == "generalize":
        if entity in ("DATE_OF_BIRTH",) or pdt.is_datetime64_any_dtype(s):
            return pd.to_datetime(s, errors="coerce").dt.year.astype("Int64").astype("string")
        if entity == "AGE" or pdt.is_numeric_dtype(s):
            n = pd.to_numeric(s, errors="coerce"); lo = (n // 10 * 10).astype("Int64")
            return (lo.astype("string") + "-" + (lo + 9).astype("string"))
        if entity == "POSTAL_CODE": return s.astype("string").str[:3] + "***"
        return s.astype("string").str[:1] + "***"
    f = {"redact": lambda v: "[REDACTED]",
         "partial": _partial,
         "hash": lambda v: hashlib.sha256((salt + str(v)).encode()).hexdigest(),
         "tokenize": lambda v: "tok_" + hmac.new(salt.encode() or b"nikasham", str(v).encode(), hashlib.sha256).hexdigest()[:16]}[strategy]
    return s.map(lambda v: f(v) if pd.notna(v) else v)


_DEFAULT = {"EMAIL": "partial", "PHONE": "partial", "CREDIT_CARD": "partial", "PERSON_NAME": "tokenize",
            "DATE_OF_BIRTH": "generalize", "AGE": "generalize", "POSTAL_CODE": "generalize"}


def mask(df: pd.DataFrame, columns: Optional[Dict[str, str] | Iterable[str]] = None, *, strategy: str = "hash",
         salt: str = "", detections=None, min_confidence: float = 0.5) -> pd.DataFrame:
    """Return a protected copy. ``columns`` is a {column: strategy} dict, a list (uses ``strategy``),
    or None to protect every detected personal-data column with a sensible default per entity.
    Use a secret ``salt`` for hash / tokenize so values cannot be guessed."""
    out = df.copy()
    ents = {d.column: d.entity for d in (detections or [])}
    if columns is None:
        if detections is None:
            from .detect import scan
            detections = scan(df); ents = {d.column: d.entity for d in detections}
        plan = {d.column: _DEFAULT.get(d.entity, "hash") for d in detections if d.confidence >= min_confidence}
    elif isinstance(columns, dict): plan = dict(columns)
    else: plan = {c: strategy for c in columns}
    for c, strat in plan.items():
        if strat not in STRATEGIES: raise ValueError(f"unknown strategy {strat!r}; choose from {STRATEGIES}")
        if strat == "drop": out = out.drop(columns=[c]); continue
        out[c] = protect_series(out[c], strat, salt, ents.get(c))
    return out


def protect(df: pd.DataFrame, **kw) -> pd.DataFrame:
    """Alias of :func:`mask` that protects every detected personal-data column."""
    return mask(df, None, **kw)
