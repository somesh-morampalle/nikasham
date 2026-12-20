"""Load documents (text, Markdown, HTML, PDF, CSV, JSON lines) and cut them into chunks, the way a RAG index would.

One row per chunk, with the document's metadata alongside. The text itself stays in your session: reports only
ever show document names, chunk numbers and the kinds of problem found.
"""
from __future__ import annotations

import datetime as dt
import re
import warnings
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

import pandas as pd
import yaml

TEXT_EXT = (".txt", ".md", ".markdown", ".rst", ".html", ".htm")
TABLE_EXT = (".csv", ".tsv", ".jsonl", ".json")
DOC_EXT = TEXT_EXT + (".pdf",) + TABLE_EXT
COLUMNS = ["document", "chunk", "chunk_id", "text", "words", "owner", "classification", "last_reviewed", "review_by",
           "modified", "date_source", "doc_type", "extraction", "source", "title"]

# metadata keys people actually use, mapped to the ones Nikasham reads
_ALIASES = {
    "owner": ("owner", "document_owner", "content_owner", "maintainer", "steward"),
    "classification": ("classification", "sensitivity", "confidentiality", "data_classification", "label"),
    "last_reviewed": ("last_reviewed", "reviewed", "reviewed_on", "last_updated", "updated", "updated_at", "modified", "date"),
    "review_by": ("review_by", "next_review", "review_date", "expires", "valid_until", "expiry"),
    "title": ("title", "name", "subject"),
}
_TEXT_COLS = ("text", "content", "body", "answer", "chunk", "passage", "page_content")
_NAME_COLS = ("document", "doc_id", "id", "title", "source", "path", "url")


# ---------------------------------------------------------------- reading
class _Html(HTMLParser):
    def __init__(self):
        super().__init__(); self.out: List[str] = []; self._skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self._skip += 1
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3", "h4", "tr", "section"): self.out.append("\n\n" if tag != "br" else "\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip: self._skip -= 1
    def handle_data(self, data):
        if not self._skip: self.out.append(data)
    def handle_comment(self, data):   # comments are invisible to readers but not to a chatbot: keep them
        self.out.append(" <!--" + data + "--> ")


def html_to_text(html: str) -> str:
    p = _Html(); p.feed(html); p.close()
    return re.sub(r"[ \t]+", " ", "".join(p.out))


def split_front_matter(text: str) -> Tuple[Dict[str, Any], str]:
    """'---\\nowner: x\\n---\\nbody' -> ({'owner': 'x'}, 'body'). Invalid YAML is left in the text."""
    m = re.match(r"\A\ufeff?---[ \t]*\r?\n(.*?)\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", text, re.S)
    if not m: return {}, text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return {}, text
    return (meta, text[m.end():]) if isinstance(meta, dict) else ({}, text)


def _read_pdf(path: Path) -> Tuple[str, str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", "needs pypdf to read PDF files: pip install 'nikasham[pdf]'"
    try:
        pages = [(pg.extract_text() or "") for pg in PdfReader(str(path)).pages]
    except Exception as e:  # a damaged PDF must not stop the other documents
        return "", f"could not read: {type(e).__name__}"
    return "\n\n".join(pages), "ok"


def _date(v) -> Optional[str]:
    if v is None or (isinstance(v, float) and v != v): return None
    if isinstance(v, (dt.date, dt.datetime, pd.Timestamp)): return pd.Timestamp(v).date().isoformat()
    try:
        t = pd.to_datetime(str(v), errors="coerce")
    except (ValueError, TypeError):
        return None
    return None if pd.isna(t) else t.date().isoformat()


def _norm_meta(raw: Dict[str, Any]) -> Dict[str, Any]:
    low = {str(k).strip().lower().replace(" ", "_").replace("-", "_"): v for k, v in (raw or {}).items()}
    out: Dict[str, Any] = {}
    for key, names in _ALIASES.items():
        for n in names:
            v = low.get(n)
            if v is not None and str(v).strip() and not (isinstance(v, float) and v != v):
                out[key] = v; break
    for key in ("last_reviewed", "review_by"):
        if key in out: out[key] = _date(out[key])
    for key in ("owner", "classification", "title"):
        if key in out: out[key] = str(out[key]).strip()
    if "classification" in out: out["classification"] = out["classification"].lower()
    return out


# ---------------------------------------------------------------- chunking
def chunk_text(text: str, chunk_words: int = 200) -> List[str]:
    """Split on blank lines, then pack paragraphs into chunks of about ``chunk_words`` words.
    A paragraph longer than 1.5 chunks is cut on sentence ends. A short tail joins the chunk before it."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    pieces: List[str] = []
    for p in paras:
        if len(p.split()) <= chunk_words * 1.5:
            pieces.append(p); continue
        cur: List[str] = []
        for s in re.split(r"(?<=[.!?])\s+", p):
            if cur and len(" ".join(cur + [s]).split()) > chunk_words:
                pieces.append(" ".join(cur)); cur = []
            words = s.split()
            while len(words) > chunk_words * 1.5:                  # no sentence ends at all
                pieces.append(" ".join(words[:chunk_words])); words = words[chunk_words:]
            cur.append(" ".join(words))
        if cur: pieces.append(" ".join(cur))
    chunks: List[str] = []
    for p in pieces:
        if chunks and len(chunks[-1].split()) + len(p.split()) <= chunk_words:
            chunks[-1] = chunks[-1] + "\n\n" + p
        else:
            chunks.append(p)
    if len(chunks) > 1 and len(chunks[-1].split()) < chunk_words / 4:
        tail = chunks.pop(); chunks[-1] = chunks[-1] + "\n\n" + tail
    return chunks


# ---------------------------------------------------------------- metadata file
def load_document_meta(src) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Read a metadata file or dict: {collection: {...}, defaults: {...}, documents: {name: {...}}}.
    Returns (collection, defaults, per-document)."""
    if src is None: return {}, {}, {}
    if isinstance(src, (str, Path)):
        data = yaml.safe_load(Path(src).read_text(encoding="utf-8")) or {}
    else:
        data = dict(src)
    if not isinstance(data, dict): raise ValueError("document metadata must be a mapping")
    if not ({"collection", "defaults", "documents"} & set(data)):       # a bare {document: {...}} mapping
        data = {"documents": data}
    docs = {str(k).replace("\\", "/"): (v or {}) for k, v in (data.get("documents") or {}).items()}
    return dict(data.get("collection") or {}), dict(data.get("defaults") or {}), docs


def _lookup(docs: Dict[str, Dict[str, Any]], name: str) -> Dict[str, Any]:
    if name in docs: return docs[name]
    base = name.split("#")[0]
    if base in docs: return docs[base]
    tail = base.rsplit("/", 1)[-1]
    return docs.get(tail, {})


# ---------------------------------------------------------------- loading
def _files(source) -> Tuple[List[Path], Optional[Path]]:
    p = Path(source)
    if p.is_file(): return [p], p.parent
    if not p.is_dir(): raise FileNotFoundError(f"{source} is not a file or folder")
    files = sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in DOC_EXT
                   and not any(part.startswith(".") for part in f.relative_to(p).parts))
    if not files: raise ValueError(f"no documents ({', '.join(DOC_EXT)}) found in {source}")
    return files, p


def _table_records(path: Path, text_column: Optional[str]) -> List[Tuple[str, str, Dict[str, Any]]]:
    if path.suffix.lower() in (".csv", ".tsv"):
        df = pd.read_csv(path, sep="\t" if path.suffix.lower() == ".tsv" else ",", dtype=str, keep_default_na=False)
    else:
        df = pd.read_json(path, lines=path.suffix.lower() == ".jsonl", dtype=False)
    return _frame_records(df, text_column, path.name)


def _frame_records(df: pd.DataFrame, text_column: Optional[str], prefix: str) -> List[Tuple[str, str, Dict[str, Any]]]:
    cols = {str(c).lower(): c for c in df.columns}
    tcol = text_column if text_column in df.columns else next((cols[c] for c in _TEXT_COLS if c in cols), None)
    if tcol is None:
        raise ValueError(f"{prefix}: no text column found; name one with text_column= (looked for {', '.join(_TEXT_COLS)})")
    ncol = next((cols[c] for c in _NAME_COLS if c in cols and cols[c] != tcol), None) or \
        next((c for c in df.columns if str(c).lower().endswith("_id") and c != tcol), None)
    out = []
    for i, row in enumerate(df.to_dict("records")):
        label = str(row[ncol]) if ncol is not None and str(row.get(ncol, "")).strip() else f"row{i + 1}"
        name = f"{prefix}#{label}" if prefix else label
        meta = {k: v for k, v in row.items() if k != tcol}
        val = row.get(tcol)
        out.append((name, "" if val is None or (isinstance(val, float) and val != val) else str(val), meta))
    return out


def load_documents(source, *, metadata=None, chunk_words: int = 200, text_column: Optional[str] = None) -> pd.DataFrame:
    """Read documents and return one row per chunk, ready for :func:`nikasham.check_documents`.

    ``source``: a file, a folder (read recursively; hidden folders are skipped), a list of files, a DataFrame with a
    text column (one row per document or per chunk), or a list of dicts.
    Text files: .txt .md .rst .html. PDF needs ``pip install 'nikasham[pdf]'``. In .csv / .jsonl / .json each row is one document.
    ``metadata``: a YAML file or dict with ``collection``, ``defaults`` and ``documents`` (per document: owner,
    classification, last_reviewed, review_by). Markdown front matter is read too and wins over the file.
    Each document is cut into chunks of about ``chunk_words`` words. A DataFrame that already has a ``chunk``
    column is kept as it is, so you can check the exact chunks your index holds.
    """
    _, defaults, docs_meta = load_document_meta(metadata)
    records: List[Dict[str, Any]] = []

    def add(name: str, text: str, meta: Dict[str, Any], *, doc_type: str, extraction: str, source: str,
            modified: Optional[str], prechunked: bool = False, chunk_no: Optional[int] = None):
        m = {**_norm_meta(defaults), **_norm_meta(_lookup(docs_meta, name)), **_norm_meta(meta)}
        reviewed = m.get("last_reviewed")
        date_source = "metadata" if reviewed else ("file date" if modified else None)
        if prechunked: chunks = [text]
        else: chunks = chunk_text(text, chunk_words) or [""]
        for i, c in enumerate(chunks):
            n = chunk_no if chunk_no is not None else i + 1
            records.append({"document": name, "chunk": n, "chunk_id": f"{name}#{n}" if "#" not in name else f"{name}/{n}",
                            "text": c, "words": len(c.split()), "owner": m.get("owner"), "classification": m.get("classification"),
                            "last_reviewed": reviewed or modified, "review_by": m.get("review_by"), "modified": modified,
                            "date_source": date_source, "doc_type": doc_type, "extraction": extraction, "source": source,
                            "title": m.get("title")})

    if isinstance(source, pd.DataFrame) or (isinstance(source, list) and source and isinstance(source[0], dict)):
        df = source if isinstance(source, pd.DataFrame) else pd.DataFrame(source)
        cols = {str(c).lower(): c for c in df.columns}
        has_chunks = "chunk" in cols and "document" in cols and (text_column or next((c for c in _TEXT_COLS if c in cols and c != "chunk"), None))
        if has_chunks:
            tcol = text_column or cols[next(c for c in _TEXT_COLS if c in cols and c != "chunk")]
            for row in df.to_dict("records"):
                meta = {k: v for k, v in row.items() if k not in (tcol, cols["document"], cols["chunk"])}
                val = row.get(tcol)
                add(str(row[cols["document"]]), "" if val is None or (isinstance(val, float) and val != val) else str(val), meta,
                    doc_type="table", extraction="ok", source="dataframe", modified=None, prechunked=True, chunk_no=int(row[cols["chunk"]]))
        else:
            for name, text, meta in _frame_records(df, text_column, ""):
                add(name, text, meta, doc_type="table", extraction="ok", source="dataframe", modified=None)
        return _frame(records)

    paths: List[Path]; root: Optional[Path]
    if isinstance(source, (list, tuple)):
        paths, root = [Path(x) for x in source], None
    else:
        paths, root = _files(source)
    unread = []
    for path in paths:
        name = path.relative_to(root).as_posix() if root is not None and root in path.parents else path.as_posix()
        try:
            modified = dt.datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
        except OSError:
            modified = None
        ext = path.suffix.lower()
        if ext in TABLE_EXT:
            try:
                for rname, text, meta in _table_records(path, text_column):
                    add(rname.replace(path.name, name, 1), text, meta, doc_type=ext[1:], extraction="ok", source=str(path), modified=modified)
            except (ValueError, OSError) as e:
                add(name, "", {}, doc_type=ext[1:], extraction=f"could not read: {e}", source=str(path), modified=modified); unread.append(name)
            continue
        if ext == ".pdf":
            text, status = _read_pdf(path); meta: Dict[str, Any] = {}
        elif ext in TEXT_EXT:
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                add(name, "", {}, doc_type=ext[1:], extraction=f"could not read: {e}", source=str(path), modified=modified); unread.append(name)
                continue
            meta, raw = split_front_matter(raw)
            text, status = (html_to_text(raw) if ext in (".html", ".htm") else raw), "ok"
        else:
            raise ValueError(f"unsupported document type {ext}; supported: {', '.join(DOC_EXT)}")
        if status != "ok": unread.append(name)
        add(name, text, meta, doc_type=ext[1:], extraction=status, source=str(path), modified=modified)
    if unread:
        warnings.warn(f"{len(unread)} document(s) could not be read; they are listed in the report: {', '.join(unread[:5])}")
    return _frame(records)


def _frame(records: List[Dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(records, columns=COLUMNS)
    return df.astype({"chunk": "int64", "words": "int64"}) if len(df) else df


def documents_of(df: pd.DataFrame, doc_col: str = "document") -> Iterable[Tuple[str, pd.DataFrame]]:
    return df.groupby(doc_col, sort=False) if doc_col in df.columns else []


SourceLike = Union[str, Path, List, pd.DataFrame]
