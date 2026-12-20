# Changelog

All notable changes. Versions follow [semantic versioning](https://semver.org/); what counts as public is described in [docs/stability.md](docs/stability.md).

## 0.5.0 - 2026-12-20
- AI readiness: `nk.check_documents()` and `nikasham ai-ready` check documents before they feed a chatbot, copilot or RAG index. They read text, Markdown, HTML, PDF (`nikasham[pdf]`), CSV and JSON lines, cut them into chunks and check for personal data (reusing the checksums and country packs), credentials, prompt injection and invisible text, stale and near-duplicate content, unreadable files, and missing owners or classification labels.
- `report.ready_chunks(redact=True)` returns what can be indexed today; `report.chunk_issues()` lists what blocks each chunk. `nk.scan_text()` and `nk.redact_text()` work on any string.
- A new Security area in scores, the dashboard (Security tab) and the rule gallery. Document reports show a Documents tab and Excel sheets for documents and chunk issues, and never contain document text.
- `nk.datasets.sample_documents()` writes a synthetic knowledge base with planted problems. Docs: [AI readiness](docs/ai-readiness.md).
- A new logo and a refreshed README.

## 0.4.0 - 2026-12-19
- New simple front door: `nk.check()`, `nk.check_many()`, `nikasham check` and `nikasham use-cases`. Plain-English fix hints, `report.explain()`, `report.todo()`, `report.scorecard()`.
- Six use cases: customers, finance, healthcare, hr, orders, marketing. `register_use_case()` and entry-point plugins for your own.
- Multi-table `Workspace` with a summary, a combined to-do list and an overview export.
- Hardening: odd tables no longer break a check; large tables are checked on a repeatable sample (`max_rows`); `check_many(workers=)`; one bad table never stops a folder.
- Run history (`history=`, `nk.history()`), `report.to_llm()`, versioned JSON report schema.
- Docs: stability policy, architecture diagram, refreshed how-to. CI also tests the oldest allowed dependencies.

## 0.3.0
- Optional matplotlib charts (`nikasham[charts]`) in the dashboard, Excel and Markdown exports.
- Live progress view while checks run, in a terminal or a notebook.

## 0.2.1 and earlier
- Quality, governance and privacy rules, eight country policy packs, interactive dashboard and exports, Spark and Snowpark adapters.
