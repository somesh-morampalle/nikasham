"""Write docs/rules.md from the rule registry, so the gallery never drifts from the code.

    python scripts/make_rules_doc.py          # rewrite docs/rules.md
    python scripts/make_rules_doc.py --check  # exit 1 if it is out of date (used by a test)
"""
from __future__ import annotations

import sys
from pathlib import Path

import nikasham as nk
from nikasham.privacy import available_packs, load_pack

OUT = Path(__file__).resolve().parent.parent / "docs" / "rules.md"
TITLES = {"quality": "Data quality", "governance": "Governance", "privacy": "Privacy", "security": "Security"}


def render() -> str:
    c = nk.catalog()
    out = ["# Rule gallery", "",
           "Every built-in rule, with its domain, pillar and default severity. This page is generated from the code by `scripts/make_rules_doc.py`; do not edit it by hand.",
           "", f"{len(c)} rules. In Python they live in `nikasham.rules`, for example `nk.rules.not_null(\"email\")`. Browse them any time with `nk.catalog()` or `nikasham rules`.", ""]
    for d in ("quality", "governance", "privacy", "security"):
        sub = c[c["domain"] == d]
        if sub.empty: continue
        out += [f"## {TITLES[d]} ({len(sub)})", "", "| Rule | Pillar | Default severity | What it checks |", "|---|---|---|---|"]
        for _, r in sub.iterrows():
            out.append(f"| `{r['rule']}` | {r['pillar']} | {r['default_severity']} | {r['description']} |")
        out.append("")
    out += ["Rules whose name starts with `doc_` are the AI readiness checks. They run on documents cut into chunks, "
            "through `nk.check_documents()` or `nikasham ai-ready`. See [AI readiness](ai-readiness.md).", ""]
    out += ["## Country policy packs", "", "Each pack is a YAML file that turns clauses of a law into checks. They are starting points, not legal advice.", "",
            "| Pack | Short name | Applies to | Law |", "|---|---|---|---|"]
    for p in available_packs():
        k = load_pack(p); out.append(f"| `{k.id}` | {k.short} | {', '.join(k.applies_to)} | {k.name} |")
    out += ["", "Pick packs with `regions=[\"EU\", \"IN\"]` or `policies=[\"gdpr\"]`. To write your own, see the [how-to guide](how-to.md).", ""]
    return "\n".join(out)


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text(encoding="utf-8") == text else 1)
    OUT.write_text(text, encoding="utf-8"); print(f"wrote {OUT}")
