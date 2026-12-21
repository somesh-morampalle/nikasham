<p align="center"><img src="https://raw.githubusercontent.com/somesh-morampalle/nikasham/main/docs/img/logo.svg" alt="Nikasham: trusted data, ready for AI" width="440"></p>

<p align="center">
<a href="https://pypi.org/project/nikasham/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nikasham"></a>
<a href="https://pypi.org/project/nikasham/"><img alt="Python versions" src="https://img.shields.io/pypi/pyversions/nikasham"></a>
<a href="https://pypi.org/project/nikasham/"><img alt="Downloads per month" src="https://img.shields.io/pypi/dm/nikasham"></a>
<a href="https://github.com/somesh-morampalle/nikasham/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/somesh-morampalle/nikasham/ci.yml?branch=main&label=CI"></a>
<a href="https://github.com/somesh-morampalle/nikasham/blob/main/LICENSE"><img alt="License: MIT" src="https://img.shields.io/pypi/l/nikasham"></a>
<a href="https://docs.astral.sh/ruff/"><img alt="Ruff" src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json"></a>
</p>

# Nikasham

**Data quality, governance and privacy checks in one small Python library, for tables and for the documents behind your AI assistants.** Point it at a table, get a score, a plain-language report, an interactive dashboard and an Excel list of test cases. It runs in Jupyter-style notebooks or on your laptop, and has adapters for Spark and Snowpark tables. It has not yet been tested on live Databricks, Microsoft Fabric or Snowflake.

*Nikasham* comes from the Sanskrit *nikasha*, the touchstone that jewellers rub gold against to test it. Nikasham does that for your data and for the documents your AI assistants learn from: one call, one score, and a list of what to fix first.

## About Nikasham

- **Simple first.** `nk.check("customers.csv")` needs no setup. It learns rules from the data, adds ones for your use case, and tells you the few problems that matter, each with a hint on how to fix it.
- **Quality, governance and privacy in one score.** 27 quality rules, 7 governance rules, personal-data checks against 8 country policy packs, and 11 AI readiness rules for documents. See the [rule gallery](docs/rules.md).
- **AI readiness for documents.** `nk.check_documents("kb/")` checks a knowledge base before it feeds a chatbot or RAG index: personal data, passwords and keys, hidden instructions aimed at the AI, stale and duplicate content, missing owners and labels. See [AI readiness](docs/ai-readiness.md).
- **Reports people will open.** An interactive dashboard, an Excel list of test cases, CSV, JSON, Markdown and optional charts.
- **Built not to break.** Odd tables, one broken rule or one bad table never stop a run.
- **Yours to extend.** Add rules, use cases and policy packs in code or as plugins.

![Nikasham architecture at a glance](https://raw.githubusercontent.com/somesh-morampalle/nikasham/main/docs/img/nikasham-architecture.png)

How it fits together: your data goes through one front door into an engine of quality, governance and privacy checks, and comes out as a score, a fix-first list, a dashboard and files. [More detail](https://github.com/somesh-morampalle/nikasham/blob/main/docs/architecture.md).

## Quick start: three commands

```bash
pip install nikasham
nikasham check customers.csv --use-case customers --regions EU --out report
nikasham check data/ --out reports        # a whole folder: one report per table plus an overview
```

Or in Python, one line:

```python
import nikasham as nk

nk.check("customers.csv")                                     # score, grade and what to fix first
nk.check(df, use_case="customers", regions=["EU"], export=True)  # with a starting point, writes report files
nk.check_many("data/", export="reports")                      # every table in a folder
```

`check` learns sensible rules from your data, adds the ones for your use case, runs governance and privacy checks, and prints the few problems that matter, each with a hint on how to fix it. Nothing to configure.

| You want | Use |
|---|---|
| The short version | `report.explain()` |
| A to-do list of every problem, worst first | `report.todo()` |
| Simple metrics for one table | `report.scorecard()` |
| One row per table across a folder | `workspace.summary()` |
| Files to share | `export=True` or `workspace.export("reports")` (html, xlsx, csv, json, md; a folder also gets `index.html`, `summary.xlsx`, `to_do.csv`) |
| Starting points | `nk.use_cases()` or `nikasham use-cases` |

Use cases: `customers`, `finance`, `healthcare` (adds the HIPAA pack), `hr`, `orders`, `marketing`. They look for columns by name, such as an order id that must be unique or a quantity that must be at least 1, so check the report to see which rules were added. A folder is matched to use cases by file and column names (`use_case="auto"`).

Scores come from your data and the metadata you give. Privacy packs are a starting point, not legal advice.

### Built to keep working
- **Won't stop on odd data:** empty tables, duplicate or numeric column names, list cells and infinities are handled, and one broken rule or one bad table never stops the rest.
- **Big tables:** checks a repeatable random sample (`max_rows`, default 500,000) and says so. `check_many(..., workers=4)` checks tables side by side. A 3-million-row customer table took about 7 seconds on a 2-core machine.
- **Extendable:** `nk.register_use_case(...)`, or a plugin package with entry points. See [stability and extending](https://github.com/somesh-morampalle/nikasham/blob/main/docs/stability.md).
- **Trend and AI-ready:** `history="runs.jsonl"` shows the change since the last run. `report.to_llm()` gives an assistant a compact summary.
- **Stable:** a versioned JSON report schema, a deprecation policy, and CI on Python 3.9 to 3.13 including the oldest allowed dependencies.

### AI readiness: documents before they feed a chatbot

A company assistant repeats whatever its documents say. Check them first:

```python
rep = nk.check_documents("knowledge_base/", regions=["IN", "EU"], metadata="nikasham-docs.yaml")
rep.ready_chunks(redact=True)      # the chunks you can index today, personal data replaced by [EMAIL], [PHONE] ...
```

```bash
nikasham ai-ready knowledge_base/ --regions IN,EU --fail-on-severity critical --ready-chunks ready.jsonl --redact
```

```text
nikasham · AI readiness · acme-helpdesk (12 documents, 12 chunks, 5 ready to index)
AI readiness score 81.7 / 100 · Not ready: critical problems
  1. [critical] Passwords, keys or tokens in the documents
     1 of 11 chunks (9.1%) in 1 document(s) hold credentials: PASSWORD 1, AWS_ACCESS_KEY 1
  2. [critical] GDPR · Sensitive data kept out of the AI index (Art. 9)
  ...
```

It reads text, Markdown, HTML, PDF and CSV, checks for personal data (with the same checksums and country packs as for tables), credentials, prompt injection and invisible text, stale and near-duplicate content, unreadable files, and missing owners or classification labels. The dashboard, Excel and JSON reports name documents and chunks but never contain their text. The worked example on synthetic data is in [docs/ai-readiness.md](https://github.com/somesh-morampalle/nikasham/blob/main/docs/ai-readiness.md).

### More control

Everything above sits on top of the full API:

```python
report = nk.run(df, nk.suggest_rules(df),
                regions=["EU", "IN"],          # where your data subjects live -> picks GDPR and DPDP
                storage_region="eastus")       # where the data sits -> cross-border check
report.show()                                   # interactive dashboard in the notebook
report.export("out")                            # html, xlsx, csv, json, md
```

## Documentation
- **[Rule gallery](https://github.com/somesh-morampalle/nikasham/blob/main/docs/rules.md):** every built-in rule and policy pack, generated from the code.
- **[AI readiness](https://github.com/somesh-morampalle/nikasham/blob/main/docs/ai-readiness.md):** check documents before they feed a chatbot or RAG index, with a worked example.
- **[How-to guide](https://github.com/somesh-morampalle/nikasham/blob/main/docs/how-to.md):** step-by-step recipes, from a first run to CI gates, notebooks, custom rules and custom policy packs.
- **[Stability and extending](https://github.com/somesh-morampalle/nikasham/blob/main/docs/stability.md):** what stays stable, the deprecation policy, plugins and custom use cases.
- **[Architecture](https://github.com/somesh-morampalle/nikasham/blob/main/docs/architecture.md):** diagrams of how `run()` works, the package layout, privacy checks, scoring and where Nikasham runs.
- **[Quickstart notebook](https://github.com/somesh-morampalle/nikasham/blob/main/examples/quickstart.ipynb):** the whole flow on sample data.
- **[End-to-end notebook](https://github.com/somesh-morampalle/nikasham/blob/main/examples/end_to_end.ipynb):** a longer walkthrough from a messy file to a fixed one: checks, privacy, use cases, custom rules, reports and comparing before and after.

## Install
```bash
pip install nikasham                      # core
pip install "nikasham[presidio]"          # + Microsoft Presidio for names/places in free text
pip install "nikasham[pandera]"           # + import pandera schemas
pip install "nikasham[charts]"            # + matplotlib charts in reports
pip install "nikasham[pdf]"               # + read PDF files in the AI readiness check
```
In Databricks / Fabric: `%pip install nikasham`. In Snowflake notebooks add `nikasham` from the package picker.

## What you get
| Output | How |
|---|---|
| Interactive dashboard (filters, search, sort, drill-down to failing rows, dark mode, print to PDF) | `report.show()` or `report.to_html("r.html")` |
| Test-case table | `report.table` (a DataFrame), Excel sheet "Test cases" |
| Excel workbook (summary, test cases, failed rows, personal data, policies, profile) | `report.to_excel("r.xlsx")` |
| CSVs, JSON, Markdown | `report.export("out", formats=("csv","json","md"))` |
| Lineage-friendly output | `nikasham.adapters.openlineage.to_openlineage(report)` |

Personal data is never printed in a report: failing-row samples from personal-data columns are hidden.

## Data quality: eight pillars, one function per rule
| Pillar | Rules |
|---|---|
| Completeness | `not_null`, `not_empty`, `required_columns`, `row_count_between` |
| Uniqueness | `unique` (single or composite), `no_duplicate_rows` |
| Validity | `regex`, `format` (email, phone, url, uuid, ipv4, pincode_in, zip_us, postcode_uk, iso_date), `in_set`, `length_between`, `dtype`, `date_format`, `custom` |
| Accuracy | `between`, `outliers` (IQR / z-score), `matches_reference`, `mean_between` |
| Consistency | `column_compare`, `conditional`, `expression`, `consistent_format`, `schema_match` |
| Timeliness | `freshness`, `no_future_dates` |
| Integrity | `foreign_key`, `primary_key` |
| Stability | `drift` (PSI or KS against a reference dataset) |

```python
suite = nk.Suite("orders", [
    nk.rules.not_null("order_id"),
    nk.rules.unique("order_id", severity="critical"),
    nk.rules.between("amount", min=0, max=50_000, mostly=0.99),    # 99% of rows must pass
    nk.rules.freshness("updated_at", max_age="24h"),
    nk.rules.expression(expr="quantity * unit_price == amount"),
    nk.rules.custom(lambda d: d.country.str.len() == 2, name="ISO country code"),
])
```
Rules can live in YAML (`suite.to_yaml()`, `Suite.from_yaml(...)`), and `suggest_rules(df)` writes a starter file.

## Governance
`run(..., governance="basic" | "standard" | "strict")` checks ownership, descriptions, classification of personal-data columns, retention, column documentation, naming, lineage and data contracts, from the metadata you provide:
```python
meta = {"owner": "data-platform@acme.com", "description": "Customer master", "retention_days": 1095,
        "lawful_basis": "consent", "storage_region": "centralindia", "subject_regions": ["IN"], "subject_key": "customer_id",
        "columns": {"email": {"description": "Contact", "classification": "confidential", "protection": "hashed"}}}
report = nk.run(df, suite, metadata=meta)
```

## Privacy and country policies
`nk.scan_pii(df)` finds personal data from values (with Luhn, Verhoeff and IBAN checksums) and column names. Policy packs then test it:

| Pack | Applies when regions include | What it checks |
|---|---|---|
| `gdpr` | EU, EEA or any member country (`DE`, `FR`...) | protection of identifiers, special categories (Art. 9), accountability fields, retention, cross-border destination (adequacy / safeguards), under-16s |
| `uk_gdpr` | `GB`, `UK` | same shape, UK adequacy list and UK-US data bridge |
| `ccpa` | `US-CA` | sensitive personal information, retention disclosure, opt-out flag |
| `hipaa` | `US-HIPAA` | Safe Harbor identifiers, health data protection |
| `dpdp` | `IN` | safeguards, consent record, erasure key, retention, under-18s, transfer review |
| `pdpa_sg` | `SG` | protection, consent, retention, transfer limitation |
| `lgpd` | `BR` | legal basis, sensitive data (Art. 11), under-18s, international transfer |
| `pipeda` | `CA` | safeguards, consent, retention, accountability for transfers |

Storage regions can be country codes or cloud regions (`eu-west-1`, `eastus`, `uksouth`, `centralindia`...). Add your own pack with a dict or YAML file (`policies=[my_pack]`). Packs are **starting points, not legal advice**; adequacy lists and thresholds change, so have counsel review them.

Fix what the report finds:
```python
safe = nk.protect(df, salt="<secret>")                       # masks every detected personal-data column sensibly
safe = nk.mask(df, {"email": "partial", "phone": "hash", "dob": "generalize", "ssn": "drop"})
```
Strategies: `redact`, `partial`, `hash`, `tokenize`, `generalize`, `null`, `drop`. Masked, hashed and tokenized values are recognised as protected on the next run.

## Notebooks
```python
# Databricks / Fabric
ds = nk.Dataset.from_spark(spark.table("main.sales.customers"), sample_rows=100_000, metadata=meta)
report = nk.run(ds, suite, regions=["EU"], storage_region="westeurope"); report.show()

# Snowflake notebook (Snowpark)
ds = nk.Dataset.from_snowpark(session.table("SALES.PUBLIC.CUSTOMERS"), sample_rows=100_000)
report = nk.run(ds, suite); report.show()
```
`show()` picks the right display for the environment (`displayHTML` in Databricks and Fabric, Streamlit components in Snowflake, an isolated iframe in Jupyter).

## Charts
With `nikasham[charts]` installed, reports gain charts drawn by matplotlib. Without it everything else works as before.
```python
report.plot("overview")                    # also: domains, pillars, policies, severity, nulls
report.plot("compare", previous=last_run)  # before and after
report.save_charts("charts/", fmt="png")   # png, svg or pdf
report.export("out/", formats=("html", "xlsx", "md", "charts"))
```
The HTML dashboard gets a Charts tab (vector images that follow dark mode), the Excel file gets a Charts sheet, and the Markdown report links the images.

## Live progress
In a terminal or Jupyter, `nk.run(...)` shows a moving bar, a running trust score and one cell per check, red for a failure.
It turns itself off in CI, in pipes and on Databricks and Snowflake, where output cannot be redrawn.
`live=False` or `NIKASHAM_LIVE=0` switches it off, and `live=True` forces it on in a terminal.
A short pause between checks (`pace`, 0.03 s, never more than 1.5 s in total) makes the movement visible. Set `pace=0` to remove it.

## Works with other open-source tools
| Project | How |
|---|---|
| pandas, NumPy, SciPy | data model, statistics, KS test |
| Pydantic | validated asset metadata |
| Jinja2 + openpyxl | HTML and Excel reports |
| Great Expectations | `adapters.gx.from_gx_suite(...)` / `to_gx_suite(...)` |
| pandera | `adapters.pandera.from_pandera(schema)` |
| Microsoft Presidio | `run(..., detector=PresidioDetector())` adds NLP detection of names and places |
| OpenLineage | `adapters.openlineage.to_openlineage(report)` emits data-quality facets |
| PySpark, Snowpark | `Dataset.from_spark`, `Dataset.from_snowpark` |

## Browse rules and track progress
```python
nk.catalog()                      # every built-in rule by domain and pillar
before = nk.run(df, suite)
after = nk.run(fixed_df, suite)
after.compare(before)             # score change, new failures, fixed checks
```

## Command line
```bash
nikasham check customers.csv --use-case customers --regions EU --out report   # easiest
nikasham check data/ --out reports --fail-under 80
nikasham use-cases
nikasham scan customers.csv
nikasham suggest customers.csv -o suite.yaml
nikasham run customers.csv --suite suite.yaml --meta meta.yaml --regions EU,IN --storage-region eastus --out report --fail-on-severity critical
nikasham ai-ready knowledge_base/ --meta nikasham-docs.yaml --regions IN --fail-on-severity critical --out ai_report
nikasham packs
nikasham rules
```
Exit code 1 makes it a CI gate (`check --fail-under`, `run --fail-under`, `run --fail-on-severity`, `ai-ready --fail-on-severity`).

## Limits
- Spark and Snowflake tables are **sampled into pandas** (default 100,000 rows). Checks that need every row (exact uniqueness across billions of rows) are not pushed down to the engine yet.
- Personal-data detection is best effort. Review the inventory and declare protections in metadata.
- In documents, names and addresses in running prose are found only when labelled ("Patient name: ..."), and prompt-injection checks catch known phrasings and hidden characters, not every possible wording.
- Policy packs encode common obligations that can be tested on data and metadata. Organisational duties (DPO, breach notices, DPIAs) cannot be checked from a table.
- Tested on Python 3.9 to 3.13 with pandas 2.3 and 3.x. pandas 1.5 is supported by design but not tested yet.

## Support policy

Nikasham is tested in CI on Python 3.9 to 3.13, with the newest dependencies and with the oldest versions `pyproject.toml` allows (pandas 1.5, numpy 1.23). What stays stable between releases, and how things are deprecated, is in [docs/stability.md](docs/stability.md). Spark, Snowpark, Databricks, Fabric and Snowflake support is not yet tested on live platforms.

## Get support

1. **Bugs and feature requests:** [GitHub issues](https://github.com/somesh-morampalle/nikasham/issues). Please use the templates and never paste real personal data.
2. **Questions and ideas:** [GitHub Discussions](https://github.com/somesh-morampalle/nikasham/discussions), once enabled for the repository. Until then, open an issue.
3. **Security problems:** report them privately. See [SECURITY.md](SECURITY.md).

## Contribute

Pull requests are welcome: fixes, rules, use cases, country policy packs and docs. Start with [CONTRIBUTING.md](CONTRIBUTING.md), and see [DEVELOPMENT.md](DEVELOPMENT.md) for a map of the code. Changes are listed in the [changelog](CHANGELOG.md).

## Code of conduct

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Cite

If Nikasham helps your work, see [CITATION.cff](CITATION.cff) (GitHub's "Cite this repository" button uses it).

## License

MIT. See [LICENSE](LICENSE).
