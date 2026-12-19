"""pandera: turn a DataFrameSchema into Nikasham rules."""
from __future__ import annotations

from typing import List

from .. import rules as R
from ..suite import Suite

_T = {"int": "int", "float": "float", "str": "str", "string": "str", "bool": "bool", "datetime": "datetime", "object": None}


def _kind(dtype) -> str | None:
    s = str(dtype).lower()
    for k, v in (("int", "int"), ("float", "float"), ("datetime", "datetime"), ("bool", "bool"), ("str", "str"), ("object", None)):
        if k in s: return v
    return None


def from_pandera(schema, name: str = "pandera_schema") -> Suite:
    """Supports nullable, unique, dtype and the checks in_range, isin, str_matches, greater_than(_or_equal_to), less_than(_or_equal_to)."""
    rules: List = []
    for col, c in schema.columns.items():
        if not getattr(c, "nullable", False): rules.append(R.not_null(col))
        if getattr(c, "unique", False): rules.append(R.unique(col))
        k = _kind(getattr(c, "dtype", None))
        if k: rules.append(R.dtype(col, dtype=k))
        for chk in getattr(c, "checks", []) or []:
            st = getattr(chk, "statistics", None) or {}; n = getattr(chk, "name", "")
            if n == "in_range": rules.append(R.between(col, min=st.get("min_value"), max=st.get("max_value")))
            elif n == "isin": rules.append(R.in_set(col, values=list(st.get("allowed_values", []))))
            elif n == "str_matches": rules.append(R.regex(col, pattern=str(st.get("pattern", "")).replace("re.compile('", "").rstrip("')") if not isinstance(st.get("pattern"), str) else st["pattern"]))
            elif n == "greater_than_or_equal_to": rules.append(R.between(col, min=st.get("min_value")))
            elif n == "less_than_or_equal_to": rules.append(R.between(col, max=st.get("max_value")))
            elif n == "greater_than": rules.append(R.expression(expr=f"`{col}` > {st.get('min_value')!r}", column=col, name=f"{col} > {st.get('min_value')}"))
            elif n == "less_than": rules.append(R.expression(expr=f"`{col}` < {st.get('max_value')!r}", column=col, name=f"{col} < {st.get('max_value')}"))
    return Suite(name, rules, governance=None)
