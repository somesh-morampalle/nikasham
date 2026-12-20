"""Command line: nikasham check | run | ai-ready | scan | suggest | packs | rules | use-cases"""
from __future__ import annotations

import argparse
import sys

from . import Dataset, Suite, available_packs, load_pack, run, scan_pii, suggest_rules


def main(argv=None) -> int:
    ap = argparse.ArgumentParser("nikasham", description="Data quality, governance and privacy checks")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run checks on a file and write a report")
    r.add_argument("data"); r.add_argument("--suite"); r.add_argument("--meta"); r.add_argument("--regions", default="")
    r.add_argument("--policies", default=""); r.add_argument("--storage-region"); r.add_argument("--out", default="nikasham_report")
    r.add_argument("--formats", default="html,xlsx,csv,json,md"); r.add_argument("--governance", default="standard", choices=["basic", "standard", "strict", "none"])
    r.add_argument("--fail-under", type=float, default=None, help="exit 1 if the score is below this number")
    r.add_argument("--fail-on-severity", choices=["high", "critical"], default=None, help="exit 1 if any check of this severity or worse fails")
    c = sub.add_parser("check", help="the easy way: check a file or a folder of files and say what to fix")
    c.add_argument("data", help="a data file, or a folder of data files")
    c.add_argument("--use-case", default=None, help="customers, finance, healthcare, hr, orders, marketing (folders: guessed from names)")
    c.add_argument("--regions", default="", help="for example EU,IN"); c.add_argument("--out", default=None, help="folder for report files")
    c.add_argument("--fail-under", type=float, default=None, help="exit 1 if the score is below this number")
    d = sub.add_parser("ai-ready", help="check documents before they feed an AI assistant or RAG index")
    d.add_argument("data", help="a folder or file of documents (txt, md, html, pdf, csv, jsonl)")
    d.add_argument("--meta", default=None, help="YAML with collection, defaults and documents (owner, classification, last_reviewed)")
    d.add_argument("--regions", default="", help="where the people in the documents live, for example EU,IN")
    d.add_argument("--policies", default=""); d.add_argument("--storage-region", default=None, help="where the AI index is stored")
    d.add_argument("--max-age-days", type=int, default=365, help="documents older than this count as out of date")
    d.add_argument("--allow", default="public,internal", help="classification labels this assistant may show")
    d.add_argument("--chunk-words", type=int, default=200); d.add_argument("--out", default=None, help="folder for report files")
    d.add_argument("--ready-chunks", default=None, help="write the chunks that are safe to index to this .csv or .jsonl file")
    d.add_argument("--redact", action="store_true", help="with --ready-chunks: keep chunks with personal data, values replaced by tags")
    d.add_argument("--fail-under", type=float, default=None, help="exit 1 if the score is below this number")
    d.add_argument("--fail-on-severity", choices=["high", "critical"], default=None, help="exit 1 if any check of this severity or worse fails")
    sub.add_parser("use-cases", help="list the ready-made starting points")
    s = sub.add_parser("scan", help="list personal data found in a file"); s.add_argument("data")
    g = sub.add_parser("suggest", help="write a starter rule file for a dataset"); g.add_argument("data"); g.add_argument("-o", "--out", default="suite.yaml")
    sub.add_parser("packs", help="list policy packs")
    sub.add_parser("rules", help="list every built-in rule")
    a = ap.parse_args(argv)

    if a.cmd == "use-cases":
        from .usecases import use_cases
        for _, u in use_cases().iterrows(): print(f"{u['use_case']:<11} {u['name']:<26} {u['what it checks']}")
        return 0
    if a.cmd == "check":
        from pathlib import Path
        from . import check, check_many
        regions = [x for x in a.regions.split(",") if x]
        try:
            if Path(a.data).is_dir():
                res = check_many(a.data, a.use_case or "auto", regions, export=a.out); scores = [r.score for _, r in res]
            else:
                res = check(a.data, a.use_case, regions, export=a.out); scores = [res.score]
        except (ValueError, FileNotFoundError) as e:
            print(f"nikasham: {e}", file=sys.stderr); return 2
        return 1 if a.fail_under is not None and any(x < a.fail_under for x in scores) else 0
    if a.cmd == "ai-ready":
        from .readiness import check_documents
        try:
            rep = check_documents(a.data, [x for x in a.regions.split(",") if x], metadata=a.meta, policies=[x for x in a.policies.split(",") if x],
                                  storage_region=a.storage_region, max_age_days=a.max_age_days, allowed=[x for x in a.allow.split(",") if x],
                                  chunk_words=a.chunk_words, export=a.out)
        except (ValueError, FileNotFoundError, OSError) as e:
            print(f"nikasham: {e}", file=sys.stderr); return 2
        if a.ready_chunks:
            out = rep.ready_chunks(redact=a.redact)
            if a.ready_chunks.endswith(".jsonl"): out.to_json(a.ready_chunks, orient="records", lines=True, force_ascii=False)
            else: out.to_csv(a.ready_chunks, index=False)
            print(f"\nwrote {len(out):,} chunks that are ready to index to {a.ready_chunks}")
        return 1 if _gate(rep, a.fail_under, a.fail_on_severity) else 0
    if a.cmd == "rules":
        from .catalog import catalog
        print(catalog().to_string(index=False)); return 0
    if a.cmd == "packs":
        for p in available_packs():
            k = load_pack(p); print(f"{k.id:<10} {k.short:<10} applies to {', '.join(k.applies_to):<22} {k.name}")
        return 0
    ds = Dataset.from_path(a.data)
    if a.cmd == "scan":
        for d in sorted(scan_pii(ds.df, ds.meta), key=lambda d: -d.confidence):
            print(f"{d.column:<24} {d.entity:<18} {d.category:<18} conf {d.confidence:.2f}  {d.method:<13} protection={d.protection or '-'}")
        return 0
    if a.cmd == "suggest":
        suggest_rules(ds.df, ds.name).to_yaml(a.out); print(f"wrote {a.out}"); return 0
    suite = Suite.from_yaml(a.suite) if a.suite else Suite(ds.name)
    gov = None if a.governance == "none" else a.governance
    rep = run(ds, suite, metadata=a.meta, regions=[x for x in a.regions.split(",") if x], policies=[x for x in a.policies.split(",") if x],
              storage_region=a.storage_region, governance=gov)
    paths = rep.export(a.out, tuple(f for f in a.formats.split(",") if f))
    print(rep); [print(f"  {k}: {v}") for k, v in paths.items()]
    return 1 if _gate(rep, a.fail_under, a.fail_on_severity) else 0


def _gate(rep, fail_under, fail_on_severity) -> bool:
    bad = fail_under is not None and rep.score < fail_under
    if fail_on_severity:
        order = ["high", "critical"] if fail_on_severity == "high" else ["critical"]
        bad = bad or any((not x.passed) and x.severity in order for x in rep.results)
    return bad


if __name__ == "__main__":
    sys.exit(main())
