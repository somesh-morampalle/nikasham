"""DocumentReport: the usual Report, with views for documents and the chunks that are safe to index."""
from __future__ import annotations

from collections import OrderedDict
from typing import Dict, List

import pandas as pd

from ..context import Context
from ..privacy.detect import Detection
from ..report.report import Report
from . import textscan as ts
from .rules import DOC, TEXT, chunk_label, findings, state

_CONF = {"pattern+checksum": 0.95, "pattern": 0.9, "pattern+label": 0.85, "label": 0.6}
# what keeps a chunk out of the index, and how the report names it
BLOCKERS = OrderedDict([("unreadable", "no readable text"), ("restricted", "above the allowed classification"),
                        ("secret", "credentials"), ("instruction", "instructions aimed at AI"), ("personal", "personal data"),
                        ("stale", "out of date"), ("duplicate", "duplicate")])


class DocumentContext(Context):
    """Context whose personal-data inventory comes from the document text, one entry per document and type."""

    @property
    def detections(self):
        if self._detections is None:
            out: List[Detection] = []
            if TEXT in self.df.columns and DOC in self.df.columns:
                found = findings(self)
                for doc, rows in self.df.groupby(DOC, sort=False):
                    per: Dict[str, List] = {}
                    for i in rows.index:
                        for f in found.get(i, []):
                            if f.category in ts.PERSONAL: per.setdefault(f.entity, []).append((i, f))
                    for ent, hits in per.items():
                        best = max(hits, key=lambda h: _CONF.get(h[1].method, 0.5))[1]
                        chunks = len({i for i, _ in hits})
                        d = Detection(str(doc), ent, best.category, best.special, _CONF.get(best.method, 0.5), best.method,
                                      round(chunks / max(len(rows), 1), 3), None)
                        d.chunks, d.found = chunks, len(hits)          # type: ignore[attr-defined]
                        out.append(d)
            self._detections = out
        return self._detections


class DocumentReport(Report):
    """A Report for a document collection. Rows are chunks; the profile is a document inventory."""
    kind = "documents"

    # ---------------------------------------------------------------- chunk level
    def _flags(self) -> Dict[str, set]:
        return state(self.ctx).get("flags", {})

    def chunk_issues(self) -> pd.DataFrame:
        """One row per chunk: what keeps it out of the index (empty when it is ready). The text itself is not included."""
        cached = getattr(self, "_chunk_issues", None)
        if cached is not None: return cached.copy()
        df, flags, found = self.dataset.df, self._flags(), findings(self.ctx)
        rows = []
        for i in df.index:
            why = [label for key, label in BLOCKERS.items() if i in flags.get(key, ())]
            types = ts.counts(f for f in found.get(i, []) if i in flags.get(key_of(f), ()))
            rows.append({"chunk_id": chunk_label(df, i), "document": df.at[i, DOC] if DOC in df.columns else "",
                         "words": int(df.at[i, "words"]) if "words" in df.columns else len(str(df.at[i, TEXT]).split()),
                         "ready": not why, "issues": "; ".join(why), "found": ", ".join(types)})
        self._chunk_issues = pd.DataFrame(rows, columns=["chunk_id", "document", "words", "ready", "issues", "found"])
        return self._chunk_issues.copy()

    def ready_chunks(self, redact: bool = False) -> pd.DataFrame:
        """The chunks that can go into an AI index today. ``redact=True`` also keeps chunks whose only problem is
        personal data, with the values replaced by tags such as [EMAIL]."""
        df, flags, found = self.dataset.df, self._flags(), findings(self.ctx)
        block = set().union(*(flags.get(k, set()) for k in BLOCKERS if k != "personal"))
        personal = flags.get("personal", set())
        keep = [i for i in df.index if i not in block and (redact or i not in personal)]
        out = df.loc[keep].copy()
        out["redacted"] = [i in personal for i in keep]
        if redact and TEXT in out.columns:
            out[TEXT] = [ts.redact_text(df.at[i, TEXT], ("personal",), found.get(i, [])) if i in personal else df.at[i, TEXT] for i in keep]
        return out.reset_index(drop=True)

    # ---------------------------------------------------------------- Report overrides
    def summary(self):
        s = super().summary(); df = self.dataset.df
        docs = df[DOC].nunique() if DOC in df.columns else len(df)
        pii_docs = len({d.column for d in self.ctx.detections if d.confidence >= 0.5})
        ci = self.chunk_issues()
        s.update(kind="documents", documents=int(docs), chunks=int(len(df)), pii_documents=pii_docs, pii_columns=pii_docs,
                 chunks_ready=int(ci["ready"].sum()) if len(ci) else 0)
        return s

    def pii_inventory(self) -> pd.DataFrame:
        cols = ["column", "entity", "category", "special", "confidence", "method", "match_ratio", "protection", "chunks", "found"]
        rows = [{**d.as_row(), "chunks": getattr(d, "chunks", None), "found": getattr(d, "found", None)} for d in self.ctx.detections]
        out = pd.DataFrame(rows, columns=cols)
        return out.sort_values(["confidence", "chunks"], ascending=False).reset_index(drop=True) if len(out) else out

    def profile(self) -> pd.DataFrame:
        """The document inventory: one row per document, with its metadata and what was found. No document text."""
        df = self.dataset.df; ci = self.chunk_issues()
        cols = ["document", "type", "chunks", "words", "owner", "classification", "last_reviewed", "date_source",
                "personal_data", "credentials", "ai_instructions", "ready_chunks", "status"]
        if DOC not in df.columns or not len(df): return pd.DataFrame(columns=cols)
        pii: Dict[str, List[str]] = {}
        for d in self.ctx.detections: pii.setdefault(d.column, []).append(d.entity)
        rows = []; by_doc = dict(tuple(ci.groupby("document", sort=False)))
        for doc, r in df.groupby(DOC, sort=False):
            c = by_doc.get(doc, ci.iloc[0:0])
            first = r.iloc[0]
            def get(k):
                v = first.get(k) if k in r.columns else None
                return "" if v is None or (isinstance(v, float) and v != v) else v
            problems = sorted({p for x in c["issues"] for p in x.split("; ") if p}, key=list(BLOCKERS.values()).index)
            rows.append({"document": doc, "type": get("doc_type"), "chunks": len(r), "words": int(r["words"].sum()) if "words" in r.columns else "",
                         "owner": get("owner"), "classification": get("classification"), "last_reviewed": get("last_reviewed"),
                         "date_source": get("date_source"), "personal_data": ", ".join(pii.get(str(doc), [])),
                         "credentials": int(c["issues"].str.contains("credentials").sum()),
                         "ai_instructions": int(c["issues"].str.contains("instructions aimed at AI").sum()),
                         "ready_chunks": int(c["ready"].sum()),
                         "status": "ready" if not problems else "fix first: " + ", ".join(problems)})
        return pd.DataFrame(rows, columns=cols)

    def frames(self):
        base = super().frames(); out = OrderedDict()
        for k, v in base.items():
            if k == "profile":
                out["documents"] = v; out["chunks"] = self.chunk_issues()
            else:
                out[k] = v
        return out

    def to_dict(self):
        d = super().to_dict(); s = d["summary"]
        d["meta"].update(kind="documents", documents=s["documents"], chunks=s["chunks"])
        return d

    def __repr__(self):
        s = self.summary()
        return (f"DocumentReport({s['dataset']!r}: AI readiness {s['score']}/100, {s['documents']} documents, "
                f"{s['chunks_ready']}/{s['chunks']} chunks ready, {s['failed_by_severity']['critical']} critical and "
                f"{s['failed_by_severity']['high']} high failures)")


def key_of(f: ts.Finding) -> str:
    return "secret" if f.category == ts.SECRET else "instruction" if f.category == ts.INSTRUCTION else "personal"
