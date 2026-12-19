"""HTML, Excel, CSV, JSON and Markdown outputs."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd
from jinja2 import Environment, select_autoescape

_DIR = Path(__file__).parent


def render_html(report) -> str:
    from .report import _jsonable
    data = json.dumps(report.to_dict(), default=_jsonable).replace("</", "<\\/").replace("<!--", "<\\!--")
    env = Environment(autoescape=select_autoescape(["html"]))
    tpl = env.from_string((_DIR / "template.html").read_text(encoding="utf-8"))
    return tpl.render(title=f"Nikasham · {report.dataset.name}", css=(_DIR / "dashboard.css").read_text(encoding="utf-8"),
                      js=(_DIR / "dashboard.js").read_text(encoding="utf-8"), data=data).replace("@@DATA@@", data)


def _md_table(df: pd.DataFrame, limit=60) -> str:
    if df.empty: return "_none_\n"
    d = df.head(limit).astype(object).where(df.head(limit).notna(), "").astype(str).apply(lambda col: col.str.replace("|", "\\|", regex=False).str.replace("\n", " ", regex=False))
    lines = ["| " + " | ".join(d.columns) + " |", "|" + "|".join("---" for _ in d.columns) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in d.values.tolist()]
    return "\n".join(lines) + ("\n" if len(df) <= limit else f"\n\n_{len(df) - limit} more rows in the Excel/CSV export._\n")


def render_markdown(report) -> str:
    s = report.summary(); fr = report.frames()
    out = [f"# Data trust report: {s['dataset']}", "", f"Generated {s['generated']} · **Score {s['score']}/100** · {s['checks_passed']}/{s['checks']} checks passed · "
           f"{s['rows']:,} rows × {s['columns']} columns", "",
           "## Scores", "", _md_table(pd.DataFrame([{"area": k.title(), "score": v} for k, v in s["by_domain"].items()])),
           "## Quality pillars", "", _md_table(pd.DataFrame([{"pillar": k, "score": v} for k, v in s["by_pillar"].items()])),
           "## Policy compliance", "", _md_table(fr["policies"]), "## Failed checks", "", _md_table(report.failures()[["severity", "domain", "name", "message", "policy"]]),
           "## Personal data found", "", _md_table(fr["personal_data"])]
    return "\n".join(out)


def write_excel(report, path) -> str:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    names = {"summary": "Summary", "checks": "Test cases", "failed_rows": "Failed rows", "personal_data": "Personal data",
             "policies": "Policies", "profile": "Profile", "metadata": "Metadata"}
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for key, df in report.frames().items():
            df.to_excel(xw, sheet_name=names[key], index=False)
            ws = xw.sheets[names[key]]
            ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="14202B")
            for i, col in enumerate(df.columns, 1):
                width = min(max([len(str(col))] + [len(str(v)) for v in df[col].head(200)]) + 2, 70)
                ws.column_dimensions[get_column_letter(i)].width = width
            if key == "checks":
                sc = list(df.columns).index("status") + 1; mc = list(df.columns).index("message") + 1
                for row in ws.iter_rows(min_row=2):
                    ok = row[sc - 1].value == "PASS"
                    row[sc - 1].fill = PatternFill("solid", fgColor="DCFCE7" if ok else "FEE2E2")
                    row[sc - 1].font = Font(bold=True, color="14532D" if ok else "7F1D1D")
                    row[mc - 1].alignment = Alignment(wrap_text=True, vertical="top")
    return str(path)


def export_all(report, folder, formats) -> Dict[str, str]:
    out_dir = Path(folder); out_dir.mkdir(parents=True, exist_ok=True)
    stem = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in report.dataset.name) or "report"; paths: Dict[str, str] = {}
    for f in formats:
        if f == "html": p = out_dir / f"{stem}_report.html"; report.to_html(p)
        elif f == "xlsx": p = out_dir / f"{stem}_report.xlsx"; write_excel(report, p)
        elif f == "json": p = out_dir / f"{stem}_report.json"; report.to_json(p)
        elif f == "md": p = out_dir / f"{stem}_report.md"; report.to_markdown(p)
        elif f == "csv":
            p = out_dir / f"{stem}_csv"; p.mkdir(exist_ok=True)
            for k, df in report.frames().items(): df.to_csv(p / f"{k}.csv", index=False)
        else: raise ValueError(f"unknown format {f!r}")
        paths[f] = str(p)
    return paths
