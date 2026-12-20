"""AI readiness rules. They run on the chunk table from :func:`nikasham.load_documents` (one row per chunk).

Every rule returns the usual :class:`nikasham.Result`, so scores, the dashboard, Excel and the CLI gate work as for tables.
Samples name the chunk and the kind of problem, never the text.
"""
from __future__ import annotations

import re
import zlib
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from ..rules.base import Rule, register
from . import textscan as ts

TEXT, DOC = "text", "document"
DEFAULT_ALLOWED = ("public", "internal")


# ---------------------------------------------------------------- shared state per run
def state(ctx) -> Dict:
    st = getattr(ctx, "_doc_state", None)
    if st is None:
        st = {"flags": {}}
        try: ctx._doc_state = st
        except AttributeError: pass
    return st


def findings(ctx, col: str = TEXT) -> Dict[object, List[ts.Finding]]:
    """{row index: findings}, computed once per run and shared by every rule."""
    st = state(ctx); key = ("findings", col)
    if key not in st:
        st[key] = {i: ts.scan_text(t) for i, t in ctx.df[col].items()} if col in ctx.df.columns else {}
    return st[key]


def flag(ctx, name: str, rows) -> None:
    state(ctx)["flags"].setdefault(name, set()).update(rows)


def chunk_label(df: pd.DataFrame, i) -> str:
    if "chunk_id" in df.columns and isinstance(df.at[i, "chunk_id"], str): return df.at[i, "chunk_id"]
    if DOC in df.columns: return f"{df.at[i, DOC]}#{df.at[i, 'chunk'] if 'chunk' in df.columns else i}"
    return str(i)


def _docs(df: pd.DataFrame, rows) -> List[str]:
    if DOC not in df.columns: return []
    return list(dict.fromkeys(str(df.at[i, DOC]) for i in rows))


def _top(c: Dict[str, int], n: int = 4) -> str:
    items = list(c.items()); s = ", ".join(f"{k} {v}" for k, v in items[:n])
    return s + (f" and {len(items) - n} more types" if len(items) > n else "")


class DocRule(Rule):
    """Base for rules on the chunk table."""
    title = ""

    @property
    def name(self) -> str:
        return self._name or self.title or super().name

    def _need(self, ctx, *cols) -> Optional[str]:
        for c in cols:
            if c not in ctx.df.columns: return c
        return None

    def _chunk_check(self, ctx, select, flag_name: str, what: str):
        """Fail every chunk with a finding that ``select`` keeps. Shared by the personal-data, secret and instruction rules."""
        miss = self._need(ctx, self.params.get("text_column", TEXT))
        if miss: return self._missing(miss)
        df = ctx.df; found = findings(ctx, self.params.get("text_column", TEXT))
        has_text = df[self.params.get("text_column", TEXT)].fillna("").astype(str).str.strip() != ""
        considered = [i for i in df.index if has_text.get(i, False)]
        bad: Dict[object, List[ts.Finding]] = {}
        for i in considered:
            hits = [f for f in found.get(i, []) if select(f)]
            if hits: bad[i] = hits
        flag(ctx, flag_name, bad.keys())
        total, failed = len(considered), len(bad)
        rate = 1.0 if total == 0 else 1 - failed / total
        allf = [f for v in bad.values() for f in v]
        docs = _docs(df, bad.keys())
        if not total: msg = "no text to check"
        elif failed: msg = f"{failed:,} of {total:,} chunks ({(1 - rate) * 100:.1f}%) in {len(docs)} document(s) hold {what}: {_top(ts.counts(allf))}"
        else: msg = f"no {what} found in {total:,} chunks"
        samples = [{"row": chunk_label(df, i), "value": ", ".join(ts.counts(bad[i]))} for i in list(bad)[:5]]
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, samples, pass_rate=rate,
                            columns=docs, entities=ts.counts(allf))


# ---------------------------------------------------------------- privacy and security
@register
class DocPersonalData(DocRule):
    """No personal data in document text bound for an AI index (emails, phones, ID numbers, cards, labelled fields such as date of birth)."""
    type, domain, pillar, default_severity = "doc_personal_data", "privacy", "Protection", "high"
    title = "No personal data in the text"
    def evaluate(self, ctx):
        cats = set(self.params.get("categories") or ts.PERSONAL)
        return self._chunk_check(ctx, lambda f: f.category in cats, "personal", "personal data")


@register
class DocSecrets(DocRule):
    """No credentials in document text: passwords, API keys, private keys, tokens, connection strings."""
    type, domain, pillar, default_severity = "doc_secrets", "security", "Secrets", "critical"
    title = "No passwords, keys or tokens in the text"
    def evaluate(self, ctx):
        return self._chunk_check(ctx, lambda f: f.category == ts.SECRET, "secret", "credentials")


@register
class DocPromptInjection(DocRule):
    """No text that tries to instruct an AI assistant ("ignore previous instructions", chat-template tokens, invisible characters)."""
    type, domain, pillar, default_severity = "doc_prompt_injection", "security", "Prompt safety", "high"
    title = "No hidden instructions aimed at the AI"
    def evaluate(self, ctx):
        return self._chunk_check(ctx, lambda f: f.category == ts.INSTRUCTION, "instruction", "instructions aimed at an AI assistant")


@register
class DocPolicyCheck(DocRule):
    """One country-pack check applied to document text (created for you by check_documents)."""
    type, domain, pillar, default_severity = "doc_policy_check", "privacy", "Protection", "high"

    def __init__(self, pack, spec):
        self.pack, self.spec = pack, spec
        sensitive = spec["type"] == "special"
        title = "Sensitive data kept out of the AI index" if sensitive else "Personal data kept out of the AI index"
        super().__init__(None, severity=spec.get("severity", "high"), name=f"{pack.short} · {title}")
        self.pillar = "Special categories" if sensitive else "Protection"
        self.rule_id = f"{pack.id}.ai_{spec['id']}"

    def to_dict(self): return {"doc_policy_check": {"pack": self.pack.id, "check": self.spec["id"]}}

    def evaluate(self, ctx):
        cats = set(self.spec.get("categories") or [])
        r = self._chunk_check(ctx, lambda f: f.category in cats, "personal", "data this law protects")
        r.policy, r.reference = self.pack.id, self.spec.get("reference") or self.pack.reference
        return r


# ---------------------------------------------------------------- quality
def _per_document(ctx, decide) -> Tuple[List[str], Dict[str, str], List[str]]:
    """decide(doc, rows) -> None (not considered) | "" (ok) | reason. Returns (considered, {doc: reason}, unknown)."""
    df = ctx.df; considered, bad, unknown = [], {}, []
    for doc, rows in df.groupby(DOC, sort=False):
        why = decide(doc, rows)
        if why is None: unknown.append(str(doc)); continue
        considered.append(str(doc))
        if why: bad[str(doc)] = why
    return considered, bad, unknown


def _flag_docs(ctx, name: str, docs) -> None:
    flag(ctx, name, ctx.df.index[ctx.df[DOC].astype(str).isin(set(docs))])


@register
class DocStale(DocRule):
    """Documents were reviewed within max_age_days (default 365) and are not past their review_by date."""
    type, domain, pillar, default_severity = "doc_stale", "quality", "Timeliness", "medium"
    title = "Documents are up to date"
    def evaluate(self, ctx):
        miss = self._need(ctx, DOC)
        if miss: return self._missing(miss)
        max_age = int(self.params.get("max_age_days", 365)); now = pd.Timestamp(ctx.now).normalize()
        df = ctx.df

        def decide(doc, rows):
            r = rows.iloc[0]
            due = pd.to_datetime(r.get("review_by"), errors="coerce") if "review_by" in df.columns else pd.NaT
            if pd.notna(due) and due < now: return f"review was due {due.date().isoformat()}"
            seen = pd.to_datetime(r.get("last_reviewed"), errors="coerce") if "last_reviewed" in df.columns else pd.NaT
            if pd.isna(seen): return None if pd.isna(due) else ""
            age = (now - seen).days
            src = r.get("date_source") if "date_source" in df.columns else None
            if age > max_age: return f"{'file last changed' if src == 'file date' else 'last reviewed'} {seen.date().isoformat()} ({age:,} days ago)"
            return ""
        considered, bad, unknown = _per_document(ctx, decide)
        _flag_docs(ctx, "stale", bad)
        total, failed = len(considered), len(bad)
        rate = 1.0 if total == 0 else 1 - failed / total
        msg = (f"{failed} of {total} documents are out of date (older than {max_age} days or past their review date)" if failed
               else f"all {total} dated documents reviewed within {max_age} days" if total else "no document has a date to check")
        if unknown: msg += f"; {len(unknown)} without any date"
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, [{"row": d, "value": w} for d, w in list(bad.items())[:5]],
                            pass_rate=rate, columns=list(bad), undated=unknown, max_age_days=max_age)


_WORD = re.compile(r"\w+", re.U)


def _shingles(text: str, k: int = 3) -> Set[int]:
    w = _WORD.findall(text.lower())
    if len(w) < k: return {zlib.crc32(" ".join(w).encode())} if w else set()
    return {zlib.crc32(" ".join(w[i:i + k]).encode()) for i in range(len(w) - k + 1)}


def near_duplicates(texts: List[str], threshold: float = 0.85, min_words: int = 8, bands: int = 16, rows: int = 4) -> List[Tuple[int, int, float]]:
    """(earlier, later, similarity) for exact and near-duplicate texts. MinHash with banding finds candidates,
    then the exact word-shingle Jaccard similarity decides. Deterministic."""
    norm = [re.sub(r"\s+", " ", t.strip().lower()) for t in texts]
    pairs: Dict[Tuple[int, int], float] = {}
    first: Dict[str, int] = {}
    for i, t in enumerate(norm):
        if not t: continue
        if t in first: pairs[(first[t], i)] = 1.0
        else: first[t] = i
    sh = [_shingles(t) if len(t.split()) >= min_words else set() for t in norm]
    n_perm = bands * rows; rng = np.random.default_rng(1234); prime = (1 << 31) - 1     # products stay below 2**62
    a = rng.integers(1, prime, n_perm, dtype=np.int64)[:, None]; b = rng.integers(0, prime, n_perm, dtype=np.int64)[:, None]
    buckets: Dict[Tuple[int, Tuple], List[int]] = {}
    for i, s in enumerate(sh):
        if not s: continue
        x = np.fromiter(s, dtype=np.int64, count=len(s)) % prime
        sig = ((a * x + b) % prime).min(axis=1).tolist()
        for band in range(bands):
            buckets.setdefault((band, tuple(sig[band * rows:(band + 1) * rows])), []).append(i)
    for members in buckets.values():
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                i, j = members[x], members[y]
                if (i, j) in pairs: continue
                sim = len(sh[i] & sh[j]) / len(sh[i] | sh[j])
                if sim >= threshold: pairs[(i, j)] = round(sim, 3)
    return sorted((i, j, s) for (i, j), s in pairs.items())


@register
class DocDuplicates(DocRule):
    """No exact or near-duplicate chunks (word-shingle similarity of threshold or more, default 0.85), such as old copies of a policy."""
    type, domain, pillar, default_severity = "doc_duplicates", "quality", "Uniqueness", "medium"
    title = "No duplicate or near-duplicate chunks"
    def evaluate(self, ctx):
        tcol = self.params.get("text_column", TEXT)
        miss = self._need(ctx, tcol)
        if miss: return self._missing(miss)
        df = ctx.df; idx = list(df.index); texts = df[tcol].fillna("").astype(str).tolist()
        thr = float(self.params.get("threshold", 0.85))
        pairs = near_duplicates(texts, thr)
        dates = pd.to_datetime(df["last_reviewed"], errors="coerce") if "last_reviewed" in df.columns else None
        later = {}                      # {copy to drop: (copy to keep, similarity)}; the older copy is the one to drop
        for i, j, s in pairs:
            a, b = idx[i], idx[j]
            if dates is not None and pd.notna(dates[a]) and pd.notna(dates[b]) and dates[b] > dates[a]: a, b = b, a
            if b not in later and a not in later: later[b] = (a, s)
        flag(ctx, "duplicate", later.keys())
        total = sum(1 for t in texts if t.strip()); failed = len(later)
        rate = 1.0 if total == 0 else 1 - failed / total
        exact = sum(1 for _, s in later.values() if s >= 1.0)
        def note(keep, drop):
            if dates is None or DOC not in df.columns or df.at[keep, DOC] == df.at[drop, DOC]: return ""
            if pd.isna(dates[keep]) or pd.isna(dates[drop]) or dates[keep] == dates[drop]: return ""
            return " (this is the older copy)"
        samples = [{"row": chunk_label(df, j), "value": f"{'same as' if s >= 1 else f'{s:.0%} alike'} {chunk_label(df, i)}{note(i, j)}"}
                   for j, (i, s) in list(later.items())[:5]]
        doc_pairs = {tuple(sorted((str(df.at[i, DOC]), str(df.at[j, DOC])))) for j, (i, _) in later.items()} if DOC in df.columns else set()
        msg = (f"{failed:,} of {total:,} chunks repeat other text ({exact} exact, {failed - exact} near copies at {thr:.0%}+) "
               f"across {len(doc_pairs)} document pair(s)" if failed else f"no duplicate chunks among {total:,}")
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, samples, pass_rate=rate,
                            columns=_docs(df, later.keys()), pairs=[{"a": chunk_label(df, i), "b": chunk_label(df, j), "similarity": s}
                                                                   for j, (i, s) in list(later.items())[:50]])


_GARBLED = re.compile(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]")


@register
class DocTextExtracted(DocRule):
    """Every document gives readable text (not an empty file, a scanned image without a text layer, or garbled characters)."""
    type, domain, pillar, default_severity = "doc_text_extracted", "quality", "Completeness", "high"
    title = "Every document gives readable text"
    def evaluate(self, ctx):
        tcol = self.params.get("text_column", TEXT)
        miss = self._need(ctx, DOC, tcol)
        if miss: return self._missing(miss)
        min_words = int(self.params.get("min_words", 5))
        has_ext = "extraction" in ctx.df.columns

        def decide(doc, rows):
            ext = rows["extraction"].iloc[0] if has_ext else "ok"
            if isinstance(ext, str) and ext != "ok": return ext
            text = "\n".join(rows[tcol].fillna("").astype(str))
            if len(text.split()) < min_words: return "no readable text (empty, or a scanned image with no text layer)"
            bad = len(_GARBLED.findall(text)) / max(len(text), 1)
            if bad > 0.02: return f"{bad:.0%} unreadable characters (wrong encoding or a broken PDF)"
            return ""
        considered, bad, _ = _per_document(ctx, decide)
        _flag_docs(ctx, "unreadable", bad)
        total, failed = len(considered), len(bad)
        rate = 1.0 if total == 0 else 1 - failed / total
        msg = f"{failed} of {total} documents give no usable text" if failed else f"all {total} documents give readable text"
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, [{"row": d, "value": w} for d, w in list(bad.items())[:5]],
                            pass_rate=rate, columns=list(bad))


@register
class DocChunkSize(DocRule):
    """Chunks hold between min_words (default 20) and max_words (default 800) words, so retrieval gets whole thoughts."""
    type, domain, pillar, default_severity = "doc_chunk_size", "quality", "Validity", "low"
    title = "Chunks are a useful size"
    def __init__(self, column=None, *, mostly: float = 0.9, **kw):
        super().__init__(column, mostly=mostly, **kw)
    def evaluate(self, ctx):
        tcol = self.params.get("text_column", TEXT)
        miss = self._need(ctx, tcol)
        if miss: return self._missing(miss)
        lo, hi = int(self.params.get("min_words", 20)), int(self.params.get("max_words", 800))
        words = ctx.df[tcol].fillna("").astype(str).str.split().str.len()
        cons = words > 0; bad = cons & ((words < lo) | (words > hi))
        total, failed = int(cons.sum()), int(bad.sum())
        rate = 1.0 if total == 0 else 1 - failed / total
        short, long_ = int((bad & (words < lo)).sum()), int((bad & (words > hi)).sum())
        msg = (f"{failed:,} of {total:,} chunks are outside {lo} to {hi} words ({short} too short, {long_} too long)" if failed
               else f"all {total:,} chunks are {lo} to {hi} words")
        samples = [{"row": chunk_label(ctx.df, i), "value": f"{int(words[i])} words"} for i in ctx.df.index[bad.values][:5]]
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, samples, pass_rate=rate)


# ---------------------------------------------------------------- governance
def _meta_check(rule, ctx, field: str, flag_name: Optional[str], noun: str):
    miss = rule._need(ctx, DOC)
    if miss: return rule._missing(miss)
    has = field in ctx.df.columns

    def decide(doc, rows):
        v = rows[field].iloc[0] if has else None
        return "" if isinstance(v, str) and v.strip() else f"no {noun}"
    considered, bad, _ = _per_document(ctx, decide)
    if flag_name: _flag_docs(ctx, flag_name, bad)
    total, failed = len(considered), len(bad)
    rate = 1.0 if total == 0 else 1 - failed / total
    msg = f"{failed} of {total} documents have no {noun}" if failed else f"all {total} documents have an {noun}" if noun[0] in "aeiou" else f"all {total} documents have a {noun}"
    return rule._result(rate + 1e-12 >= rule.mostly, total, failed, msg, [{"row": d, "value": w} for d, w in list(bad.items())[:5]],
                        pass_rate=rate, columns=list(bad))


@register
class DocOwner(DocRule):
    """Every document names an owner who answers for its content."""
    type, domain, pillar, default_severity = "doc_owner", "governance", "Ownership & documentation", "high"
    title = "Every document has an owner"
    def evaluate(self, ctx): return _meta_check(self, ctx, "owner", None, "owner")


@register
class DocClassification(DocRule):
    """Every document carries a classification label (public, internal, confidential, restricted)."""
    type, domain, pillar, default_severity = "doc_classification", "governance", "Classification", "medium"
    title = "Every document has a classification label"
    def evaluate(self, ctx): return _meta_check(self, ctx, "classification", None, "classification label")


@register
class DocAccessLevel(DocRule):
    """No document is labelled above what the assistant may show (allowed, default public and internal)."""
    type, domain, pillar, default_severity = "doc_access_level", "governance", "Classification", "high"
    title = "Nothing above the assistant's access level"
    def evaluate(self, ctx):
        miss = self._need(ctx, DOC)
        if miss: return self._missing(miss)
        allowed = [str(a).lower() for a in (self.params.get("allowed") or DEFAULT_ALLOWED)]
        has = "classification" in ctx.df.columns

        def decide(doc, rows):
            v = rows["classification"].iloc[0] if has else None
            if not (isinstance(v, str) and v.strip()): return None
            return "" if v.strip().lower() in allowed else f"labelled {v.strip().lower()}"
        considered, bad, unknown = _per_document(ctx, decide)
        _flag_docs(ctx, "restricted", bad)
        total, failed = len(considered), len(bad)
        rate = 1.0 if total == 0 else 1 - failed / total
        msg = (f"{failed} of {total} labelled documents are above what this assistant may show ({', '.join(allowed)})" if failed
               else f"all {total} labelled documents are {', '.join(allowed)}" if total else "no document has a classification label")
        return self._result(rate + 1e-12 >= self.mostly, total, failed, msg, [{"row": d, "value": w} for d, w in list(bad.items())[:5]],
                            pass_rate=rate, columns=list(bad), allowed=allowed)
