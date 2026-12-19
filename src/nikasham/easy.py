"""The simple front door: check a table, or a whole folder of tables, in one line.

    import nikasham as nk
    nk.check("customers.csv")                          # one table
    nk.check(df, use_case="customers", regions=["EU"])  # a DataFrame, with a starting point
    nk.check_many("data/")                              # every table in a folder
"""
from __future__ import annotations

import json
import re
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Union

import pandas as pd

from . import plain, usecases
from .dataset import Dataset
from .suite import Suite, run
from .suggest import suggest_rules

_EXT = (".csv", ".tsv", ".parquet", ".json", ".jsonl", ".xlsx")


def _dataset(data, name=None, metadata=None) -> Dataset:
    if isinstance(data, Dataset):
        if metadata is not None: data.meta = Dataset(data.df, metadata=metadata).meta
        return data
    if isinstance(data, pd.DataFrame): return Dataset(data, name or "table", metadata)
    if isinstance(data, (str, Path)): return Dataset.from_path(data, name, metadata)
    raise TypeError("check() takes a file path, a pandas DataFrame or a nikasham Dataset")


def _suite(ds: Dataset, use_case, governance, policies):
    """Rules learned from the data, plus the use case's rules. Returns (suite, policies)."""
    uc = usecases.get(use_case) if use_case else None
    gov = governance or (uc.governance if uc else "basic")
    suite = suggest_rules(ds.df, ds.name, governance=None if gov == "none" else gov)
    if uc:
        mine = uc.build(ds.df)
        ids = {r.rule_id for r in mine}
        suite.rules = [r for r in suite.rules if r.rule_id not in ids] + mine  # the use case's rule wins over a learned one
    pols = list(policies or []) + [p for p in (uc.policies if uc else []) if p not in (policies or [])]
    return suite, pols


def check(data, use_case: Optional[str] = None, regions: Optional[Iterable[str]] = None, *, name: Optional[str] = None,
          metadata=None, policies: Optional[Iterable[str]] = None, governance: Optional[str] = None,
          storage_region: Optional[str] = None, export: Union[bool, str, Path, None] = None, quiet: bool = False,
          live: Optional[bool] = None, max_rows: Optional[int] = 500_000, history: Union[None, str, Path] = None):
    """Check one table and say what is wrong in plain English.

    ``data`` is a file path (csv, parquet, xlsx, json), a pandas DataFrame or a Dataset.
    ``use_case`` picks a starting point, see ``nk.use_cases()``. ``regions`` adds country privacy rules, for example ["EU", "IN"].
    ``export=True`` (or a folder name) writes the report files. Returns a Report.
    ``max_rows`` checks a random sample (fixed seed, so repeatable) of bigger tables and says so in the report; None checks every row.
    ``history="runs.jsonl"`` appends the scores to that file and shows the change since the last run of this table.
    """
    ds = _dataset(data, name, metadata)
    if max_rows and len(ds.df) > max_rows:
        total = ds.total_rows
        ds = Dataset(ds.df.sample(n=max_rows, random_state=42).sort_index(), ds.name, None, ds.references, ds.source, total_rows=max(total, len(ds.df)))
        ds.meta = _dataset(data, name, metadata).meta
    suite, pols = _suite(ds, use_case, governance, policies)
    rep = run(ds, suite, metadata=None, regions=list(regions or []), policies=pols, storage_region=storage_region, live=live)
    prev = _last_score(history, rep.dataset.name) if history else None
    if history:
        try: rep.save_history(history)
        except OSError as e: warnings.warn(f"could not write history: {e}")
    if not quiet:
        rep.explain()
        if ds.sampled: print(f"\nChecked a random sample of {len(ds.df):,} of {ds.total_rows:,} rows (max_rows={max_rows:,}).")
        if prev is not None:
            d = round(rep.score - prev, 1)
            print(f"\nSince the last run: {'+' if d > 0 else ''}{d} ({prev} -> {rep.score})" if d else f"\nSame score as the last run ({prev}).")
    if export:
        folder = "nikasham_report" if export is True else export
        paths = rep.export(folder, ("html", "xlsx", "csv", "json", "md"))
        if not quiet: print(f"\nReport files in {folder}/  (open {Path(paths['html']).name} in a browser)")
    return rep


def _last_score(path, table):
    try:
        last = None
        with open(path, encoding="utf-8") as f:
            for line in f:
                try: rec = json.loads(line)
                except ValueError: continue
                if rec.get("table") == table: last = rec.get("score")
        return last
    except OSError:
        return None


def history(path="nikasham_history.jsonl") -> pd.DataFrame:
    """Every recorded run as a table (time, table, score, ...). Plot it, or filter by table, to see the trend."""
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try: rows.append(json.loads(line))
                except ValueError: pass
    except OSError:
        pass
    return pd.DataFrame(rows)


def _find(source) -> Dict[str, object]:
    if isinstance(source, dict): return dict(source)
    p = Path(source)
    if p.is_file(): return {p.stem: p}
    if not p.is_dir(): raise FileNotFoundError(f"{source} is not a file or folder")
    files = sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in _EXT)
    if not files: raise ValueError(f"no data files ({', '.join(_EXT)}) found in {source}")
    return {f.stem: f for f in files}


def _guess(name: str, df: pd.DataFrame) -> Optional[str]:
    """Pick a use case from the table's name, and failing that from its columns."""
    n = name.lower(); cols = " ".join(map(str, df.columns)).lower()
    for uc, pat in (("healthcare", r"patient|clinic|lab_|visit|diagnos"), ("hr", r"employee|payroll|staff|salary"),
                    ("orders", r"order|shipment|sales"), ("finance", r"transaction|payment|invoice|ledger|txn"),
                    ("marketing", r"lead|campaign|newsletter|subscriber"), ("customers", r"customer|client|account|member|user")):
        if re.search(pat, n): return uc
    for uc, pat in (("healthcare", r"patient_id|diagnosis"), ("hr", r"employee_id|salary"), ("orders", r"order_id"),
                    ("finance", r"transaction_id|invoice"), ("customers", r"customer_id")):
        if re.search(pat, cols): return uc
    return None


class Workspace:
    """The result of checking several tables. One summary row per table, plus each table's full report."""

    def __init__(self, reports: Dict[str, object], errors: Dict[str, str]):
        self.reports, self.errors = reports, errors

    def __getitem__(self, name): return self.reports[name]
    def __iter__(self): return iter(self.reports.items())
    def __len__(self): return len(self.reports)

    @property
    def score(self) -> float:
        """Average trust score, weighted by how many checks each table has."""
        if not self.reports: return 0.0
        w = [(r.summary()["checks"], r.score) for r in self.reports.values()]
        t = sum(a for a, _ in w) or 1
        return round(sum(a * b for a, b in w) / t, 1)

    def summary(self) -> pd.DataFrame:
        """One row per table: size, scores, how many checks failed. Worst first."""
        rows = []
        for n, r in self.reports.items():
            s = r.summary(); d = s["by_domain"]; sev = s["failed_by_severity"]
            rows.append({"table": n, "rows": s["rows"], "columns": s["columns"], "score": s["score"], "status": plain.label(s["score"]),
                         "quality": d.get("quality"), "governance": d.get("governance"), "privacy": d.get("privacy"),
                         "checks_failed": s["checks_failed"], "critical": sev["critical"], "high": sev["high"],
                         "personal_data_columns": s["pii_columns"]})
        for n, e in self.errors.items():
            rows.append({"table": n, "status": f"could not read: {e}"})
        return pd.DataFrame(rows).sort_values("score", na_position="last").reset_index(drop=True)

    def todo(self) -> pd.DataFrame:
        """Every failed check across all tables, worst first."""
        frames = []
        for n, r in self.reports.items():
            t = r.todo()
            if len(t): t.insert(0, "table", n); frames.append(t)
        if not frames: return pd.DataFrame(columns=["table", "severity", "area", "column", "policy", "title", "why", "fix"])
        order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        out = pd.concat(frames, ignore_index=True)
        return out.sort_values("severity", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)

    def explain(self, print_it: bool = True) -> str:
        s = self.summary(); ok = s[s["score"].notna()]
        lines = [f"nikasham · {len(self.reports)} table(s) checked · average trust score {self.score:.1f} / 100", ""]
        w = max([len(str(t)) for t in s["table"]] + [5])
        lines.append(f"  {'table':<{w}}  {'rows':>8}  {'score':>6}  {'failed':>6}  {'critical':>8}  status")
        for _, r in s.iterrows():
            if pd.isna(r.get("score")): lines.append(f"  {r['table']:<{w}}  {r['status']}"); continue
            lines.append(f"  {r['table']:<{w}}  {int(r['rows']):>8,}  {r['score']:>6.1f}  {int(r['checks_failed']):>6}  {int(r['critical']):>8}  {r['status']}")
        if len(ok):
            worst = ok.iloc[0]; lines += ["", f"Start with '{worst['table']}'. Its top fix:"]
            f = self.reports[worst["table"]].todo().head(1)
            for _, x in f.iterrows(): lines += [f"  [{x['severity']}] {x['title']}", f"  Fix: {x['fix']}"]
        text = "\n".join(lines)
        if print_it: print(text)
        return text

    def export(self, folder="nikasham_reports", formats=("html", "xlsx", "csv", "json", "md")) -> Dict[str, str]:
        """Write each table's report in its own sub-folder, and an overview (index.html, summary.csv, summary.xlsx,
        to_do.csv) at the top. Returns {name: path}."""
        import html as _h
        out = Path(folder); out.mkdir(parents=True, exist_ok=True); paths: Dict[str, str] = {}
        links = {}
        for n, r in self.reports.items():
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in n) or "table"
            p = r.export(out / safe, formats)
            paths[n] = str(out / safe)
            links[n] = f"{safe}/{Path(p['html']).name}" if "html" in p else None
        summ, todo = self.summary(), self.todo()
        summ.to_csv(out / "summary.csv", index=False); todo.to_csv(out / "to_do.csv", index=False)
        with pd.ExcelWriter(out / "summary.xlsx") as xw:
            summ.to_excel(xw, sheet_name="Summary", index=False); todo.to_excel(xw, sheet_name="To do", index=False)
            for n, r in self.reports.items():
                r.scorecard().to_excel(xw, sheet_name=("Card " + n)[:31], index=False)
        colour = lambda v: "#1f7a4d" if v >= 90 else "#a86400" if v >= 70 else "#b3261e"
        trs = []
        for _, r in summ.iterrows():
            n = r["table"]
            if pd.isna(r.get("score")): trs.append(f"<tr><td>{_h.escape(str(n))}</td><td colspan=6>{_h.escape(str(r['status']))}</td></tr>"); continue
            a = f"<a href='{_h.escape(links[n])}'>{_h.escape(str(n))}</a>" if links.get(n) else _h.escape(str(n))
            trs.append(f"<tr><td>{a}</td><td>{int(r['rows']):,}</td><td style='color:{colour(r['score'])}'><b>{r['score']:.1f}</b></td>"
                       f"<td>{_h.escape(r['status'])}</td><td>{int(r['checks_failed'])}</td><td>{int(r['critical'])}</td><td>{int(r['personal_data_columns'])}</td></tr>")
        (out / "index.html").write_text(
            "<!doctype html><meta charset=utf-8><title>Nikasham overview</title><style>body{font:15px system-ui;max-width:900px;margin:40px auto;padding:0 16px}"
            "table{border-collapse:collapse;width:100%}td,th{padding:8px 10px;border-bottom:1px solid #ddd;text-align:left}th{font-size:12px;text-transform:uppercase;color:#666}</style>"
            f"<h1>Data health overview</h1><p>{len(self.reports)} table(s), average trust score <b>{self.score:.1f}</b> / 100. Worst first.</p>"
            "<table><tr><th>Table<th>Rows<th>Score<th>Status<th>Failed checks<th>Critical<th>Personal-data columns</tr>" + "".join(trs) + "</table>", encoding="utf-8")
        paths.update({"index": str(out / "index.html"), "summary_csv": str(out / "summary.csv"), "summary_xlsx": str(out / "summary.xlsx"), "to_do": str(out / "to_do.csv")})
        return paths

    def __repr__(self): return f"Workspace({len(self.reports)} tables, average score {self.score})"
    def _repr_html_(self): return self.summary().to_html(index=False, border=0)


def check_many(source, use_case: Union[None, str, Dict[str, str]] = "auto", regions: Optional[Iterable[str]] = None, *,
               policies=None, governance: Optional[str] = None, storage_region: Optional[str] = None,
               export: Union[bool, str, Path, None] = None, quiet: bool = False, live: Optional[bool] = False,
               workers: int = 1, max_rows: Optional[int] = 500_000, history: Union[None, str, Path] = None) -> Workspace:
    """Check every table in a folder, or in a dict ``{name: DataFrame or path}``.

    ``use_case="auto"`` guesses each table's use case from its name and columns. Pass one name for all tables,
    or a dict ``{table: use_case}``. ``workers=4`` checks tables side by side. Returns a Workspace with a summary table and per-table reports.
    """
    reports, errors = {}, {}
    items = list(_find(source).items())

    def one(n, item):
        ds = _dataset(item, n)
        uc = use_case.get(n) if isinstance(use_case, dict) else (_guess(n, ds.df) if use_case == "auto" else use_case)
        return check(ds, uc, regions, name=n, policies=policies, governance=governance, storage_region=storage_region,
                     quiet=True, live=live, max_rows=max_rows, history=history)

    def safe(n, item):
        try: return n, one(n, item), None
        except Exception as e: return n, None, f"{type(e).__name__}: {e}"[:200]   # one bad table never stops the rest

    if workers and workers > 1 and len(items) > 1:
        with ThreadPoolExecutor(max_workers=workers) as ex: outs = list(ex.map(lambda a: safe(*a), items))
    else:
        outs = [safe(n, i) for n, i in items]
    for n, rep, err in outs:
        if err: errors[n] = err
        else: reports[n] = rep
    ws = Workspace(reports, errors)
    if not quiet and reports: ws.explain()
    if export:
        folder = "nikasham_reports" if export is True else export
        paths = ws.export(folder)
        if not quiet: print(f"\nOverview: {paths['index']}")
    return ws
