"""Report: scores, tables and exports for one run."""
from __future__ import annotations

import datetime as dt
import json
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from pandas.api import types as pdt

from ..model import PILLARS, WEIGHT, Result


SCHEMA_VERSION = "1"  # bumps only when a field in to_dict()/JSON is removed or changes meaning; new fields do not bump it


def _weighted(results: List[Result]):
    if not results: return None
    w = [WEIGHT[r.severity] for r in results]
    return float(sum(wi * r.pass_rate for wi, r in zip(w, results)) / sum(w))


def _jsonable(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if np.isnan(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)): return str(o)
    if isinstance(o, (set, tuple)): return list(o)
    return str(o)


def _records(df: pd.DataFrame):
    """DataFrame -> list of dicts with missing values as None (valid JSON)."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


class Report:
    def __init__(self, dataset, results: List[Result], ctx, packs, suite):
        self.dataset, self.results, self.ctx, self.packs, self.suite = dataset, results, ctx, packs, suite
        self.generated = dt.datetime.now().replace(microsecond=0)

    # ---------------------------------------------------------------- scores
    def _group(self, key) -> Dict[str, float]:
        groups: Dict[str, List[Result]] = OrderedDict()
        for r in self.results:
            k = key(r)
            if k: groups.setdefault(k, []).append(r)
        return {k: round(_weighted(v) * 100, 1) for k, v in groups.items()}

    @property
    def score(self) -> float:
        """Overall score 0–100: pass rates weighted by severity (critical 5, high 3, medium 2, low 1)."""
        s = _weighted(self.results); return round((s if s is not None else 1.0) * 100, 1)

    @property
    def passed(self) -> bool:
        """True when no high or critical check failed."""
        return not any((not r.passed) and r.severity in ("high", "critical") for r in self.results)

    def compare(self, previous: "Report") -> Dict[str, Any]:
        """What changed since an earlier run: score movement, new failures, fixed checks."""
        now = {r.rule_id + "|" + str(r.policy): r for r in self.results}
        old = {r.rule_id + "|" + str(r.policy): r for r in previous.results}
        new_fail = [now[k].name for k in now if not now[k].passed and (k not in old or old[k].passed)]
        fixed = [old[k].name for k in old if not old[k].passed and k in now and now[k].passed]
        return {"score_before": previous.score, "score_after": self.score, "score_change": round(self.score - previous.score, 1),
                "new_failures": new_fail, "fixed": fixed,
                "still_failing": sum(1 for k in now if not now[k].passed and k in old and not old[k].passed)}

    def summary(self) -> Dict[str, Any]:
        fails = [r for r in self.results if not r.passed]
        return {
            "dataset": self.dataset.name, "generated": str(self.generated), "score": self.score, "passed": self.passed,
            "checks": len(self.results), "checks_passed": len(self.results) - len(fails), "checks_failed": len(fails),
            "by_domain": self._group(lambda r: r.domain),
            "by_pillar": self._group(lambda r: r.pillar if r.domain == "quality" else None),
            "by_policy": self._group(lambda r: r.policy),
            "failed_by_severity": {s: sum(1 for r in fails if r.severity == s) for s in ("critical", "high", "medium", "low")},
            "pii_columns": len([d for d in self.ctx.detections if d.confidence >= 0.5]),
            "rows": len(self.dataset.df), "columns": self.dataset.df.shape[1],
        }

    # ---------------------------------------------------------------- tables
    @property
    def table(self) -> pd.DataFrame:
        """One row per check. This is your test-case list."""
        cols = ["rule_id", "name", "domain", "pillar", "severity", "column", "status", "pass_rate", "total", "failed", "threshold", "message", "policy", "reference"]
        return pd.DataFrame([r.as_row() for r in self.results], columns=cols)

    def failures(self) -> pd.DataFrame:
        return self.table[self.table.status == "FAIL"].reset_index(drop=True)

    def samples(self) -> pd.DataFrame:
        rows = [{"rule_id": r.rule_id, "name": r.name, "column": r.column, "row": s["row"], "value": s["value"]} for r in self.results for s in r.samples]
        return pd.DataFrame(rows, columns=["rule_id", "name", "column", "row", "value"])

    def pii_inventory(self) -> pd.DataFrame:
        cols = ["column", "entity", "category", "special", "confidence", "method", "match_ratio", "protection"]
        return pd.DataFrame([d.as_row() for d in self.ctx.detections], columns=cols).sort_values("confidence", ascending=False).reset_index(drop=True)

    def policy_matrix(self) -> pd.DataFrame:
        rows = []
        for pk in self.packs:
            rs = [r for r in self.results if r.policy == pk.id]
            rows.append({"policy": pk.short, "name": pk.name, "checks": len(rs), "passed": sum(r.passed for r in rs),
                         "failed": sum(not r.passed for r in rs), "score": round((_weighted(rs) or 1) * 100, 1),
                         "status": "COMPLIANT" if rs and all(r.passed for r in rs) else "GAPS", "reference": pk.reference})
        return pd.DataFrame(rows, columns=["policy", "name", "checks", "passed", "failed", "score", "status", "reference"])

    def profile(self) -> pd.DataFrame:
        df, pii = self.dataset.df, {d.column: d for d in self.ctx.detections if d.confidence >= 0.5}
        rows = []
        for c in df.columns:
            s = df[c]; d = pii.get(c); num = pdt.is_numeric_dtype(s) and not pdt.is_bool_dtype(s)
            ex = "" if d else (str(s.dropna().iloc[0])[:40] if s.notna().any() else "")
            rows.append({"column": c, "type": str(s.dtype), "null_pct": round(float(s.isna().mean()) * 100, 1), "unique": int(s.nunique(dropna=True)),
                         "min": (round(float(s.min()), 3) if num and s.notna().any() else ""), "max": (round(float(s.max()), 3) if num and s.notna().any() else ""),
                         "personal_data": d.entity if d else "", "example": "[hidden]" if d else ex})
        return pd.DataFrame(rows)

    def metadata_table(self) -> pd.DataFrame:
        m = self.ctx.meta.model_dump(exclude={"columns"})
        return pd.DataFrame([{"field": k, "value": ", ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v))} for k, v in m.items()])

    def frames(self) -> Dict[str, pd.DataFrame]:
        s = self.summary()
        summ = pd.DataFrame([{"metric": "Overall score", "value": s["score"]}, {"metric": "Checks", "value": s["checks"]},
                             {"metric": "Passed", "value": s["checks_passed"]}, {"metric": "Failed", "value": s["checks_failed"]},
                             *[{"metric": f"{k.title()} score", "value": v} for k, v in s["by_domain"].items()],
                             *[{"metric": f"Pillar · {k}", "value": v} for k, v in s["by_pillar"].items()],
                             {"metric": "Personal-data columns", "value": s["pii_columns"]}, {"metric": "Rows checked", "value": s["rows"]}])
        out = OrderedDict(summary=summ, checks=self.table, failed_rows=self.samples(), personal_data=self.pii_inventory(),
                          policies=self.policy_matrix(), profile=self.profile(), metadata=self.metadata_table())
        return out

    # ---------------------------------------------------------------- serialisation
    def to_dict(self) -> Dict[str, Any]:
        ds = self.dataset
        return {
            "meta": {"schema_version": SCHEMA_VERSION, "dataset": ds.name, "generated": str(self.generated), "rows": len(ds.df), "columns": ds.df.shape[1], "source": ds.source,
                     "sampled": ds.sampled, "total_rows": ds.total_rows, "regions": self.ctx.regions, "storage_region": self.ctx.storage_region,
                     "packs": [{"id": p.id, "name": p.name, "short": p.short, "reference": p.reference, "notes": p.notes} for p in self.packs]},
            "summary": self.summary(),
            "results": [{**r.as_row(), "samples": r.samples, "details": {k: v for k, v in r.details.items() if k != "error"}} for r in self.results],
            "pii": _records(self.pii_inventory()), "policies": _records(self.policy_matrix()),
            "profile": _records(self.profile()), "metadata": _records(self.metadata_table()),
            "pillars": list(PILLARS),
        }

    def to_json(self, path=None, indent=2) -> str:
        text = json.dumps(self.to_dict(), indent=indent, default=_jsonable)
        if path: Path(path).write_text(text)
        return text

    def to_html(self, path=None, charts=None) -> str:
        """Self-contained dashboard. charts=None adds a Charts tab when matplotlib is installed; True requires it; False leaves it out."""
        from .exports import render_html
        html = render_html(self, charts=charts)
        if path: Path(path).write_text(html, encoding="utf-8")
        return html

    def to_markdown(self, path=None) -> str:
        from .exports import render_markdown
        text = render_markdown(self)
        if path: Path(path).write_text(text, encoding="utf-8")
        return text

    def to_excel(self, path, charts=None) -> str:
        """Excel workbook with one sheet per table. charts=None adds a Charts sheet when matplotlib is installed."""
        from .exports import write_excel
        return write_excel(self, path, charts=charts)

    def export(self, folder="nikasham_report", formats=("html", "xlsx", "csv", "json", "md")) -> Dict[str, str]:
        """Write the report in several formats and return {format: path}. Add "charts" for image files (needs matplotlib)."""
        from .exports import export_all
        return export_all(self, folder, formats)

    # ---------------------------------------------------------------- charts (optional: pip install 'nikasham[charts]')
    def plot(self, kind: str = "overview", previous: "Report" = None):
        """Draw one chart with matplotlib. kind: overview, domains, pillars, policies, severity, nulls or compare (needs previous)."""
        from .charts import make_chart
        c = make_chart(self, kind, previous=previous)
        if c is None: raise ValueError(f"nothing to draw for {kind!r} on this report")
        return c

    def charts(self, kinds=None, previous: "Report" = None):
        """All charts that have something to show, as {name: Chart}."""
        from .charts import make_charts
        return make_charts(self, kinds, previous=previous)

    def save_charts(self, folder="nikasham_charts", fmt: str = "png", previous: "Report" = None, dpi: int = 150) -> Dict[str, str]:
        """Write every chart as an image file (png, svg or pdf) and return {name: path}."""
        out_dir = Path(folder); out_dir.mkdir(parents=True, exist_ok=True)
        paths = {}
        for k, c in self.charts(previous=previous).items():
            paths[k] = c.save(out_dir / f"{k}.{fmt}", dpi=dpi)
        return paths

    # ---------------------------------------------------------------- plain English
    def explain(self, top: int = 5, print_it: bool = True):
        """The short version: score, grade and the problems to fix first, with a hint for each."""
        from .. import plain
        text = plain.summary_text(self, top)
        if print_it: print(text)
        return text

    def todo(self) -> pd.DataFrame:
        """Every failed check as a to-do list: severity, what is wrong, why, how to fix it. Worst first."""
        from .. import plain
        cols = ["severity", "area", "column", "policy", "title", "why", "fix"]
        return pd.DataFrame(plain.findings(self), columns=cols)

    def scorecard(self) -> pd.DataFrame:
        """A short table of simple metrics for this table: scores, status and what each one means."""
        from .. import plain
        return plain.scorecard(self)

    def save_history(self, path="nikasham_history.jsonl", tag: str = "") -> dict:
        """Append this run's scores to a JSON-lines file, so later runs can show the trend. Returns the record."""
        import json as _j
        sm = self.summary()
        rec = {"time": str(self.generated), "table": sm["dataset"], "tag": tag, "rows": sm["rows"], "score": sm["score"],
               "by_domain": sm["by_domain"], "checks": sm["checks"], "failed": sm["checks_failed"],
               "critical": sm["failed_by_severity"]["critical"], "version": __import__("nikasham").__version__}
        with open(path, "a", encoding="utf-8") as f: f.write(_j.dumps(rec) + "\n")
        return rec

    def to_llm(self, top: int = 10) -> str:
        """A compact, structured summary for AI assistants and agents: scores, then the to-do list as JSON lines."""
        import json as _j
        from .. import plain
        sm = self.summary()
        head = {"table": sm["dataset"], "rows": sm["rows"], "columns": sm["columns"], "trust_score": sm["score"],
                "by_domain": sm["by_domain"], "checks_failed": sm["checks_failed"], "schema_version": SCHEMA_VERSION}
        lines = [_j.dumps(head)] + [_j.dumps(f) for f in plain.findings(self, top)]
        return "\n".join(lines)

    def show(self, height: int = 900):
        """Display the interactive dashboard in a notebook (Databricks, Fabric, Snowflake, Jupyter)."""
        from .notebook import show
        return show(self, height)

    # ---------------------------------------------------------------- display
    def __repr__(self):
        s = self.summary()
        return (f"Report({s['dataset']!r}: score {s['score']}/100, {s['checks_passed']}/{s['checks']} checks passed, "
                f"{s['failed_by_severity']['critical']} critical and {s['failed_by_severity']['high']} high failures)")

    def _repr_html_(self):
        s = self.summary(); colour = "#1f7a4d" if self.passed else "#b3261e"
        f = self.failures().head(10)
        body = f[["severity", "domain", "name", "message"]].to_html(index=False, border=0, escape=True) if len(f) else "<p>No failures.</p>"
        return (f"<div style='font-family:system-ui;max-width:900px'><h3 style='margin:0'>Nikasham report: {s['dataset']}</h3>"
                f"<p style='font-size:28px;margin:4px 0;color:{colour}'><b>{s['score']}</b>/100 "
                f"<span style='font-size:14px;color:#555'>{s['checks_passed']}/{s['checks']} checks passed · call <code>report.show()</code> for the dashboard</span></p>{body}</div>")
