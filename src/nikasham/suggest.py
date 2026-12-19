"""suggest_rules: look at a DataFrame and propose a starter Suite you can edit."""
from __future__ import annotations

import math
import re

import pandas as pd
from pandas.api import types as pdt

from . import rules as R
from .privacy.detect import scan
from .suite import Suite

_FORMATS = {"EMAIL": "email", "PHONE": "phone", "IP_ADDRESS": "ipv4"}


def suggest_rules(df: pd.DataFrame, name: str = "suggested", governance: str = "standard", policies=None) -> Suite:
    """Learn rules from the data. Review them: they describe how the data looks today, not how it should look."""
    rules, n = [], len(df)
    det = {d.column: d for d in scan(df)}
    for c in df.columns:
        s = df[c]; nulls = float(s.isna().mean()); nn = s.dropna()
        if n == 0 or nn.empty: continue
        if nulls == 0: rules.append(R.not_null(c, severity="high"))
        elif nulls <= 0.2: rules.append(R.not_null(c, mostly=math.floor((1 - nulls) * 100) / 100, name=f"Completeness · {c} (learned)"))
        d = det.get(c)
        if nn.is_unique and n >= 20 and (pdt.is_integer_dtype(s) or re.search(r"(^|_)(id|key|uuid|guid|ref|code|no|num|number)$", str(c).lower())): rules.append(R.unique(c, severity="high"))
        if d and d.entity in _FORMATS and d.match_ratio >= 0.6:
            rules.append(R.format(c, kind=_FORMATS[d.entity], mostly=max(0.5, math.floor(d.match_ratio * 100) / 100)))
        elif not pdt.is_numeric_dtype(s) and not pdt.is_datetime64_any_dtype(s) and nn.nunique() <= 10 and n / max(nn.nunique(), 1) >= 5:
            rules.append(R.in_set(c, values=sorted(map(str, nn.unique())), name=f"Validity · {c} in known values"))
        elif pdt.is_numeric_dtype(s) and not pdt.is_bool_dtype(s) and not (d and d.category == "government_id"):
            rules.append(R.between(c, min=float(nn.min()), max=float(nn.max()), name=f"Accuracy · {c} within observed range (learned)", severity="low"))
        elif pdt.is_datetime64_any_dtype(s):
            rules.append(R.no_future_dates(c))
    return Suite(name, rules, policies or [], governance)
