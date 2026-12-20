"""HTML, Excel, CSV, JSON and Markdown outputs."""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Dict

import pandas as pd
from jinja2 import Environment, select_autoescape

_DIR = Path(__file__).parent


def _want_charts(charts):
    from . import charts as _c
    if charts is False: return False
    if charts is True and not _c.available(): raise ImportError(_c._INSTALL_HINT)
    return _c.available()


def render_html(report, charts=None) -> str:
    from .report import _jsonable
    d = report.to_dict()
    if _want_charts(charts):
        from .charts import inline_svgs
        d["charts"] = inline_svgs(report)
    data = json.dumps(d, default=_jsonable).replace("</", "<\\/").replace("<!--", "<\\!--")
    env = Environment(autoescape=select_autoescape(["html"]))
    tpl = env.from_string((_DIR / "template.html").read_text(encoding="utf-8"))
    return tpl.render(title=f"Nikasham · {'AI readiness · ' if getattr(report, 'kind', '') == 'documents' else ''}{report.dataset.name}", css=(_DIR / "dashboard.css").read_text(encoding="utf-8"),
                      js=(_DIR / "dashboard.js").read_text(encoding="utf-8"), data=data).replace("@@DATA@@", data)


def _md_table(df: pd.DataFrame, limit=60) -> str:
    if df.empty: return "_none_\n"
    d = df.head(limit).astype(object).where(df.head(limit).notna(), "").astype(str).apply(lambda col: col.str.replace("|", "\\|", regex=False).str.replace("\n", " ", regex=False))
    lines = ["| " + " | ".join(d.columns) + " |", "|" + "|".join("---" for _ in d.columns) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in d.values.tolist()]
    return "\n".join(lines) + ("\n" if len(df) <= limit else f"\n\n_{len(df) - limit} more rows in the Excel/CSV export._\n")


def render_markdown(report, chart_files=None) -> str:
    """chart_files: {name: relative image path}, linked under a Charts heading."""
    s = report.summary(); fr = report.frames(); docs = s.get("kind") == "documents"
    head = (f"# AI readiness report: {s['dataset']}" if docs else f"# Data trust report: {s['dataset']}")
    size = (f"{s['documents']:,} documents · {s['chunks']:,} chunks · {s['chunks_ready']:,} ready to index" if docs else f"{s['rows']:,} rows × {s['columns']} columns")
    out = [head, "", f"Generated {s['generated']} · **Score {s['score']}/100** · {s['checks_passed']}/{s['checks']} checks passed · {size}", "",
           *(["## Charts", "", *[f"![{k}]({v})" for k, v in chart_files.items()], ""] if chart_files else []),
           "## Scores", "", _md_table(pd.DataFrame([{"area": k.title(), "score": v} for k, v in s["by_domain"].items()])),
           "## Quality pillars", "", _md_table(pd.DataFrame([{"pillar": k, "score": v} for k, v in s["by_pillar"].items()])),
           "## Policy compliance", "", _md_table(fr["policies"]), "## Failed checks", "", _md_table(report.failures()[["severity", "domain", "name", "message", "policy"]]),
           "## Personal data found", "", _md_table(fr["personal_data"]),
           *(["## Documents", "", _md_table(fr["documents"])] if docs else [])]
    return "\n".join(out)


def write_excel(report, path, charts=None) -> str:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    names = {"summary": "Summary", "checks": "Test cases", "failed_rows": "Failed rows", "personal_data": "Personal data",
             "policies": "Policies", "profile": "Profile", "metadata": "Metadata", "documents": "Documents", "chunks": "Chunk issues"}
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
        if _want_charts(charts):
            from openpyxl.drawing.image import Image as XlImage
            from .charts import make_charts
            ws = xw.book.create_sheet("Charts"); row = 1
            for k, c in make_charts(report).items():
                if k == "overview": continue
                ws.cell(row=row, column=1, value=c.title).font = Font(bold=True)
                img = XlImage(io.BytesIO(c.png(100))); ws.add_image(img, f"A{row + 1}"); row += int(img.height / 20) + 4
    return str(path)


def export_all(report, folder, formats) -> Dict[str, str]:
    out_dir = Path(folder); out_dir.mkdir(parents=True, exist_ok=True)
    stem = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in report.dataset.name) or "report"; paths: Dict[str, str] = {}
    for f in formats:
        if f == "html": p = out_dir / f"{stem}_report.html"; report.to_html(p)
        elif f == "xlsx": p = out_dir / f"{stem}_report.xlsx"; write_excel(report, p)
        elif f == "json": p = out_dir / f"{stem}_report.json"; report.to_json(p)
        elif f == "md":
            p = out_dir / f"{stem}_report.md"
            files = None
            if _want_charts(None):
                cd = out_dir / f"{stem}_charts"; files = {k: f"{cd.name}/{Path(v).name}" for k, v in report.save_charts(cd).items()}
            p.write_text(render_markdown(report, files), encoding="utf-8")
        elif f == "charts": p = out_dir / f"{stem}_charts"; report.save_charts(p)
        elif f == "csv":
            p = out_dir / f"{stem}_csv"; p.mkdir(exist_ok=True)
            for k, df in report.frames().items(): df.to_csv(p / f"{k}.csv", index=False)
        else: raise ValueError(f"unknown format {f!r}")
        paths[f] = str(p)
    return paths
