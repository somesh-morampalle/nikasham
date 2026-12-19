"""Command line: nikasham run | scan | suggest | packs"""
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
    s = sub.add_parser("scan", help="list personal data found in a file"); s.add_argument("data")
    g = sub.add_parser("suggest", help="write a starter rule file for a dataset"); g.add_argument("data"); g.add_argument("-o", "--out", default="suite.yaml")
    sub.add_parser("packs", help="list policy packs")
    sub.add_parser("rules", help="list every built-in rule")
    a = ap.parse_args(argv)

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
    bad = a.fail_under is not None and rep.score < a.fail_under
    if a.fail_on_severity:
        order = ["high", "critical"] if a.fail_on_severity == "high" else ["critical"]
        bad = bad or any((not x.passed) and x.severity in order for x in rep.results)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
