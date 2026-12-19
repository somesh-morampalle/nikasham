"""Plain-English layer: turns failed checks into findings anyone can act on, and a short scorecard."""
from __future__ import annotations

from typing import Dict, List

import pandas as pd

_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

_PILLAR_MEANING = {
    "Completeness": "Required values are filled in",
    "Uniqueness": "No unwanted duplicates",
    "Validity": "Values look the way they should (formats, allowed values)",
    "Accuracy": "Numbers are in believable ranges",
    "Consistency": "Fields agree with each other",
    "Timeliness": "Data is recent and not dated in the future",
    "Integrity": "Keys link up",
    "Stability": "The data has not drifted from what is normal",
}

_POLICY_FIX = {
    "protect": "Mask the listed columns (nk.mask or nk.protect) or write down how they are protected in the table's metadata.",
    "special_categories": "Declare a lawful basis in metadata and protect the sensitive columns.",
    "accountability": "Fill in the missing details in metadata: owner, lawful basis, retention and subject key.",
    "retention": "Write down how long the data is kept (retention_days in metadata).",
    "transfer": "Declare where the data is stored (storage_region) and check that place is allowed for this data.",
    "children": "Declare parental consent in metadata, or remove records about children.",
}


def _base(r) -> str:
    import re
    return re.split(r"[#(]", r.rule_id)[0]


def _pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "0%"


def _quality(r) -> Dict[str, str]:
    base, col, n, f = _base(r), r.column or "the table", r.total, r.failed
    both = f"{f:,} of {n:,} rows ({_pct(f, n)})"
    table = {
        "not_null": (f"{col} has missing values", f"{both} are empty.", "Find out why values are missing at the source. If gaps are normal here, relax the rule with mostly=0.95."),
        "not_empty": (f"{col} has blank text", f"{both} are blank.", "Treat blanks as missing at load time, or fill them from another source."),
        "unique": (f"{col} has duplicates", f"{both} repeat a value that should be unique.", "Remove or merge the duplicate rows, or check the key is really unique at the source."),
        "no_duplicate_rows": ("There are duplicate rows", f"{both} are exact copies of another row.", "Drop duplicates when loading, and find which job writes the same row twice."),
        "format": (f"{col} has badly formatted values", f"{both} do not look like the expected format.", "Clean or reject these values at entry. Check the failing examples in the report."),
        "regex": (f"{col} does not match the expected pattern", f"{both} do not match.", "Fix the values at the source, or correct the pattern if it is too strict."),
        "in_set": (f"{col} has unexpected values", f"{both} are outside the allowed list.", "Map them to an allowed value, or add them to the list if they are legitimate."),
        "between": (f"{col} has values out of range", f"{both} fall outside the expected range.", "Check for unit mix-ups or entry errors. Widen the range if the data is right."),
        "outliers": (f"{col} has extreme values", f"{both} are far from the rest.", "Look at them one by one: they are either errors or the interesting cases."),
        "no_future_dates": (f"{col} has dates in the future", f"{both} are dated after today.", "Check time zones and entry errors on these rows."),
        "freshness": (f"{col} is out of date", r.message, "Check the pipeline that feeds this table, it may have stopped."),
        "dtype": (f"{col} has the wrong type", r.message, "Cast the column when loading, or find the rows that break the type."),
        "length_between": (f"{col} has values of the wrong length", f"{both} are too short or too long.", "Trim or reject these values at entry."),
        "date_format": (f"{col} has dates in the wrong format", f"{both} do not parse as dates.", "Convert to one date format when loading."),
        "expression": ("A row-level rule is broken", f"{both} break it. {r.message}", "Look at the failing rows in the report to see which fields disagree."),
        "drift": (f"{col} no longer looks like before", r.message, "Find what changed upstream: a new source, a new default, or a bug."),
        "required_columns": ("Columns are missing", r.message, "Add the missing columns or fix the load that drops them."),
        "row_count_between": ("The row count is unusual", r.message, "Check that the load finished and read the right source."),
    }
    t = table.get(base)
    if t: return {"title": t[0], "why": t[1], "fix": t[2]}
    return {"title": r.name, "why": r.message, "fix": "Open the failing examples in the report and fix them at the source."}


def _governance(r) -> Dict[str, str]:
    base = _base(r)
    fix = {
        "require_metadata": "Add the missing details (for example owner and description) to the table's metadata.",
        "pii_classified": "Mark each personal-data column with a classification such as confidential.",
        "retention_defined": "Write down how long this data is kept (retention_days).",
        "column_descriptions": "Add a one-line description to each column in the metadata.",
        "naming_convention": "Rename the columns to lower snake_case, or set the naming rule you use.",
        "lineage_declared": "List the upstream sources this table is built from.",
        "contract_match": "Compare the table with its data contract and fix the difference.",
    }.get(base, "Fill in the missing documentation in the table's metadata.")
    return {"title": r.name, "why": r.message, "fix": fix}


def _privacy(r) -> Dict[str, str]:
    suffix = _base(r).split(".")[-1]
    fix = _POLICY_FIX.get(suffix) or {
        "pii_protected": "Mask the personal-data columns or declare how they are protected.",
        "no_pii": "Remove the personal-data columns from this table.",
    }.get(suffix, "Review this requirement with your privacy team and update the metadata or the data.")
    title = r.name + (f" ({r.reference})" if r.reference else "")
    return {"title": title, "why": r.message, "fix": fix}


def finding(r) -> Dict[str, str]:
    d = {"quality": _quality, "governance": _governance, "privacy": _privacy}.get(r.domain, _quality)(r)
    return {"severity": r.severity, "area": r.domain, "column": r.column or "", "policy": r.policy or "", **d}


def findings(report, limit=None) -> List[Dict[str, str]]:
    bad = [r for r in report.results if not r.passed]
    bad.sort(key=lambda r: (_ORDER.get(r.severity, 9), -(r.failed / r.total if r.total else 0)))
    out = [finding(r) for r in bad]
    return out[:limit] if limit else out


def label(score: float) -> str:
    return "Healthy" if score >= 90 else "Mostly fine" if score >= 75 else "Needs attention" if score >= 50 else "At risk"


def status(score: float) -> str:
    return "Good" if score >= 90 else "Watch" if score >= 70 else "Poor"


def scorecard(report) -> pd.DataFrame:
    s = report.summary(); rows = []
    def add(metric, value, meaning, scored=True):
        rows.append({"metric": metric, "value": value, "status": status(value) if scored else "", "what it means": meaning})
    add("Trust score", s["score"], "One number for the whole table. 90 and above is good.")
    d = s["by_domain"]
    if "quality" in d: add("Quality", d["quality"], "Is the data correct and complete?")
    if "governance" in d: add("Governance", d["governance"], "Are owners, descriptions and retention written down?")
    if "privacy" in d: add("Privacy", d["privacy"], "Is personal data protected and are country rules met?")
    for k, v in s["by_pillar"].items(): add(f"  {k}", v, _PILLAR_MEANING.get(k, ""))
    for k, v in s["by_policy"].items():
        pk = next((p for p in report.packs if p.id == k), None)
        add(f"  Policy: {pk.short if pk else k}", v, "Score against this rulebook. A starting point, not legal advice.")
    add("Rows checked", s["rows"], "", scored=False); add("Columns", s["columns"], "", scored=False)
    add("Personal-data columns", s["pii_columns"], "Columns found to hold personal data.", scored=False)
    add("Checks passed", s["checks_passed"], f"Out of {s['checks']} checks.", scored=False)
    return pd.DataFrame(rows).astype({"value": object})


def summary_text(report, top: int = 5) -> str:
    s = report.summary(); sev = s["failed_by_severity"]
    d = s["by_domain"]; parts = [f"{k.title()} {v:.1f}" for k, v in d.items()]
    lines = [f"nikasham · {s['dataset']} ({s['rows']:,} rows × {s['columns']} columns)",
             f"Trust score {s['score']:.1f} / 100 · {label(s['score'])}", "   ".join(parts)]
    if s["checks_failed"]:
        crit = f" ({sev['critical']} critical)" if sev["critical"] else ""
        lines.append(f"{s['checks_failed']} of {s['checks']} checks need attention{crit}.")
        lines.append("")
        lines.append("Fix first:")
        for i, f in enumerate(findings(report, top), 1):
            lines.append(f"  {i}. [{f['severity']}] {f['title']}")
            lines.append(f"     {f['why']}")
            lines.append(f"     Fix: {f['fix']}")
        more = s["checks_failed"] - min(top, s["checks_failed"])
        if more: lines.append(f"  ... and {more} more in the full report.")
    else:
        lines.append(f"All {s['checks']} checks passed.")
    return "\n".join(lines)
