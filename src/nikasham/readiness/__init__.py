"""AI readiness: check documents before they feed a company chatbot, a copilot or a RAG index.

    import nikasham as nk
    rep = nk.check_documents("knowledge_base/", regions=["EU", "IN"], metadata="docs.yaml")
    rep.todo()                         # what to fix, worst first
    rep.ready_chunks(redact=True)      # what can be indexed today, personal data replaced by tags
    rep.export("ai_readiness")         # html dashboard, Excel, csv, json, markdown
"""
from __future__ import annotations

import warnings
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Union

import pandas as pd

from ..meta import load_meta
from ..privacy.packs import load_pack, packs_for_regions
from ..privacy.rules import PolicyCheck
from ..suite import Suite, evaluate
from .documents import DOC_EXT, chunk_text, load_document_meta, load_documents
from .report import DocumentContext, DocumentReport
from .rules import (DEFAULT_ALLOWED, DocAccessLevel, DocChunkSize, DocClassification, DocDuplicates, DocOwner, DocPersonalData,
                    DocPolicyCheck, DocPromptInjection, DocSecrets, DocStale, DocTextExtracted, near_duplicates)
from .textscan import Finding, redact_text, scan_text

__all__ = ["check_documents", "load_documents", "document_rules", "scan_text", "redact_text", "chunk_text", "near_duplicates",
           "DocumentReport", "Finding", "DOC_EXT"]


def document_rules(max_age_days: int = 365, allowed: Sequence[str] = DEFAULT_ALLOWED, duplicate_threshold: float = 0.85,
                   min_words: int = 20, max_words: int = 800) -> List:
    """The standard AI readiness rule set. Edit the list to drop or tune a rule, then pass it as ``rules=``."""
    return [DocTextExtracted(), DocPersonalData(), DocSecrets(), DocPromptInjection(),
            DocStale(max_age_days=max_age_days), DocDuplicates(threshold=duplicate_threshold),
            DocChunkSize(min_words=min_words, max_words=max_words),
            DocOwner(), DocClassification(), DocAccessLevel(allowed=list(allowed))]


def _name(source, given) -> str:
    if given: return given
    if isinstance(source, (str, Path)):
        p = Path(source); return (p.name if p.is_dir() else p.stem) or "documents"
    return "documents"


def check_documents(source, regions: Optional[Iterable[str]] = None, *, metadata=None, collection=None,
                    policies: Optional[Iterable[str]] = None, storage_region: Optional[str] = None,
                    max_age_days: int = 365, allowed: Sequence[str] = DEFAULT_ALLOWED, duplicate_threshold: float = 0.85,
                    chunk_words: int = 200, text_column: Optional[str] = None, rules: Optional[List] = None,
                    name: Optional[str] = None, now=None, export: Union[bool, str, Path, None] = None, quiet: bool = False,
                    live: Optional[bool] = None, history: Union[None, str, Path] = None) -> DocumentReport:
    """Check documents before they go into an AI assistant's index, and say what to fix in plain English.

    ``source``: a folder, a file, a list of files, or a DataFrame with a text column (see :func:`load_documents`).
    ``regions``: where the people in the documents live, for example ["EU", "IN"]; adds the country policy packs.
    ``metadata``: YAML file or dict with ``collection`` (name, owner, storage_region of the index ...), ``defaults``
    and ``documents`` (owner, classification, last_reviewed, review_by per document). Markdown front matter works too.
    ``allowed``: classification labels this assistant may show. ``max_age_days``: when a document counts as stale.
    ``export=True`` (or a folder) writes the dashboard, Excel, csv, json and markdown. Returns a :class:`DocumentReport`.
    """
    coll_meta, _, _ = load_document_meta(metadata)
    if isinstance(source, pd.DataFrame) and {"document", "chunk", "chunk_id", "text"} <= set(source.columns):
        df = source.copy()
    else:
        df = load_documents(source, metadata=metadata, chunk_words=chunk_words, text_column=text_column)
    meta = load_meta({**coll_meta, **(dict(collection) if isinstance(collection, dict) else {})}
                     if not hasattr(collection, "model_dump") else collection)
    from ..dataset import Dataset
    ds = Dataset(df, _name(source, name or meta.name), meta, source=str(source) if isinstance(source, (str, Path)) else "documents")
    regions = list(regions or meta.subject_regions or [])

    packs, seen = [], set()
    for p in list(policies or []):
        pk = load_pack(p)
        if pk.id not in seen: packs.append(pk); seen.add(pk.id)
    for pk in packs_for_regions(regions):
        if pk.id not in seen: packs.append(pk); seen.add(pk.id)

    ctx = DocumentContext(ds.df, ds.meta, regions, storage_region, {}, None, now)
    rule_list = list(rules) if rules is not None else document_rules(max_age_days, allowed, duplicate_threshold)
    for pk in packs:
        for spec in pk.checks:
            if spec.get("type") in ("protect", "special"): rule_list.append(DocPolicyCheck(pk, spec))
            elif spec.get("type") == "transfer": rule_list.append(PolicyCheck(pk, spec))   # where the index is stored
    results = evaluate(rule_list, ctx, ds.name, live)
    rep = DocumentReport(ds, results, ctx, packs, Suite(ds.name, rule_list, [p.id for p in packs], None))

    if history:
        try: rep.save_history(history, tag="documents")
        except OSError as e: warnings.warn(f"could not write history: {e}")
    if not quiet:
        rep.explain()
    if export:
        folder = "nikasham_ai_readiness" if export is True else export
        paths = rep.export(folder, ("html", "xlsx", "csv", "json", "md"))
        if not quiet: print(f"\nReport files in {folder}/  (open {Path(paths['html']).name} in a browser)")
    return rep
