"""Great Expectations: import an expectation suite as Nikasham rules, or export rules as a GX suite (JSON)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

from .. import rules as R
from ..suite import Suite


def _mostly(kw): return float(kw.get("mostly", 1.0))

_IMPORT = {
    "expect_column_values_to_not_be_null": lambda c, k: R.not_null(c, mostly=_mostly(k)),
    "expect_column_values_to_be_unique": lambda c, k: R.unique(c, mostly=_mostly(k)),
    "expect_column_values_to_be_between": lambda c, k: R.between(c, min=k.get("min_value"), max=k.get("max_value"), mostly=_mostly(k)),
    "expect_column_values_to_be_in_set": lambda c, k: R.in_set(c, values=k["value_set"], mostly=_mostly(k)),
    "expect_column_values_to_match_regex": lambda c, k: R.regex(c, pattern=k["regex"], mostly=_mostly(k)),
    "expect_column_value_lengths_to_be_between": lambda c, k: R.length_between(c, min=k.get("min_value"), max=k.get("max_value"), mostly=_mostly(k)),
    "expect_column_to_exist": lambda c, k: R.required_columns(columns=[c]),
    "expect_column_pair_values_a_to_be_greater_than_b": lambda c, k: R.column_compare(k["column_A"], other=k["column_B"], op=">=" if k.get("or_equal") else ">", mostly=_mostly(k)),
    "expect_column_mean_to_be_between": lambda c, k: R.mean_between(c, min=k.get("min_value"), max=k.get("max_value")),
    "expect_table_row_count_to_be_between": lambda c, k: R.row_count_between(min=k.get("min_value"), max=k.get("max_value")),
    "expect_compound_columns_to_be_unique": lambda c, k: R.unique(columns=k["column_list"], mostly=_mostly(k)),
}


def from_gx_suite(suite: Union[str, Path, Dict[str, Any]], name: str = None) -> Tuple[Suite, List[str]]:
    """Read a GX expectation suite (dict or JSON file). Returns (Suite, skipped_expectation_types)."""
    d = json.loads(Path(suite).read_text()) if isinstance(suite, (str, Path)) else suite
    rules, skipped = [], []
    for e in d.get("expectations", []):
        et = e.get("expectation_type") or e.get("type"); kw = e.get("kwargs", {}); col = kw.get("column")
        f = _IMPORT.get(et)
        if f is None: skipped.append(et); continue
        rules.append(f(col, kw))
    return Suite(name or d.get("name") or d.get("expectation_suite_name") or "gx_suite", rules, governance=None), skipped


def to_gx_suite(suite: Suite) -> Dict[str, Any]:
    """Export the rules GX can express as an expectation-suite dict (others are listed under 'unsupported')."""
    ex, unsupported = [], []
    for r in suite.rules:
        p, m, c = r.params, ({"mostly": r.mostly} if r.mostly < 1 else {}), r.column
        if r.type == "not_null": ex.append(("expect_column_values_to_not_be_null", {"column": c, **m}))
        elif r.type == "unique" and not p.get("columns"): ex.append(("expect_column_values_to_be_unique", {"column": c, **m}))
        elif r.type == "between": ex.append(("expect_column_values_to_be_between", {"column": c, "min_value": p.get("min"), "max_value": p.get("max"), **m}))
        elif r.type == "in_set": ex.append(("expect_column_values_to_be_in_set", {"column": c, "value_set": list(p["values"]), **m}))
        elif r.type == "regex": ex.append(("expect_column_values_to_match_regex", {"column": c, "regex": p["pattern"], **m}))
        elif r.type == "length_between": ex.append(("expect_column_value_lengths_to_be_between", {"column": c, "min_value": p.get("min"), "max_value": p.get("max"), **m}))
        elif r.type == "row_count_between": ex.append(("expect_table_row_count_to_be_between", {"min_value": p.get("min"), "max_value": p.get("max")}))
        elif r.type == "mean_between": ex.append(("expect_column_mean_to_be_between", {"column": c, "min_value": p.get("min"), "max_value": p.get("max")}))
        else: unsupported.append(r.rule_id)
    return {"expectation_suite_name": suite.name, "expectations": [{"expectation_type": t, "kwargs": k, "meta": {"exported_by": "nikasham"}} for t, k in ex],
            "meta": {"unsupported": unsupported}}
