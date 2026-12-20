# Development notes

## Map of the code
| Path | What is there |
|---|---|
| `src/nikasham/easy.py` | `check()`, `check_many()`, `Workspace`, `history()`: the simple front door |
| `src/nikasham/suite.py` | `Suite` and `run()`: the engine every entry point calls |
| `src/nikasham/usecases.py` | ready-made starting points (customers, finance, ...) and `register_use_case()` |
| `src/nikasham/plain.py` | plain-English fix hints, scorecard and summary text |
| `src/nikasham/plugins.py` | entry-point plugins |
| `src/nikasham/rules/` and `governance/` | quality and governance rules (`@register`) |
| `src/nikasham/privacy/` | personal-data detection, masking, policy packs (`packs/*.yaml`) |
| `src/nikasham/readiness/` | AI readiness for documents: loading and chunking, text scanning (`textscan.py`), `doc_*` rules, `DocumentReport`, `check_documents()` |
| `src/nikasham/report/` | `Report`, exports, charts, the dashboard (`template.html`, `dashboard.js`, `dashboard.css`) |
| `src/nikasham/live.py` | the moving progress view |
| `src/nikasham/cli.py` | the `nikasham` command |
| `tests/` | pytest suite. `test_robust.py` runs odd tables through every use case |
| `scripts/make_rules_doc.py` | generates `docs/rules.md` |

## Everyday commands
```bash
python -m pytest -q
ruff check src tests scripts
python scripts/make_rules_doc.py --check     # exits 1 if docs/rules.md is stale
```

## Rules of thumb
- Every check returns a `Result`. Do not add a second result type.
- A failure in one rule, table or display must stay local (see "Built not to break" in the architecture page).
- Personal data values must never reach a report. `Context.samples()` hides them.
- Anything in `docs/stability.md` under "What stays stable" needs a deprecation period before it changes.

## Release
1. Update `CHANGELOG.md`.
2. Raise `version` in `pyproject.toml` and `__version__` in `src/nikasham/__init__.py`.
3. Push to `main` and wait for CI to pass (Python 3.9 to 3.13, and the oldest allowed dependencies).
4. In GitHub, run **Actions > Publish > Run workflow**. It builds, tests the wheel and uploads to PyPI with trusted publishing. PyPI never accepts the same version twice.
5. Create a GitHub release and a `vX.Y.Z` tag with the changelog text.
