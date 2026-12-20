# Stability and extending Nikasham

What you can rely on, what can change, and how to extend the library without forking it.

## What stays stable
These are the public surface. They change only with a deprecation period (below).

- Functions exported from `nikasham`: `check`, `check_many`, `run`, `suggest_rules`, `use_cases`, `mask`, `protect`, `scan_pii`, `catalog`, `history`, and the classes `Dataset`, `Suite`, `Report`, `Workspace`.
- The `Report` methods: `score`, `summary()`, `table`, `failures()`, `todo()`, `scorecard()`, `explain()`, `to_dict/json/html/markdown/excel`, `export()`.
- The command line: `nikasham check | run | scan | suggest | packs | rules | use-cases` and their options. Exit code 1 means a failed gate, 2 means bad input.
- The JSON report. `meta.schema_version` is `"1"`. New fields can appear without a version change. A field is removed or changes meaning only with a new schema version.
- Rule ids such as `unique(customer_id)` and policy ids such as `gdpr.protect`.

## What can change
- The wording of messages and fix hints.
- The exact score for the same data when rules are added or tuned. Pin a version, or track `nk.history()`, if you compare scores across upgrades.
- Anything not listed above, including everything inside underscore-prefixed modules.
- The contents of country policy packs, which follow changes in the law. They are a starting point, not legal advice.
- The AI readiness feature (`check_documents`, `load_documents`, `scan_text`, `redact_text`, `nikasham ai-ready` and the `doc_*` rules) is new. Its names, defaults and patterns may change in a minor release until it is listed above.

## Deprecation policy
A feature that goes away is first kept for at least two minor releases, emits a `DeprecationWarning` that names the replacement, and is listed in the release notes. Breaking changes ship only in a new major version.

## Behaviours that are guaranteed
- One broken rule never stops a run. It is reported as a failed check with the error text.
- `check()` accepts odd tables (empty, duplicate or numeric column names, list or dict cells, a MultiIndex, infinities). The test suite runs every use case against such tables.
- `check_many()` never stops for one bad table. It lists the table with the reason.
- A display problem in the live view never fails a run.
- Big tables are checked on a random sample with a fixed seed, so the same data gives the same score, and the report says it was sampled. `max_rows=None` checks every row.
- A plugin that fails to load is skipped with a warning.

## Supported versions
Python 3.9 to 3.13, pandas 1.5 and newer, numpy 1.23 and newer. CI runs the tests on every Python version, on the newest dependencies, and on the oldest dependency versions that `pyproject.toml` allows.

## Extending
Add your own use case in code:

```python
import nikasham as nk

nk.register_use_case(nk.UseCase(
    id="claims", title="Insurance claims", for_tables="Claims", checks="A unique claim id",
    build=lambda df: [nk.rules.unique("claim_id", severity="critical")], governance="basic"))
nk.check("claims.csv", "claims")
```

Or ship a package that adds rules and use cases, with entry points in its `pyproject.toml`:

```toml
[project.entry-points."nikasham.rules"]
my_rules = "my_pkg.rules"          # importing the module registers its rules

[project.entry-points."nikasham.use_cases"]
claims = "my_pkg.cases:claims"     # a UseCase, or a function returning one or a list
```

Custom rules use `@nk.rules.register`. Custom policy packs are YAML files (`nk.load_pack("my_pack.yaml")`).

## Track the trend
```python
nk.check("customers.csv", history="runs.jsonl")   # prints the change since the last run
nk.history("runs.jsonl")                          # every run as a table
```

## For AI assistants
`report.to_llm()` returns the scores and the to-do list as compact JSON lines, ready to paste into an assistant or an agent.
