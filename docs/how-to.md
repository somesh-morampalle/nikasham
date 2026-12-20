# Nikasham how-to guide

Step-by-step recipes for the common jobs. Each one stands on its own, so jump to the one you need. For how the pieces fit together, see [the architecture page](architecture.md).

1. [Install](#1-install)
2. [The easy way: one line](#2-the-easy-way-one-line)
3. [Check a whole folder](#3-check-a-whole-folder)
4. [Run your first check in two minutes](#4-run-your-first-check-in-two-minutes)
5. [Check your own table](#5-check-your-own-table)
6. [Write rules for your data](#6-write-rules-for-your-data)
7. [Describe the table with metadata](#7-describe-the-table-with-metadata)
8. [Check privacy laws for your regions](#8-check-privacy-laws-for-your-regions)
9. [Read the report](#9-read-the-report)
10. [Export and share the results](#10-export-and-share-the-results)
11. [Mask personal data and re-check](#11-mask-personal-data-and-re-check)
12. [Run in Databricks, Fabric or Snowflake](#12-run-in-databricks-fabric-or-snowflake)
13. [Block bad data in CI](#13-block-bad-data-in-ci)
14. [Add your own rule](#14-add-your-own-rule)
15. [Add your own policy pack](#15-add-your-own-policy-pack)
16. [Use it with other tools](#16-use-it-with-other-tools)
17. [Big tables, trends, plugins and AI assistants](#17-big-tables-trends-plugins-and-ai-assistants)
18. [Check documents before they feed an AI assistant](#18-check-documents-before-they-feed-an-ai-assistant)
19. [Troubleshooting](#19-troubleshooting)

## 1. Install

```bash
pip install nikasham
```

Optional extras:

```bash
pip install "nikasham[presidio]"   # NLP detection of names and places in free text
pip install "nikasham[pandera]"    # import pandera schemas
pip install "nikasham[spark]"      # PySpark, if your environment doesn't already have it
pip install "nikasham[snowflake]"  # Snowpark, if your environment doesn't already have it
```

Nikasham needs Python 3.9 or newer. Check the install with:

```bash
nikasham --help
```

## 2. The easy way: one line

You don't need to write rules to get started. `check()` learns sensible rules from your table, adds the ones for your use case, runs the governance and privacy checks, and prints what to fix first.

```python
import nikasham as nk

nk.check("customers.csv")                                  # a file: csv, parquet, xlsx, json
nk.check(df, use_case="customers", regions=["EU"])         # a DataFrame, with a starting point
nk.check(df, use_case="customers", regions=["EU"], export="report")   # also writes the report files
```

The same from the command line:

```bash
nikasham check customers.csv --use-case customers --regions EU --out report
```

You see the trust score, a plain grade, and the top problems, each with why it fails and how to fix it. `check()` returns the full `Report`, so you can go further:

| You want | Use |
|---|---|
| The short version again | `report.explain()` |
| Every problem as a to-do list, worst first | `report.todo()` |
| Simple metrics for the table, with Good, Watch or Poor | `report.scorecard()` |
| The interactive dashboard | `report.show()` |

**Use cases** are ready-made starting points. List them with `nk.use_cases()` or `nikasham use-cases`: `customers`, `finance`, `healthcare` (adds the HIPAA pack), `hr`, `orders` and `marketing`. They look for columns by name, for example an order id that must be unique or a quantity of at least 1, so open the report to see which rules were added. A use case's rule replaces a learned rule for the same column.

Governance scores stay low until you describe the table (owner, description, retention). That is [step 7](#7-describe-the-table-with-metadata). Privacy packs are a starting point, not legal advice.

## 3. Check a whole folder

```python
ws = nk.check_many("data/", regions=["EU"], export="reports")
ws.summary()      # one row per table: rows, score, quality, governance, privacy, failed, critical
ws.todo()         # every problem across all tables, worst first
ws["orders"]      # the full report for one table
```

```bash
nikasham check data/ --regions EU --out reports --fail-under 80
```

- Each table's use case is guessed from its file and column names (`use_case="auto"`). Pass one name for all tables, or a dict such as `{"orders": "orders", "staff": "hr"}`.
- A table that can't be read is listed with the reason. The others still run.
- `export` writes a sub-folder per table (html, xlsx, csv, json, md) and an overview at the top: `index.html`, `summary.xlsx` (one sheet per table), `summary.csv` and `to_do.csv`.
- You can also pass a dict `{"name": DataFrame or path}` instead of a folder.

## 4. Run your first check in two minutes

Nikasham ships a sample customer table with deliberate problems, so you can see a full report before touching your own data.

```python
import nikasham as nk

df = nk.datasets.sample_customers()          # 500 rows with planted problems
meta = nk.datasets.SAMPLE_METADATA           # owner, retention, regions, ...

report = nk.run(df, nk.suggest_rules(df), metadata=meta,
                regions=["EU", "IN"], storage_region="eastus")
report                                       # one-line summary and top failures
report.show()                                # interactive dashboard (in a notebook)
```

`suggest_rules(df)` looks at the columns and proposes a starter set of quality rules. `regions=["EU", "IN"]` turns on the GDPR and DPDP policy packs. `storage_region="eastus"` tells the cross-border check where the data sits.

## 5. Check your own table

From a file (CSV, TSV, Parquet, JSON, JSON Lines or Excel):

```python
ds = nk.Dataset.from_path("customers.csv")
report = nk.run(ds, nk.suggest_rules(ds.df))
```

From a pandas DataFrame you already have:

```python
report = nk.run(df, nk.suggest_rules(df), name="customers")
```

From a database (any DB-API or SQLAlchemy connection):

```python
ds = nk.Dataset.from_sql("SELECT * FROM customers", connection, name="customers")
```

## 6. Write rules for your data

Start from the suggestions, then add what you know about the data.

```python
suite = nk.suggest_rules(df, "orders")
suite.add(
    nk.rules.unique("order_id", severity="critical"),
    nk.rules.between("amount", min=0, max=50_000, mostly=0.99),   # 99% of rows must pass
    nk.rules.freshness("updated_at", max_age="24h"),
    nk.rules.expression(expr="quantity * unit_price == amount"),
    nk.rules.custom(lambda d: d.country.str.len() == 2, name="ISO country code"),
)
```

Or build a suite from scratch:

```python
suite = nk.Suite("orders", [
    nk.rules.not_null("order_id"),
    nk.rules.unique("order_id", severity="critical"),
    nk.rules.in_set("status", values=["open", "paid", "cancelled"]),
])
```

Every rule takes:

- `severity`: `low`, `medium` (the usual default), `high` or `critical`. Higher severities weigh more in the score.
- `mostly`: the share of rows that must pass, from 0 to 1. The default is 1, meaning every row.
- `name`: a friendlier name for the report.

See every built-in rule, with its pillar and description:

```python
nk.catalog()
```

**Save rules to YAML** so they live in version control:

```python
suite.to_yaml("orders_suite.yaml")
suite = nk.Suite.from_yaml("orders_suite.yaml")
```

Rules made with a Python `lambda` (`rules.custom`) can't be written to YAML, so they are left out of the file. Put that logic in your own rule class instead (see [step 14](#14-add-your-own-rule)).

You can also write a starter file from the command line:

```bash
nikasham suggest customers.csv -o suite.yaml
```

## 7. Describe the table with metadata

Governance checks and several privacy checks read metadata: who owns the table, how long it is kept, where it lives and how each column is classified. Pass it as a dict or a YAML file.

```yaml
# customers_meta.yaml
asset:
  name: customers
  owner: data-platform@example.com
  steward: jane.doe@example.com
  description: Customer master
  retention_days: 1095
  lawful_basis: consent
  storage_region: centralindia
  subject_regions: [IN]
  subject_key: customer_id
columns:
  email:
    description: Contact email
    classification: confidential
    protection: hashed
```

```python
report = nk.run(df, suite, metadata="customers_meta.yaml")
```

Pick how strict the governance checks are:

| Level | Checks |
|---|---|
| `basic` | owner and description |
| `standard` (default) | basic, plus personal-data columns classified, retention declared, at least 50% of columns described, naming convention |
| `strict` | standard, plus steward, domain, classification and source system, upstream lineage, data contract match, at least 90% of columns described |

```python
report = nk.run(df, suite, metadata=meta, governance="strict")   # or None to skip governance
```

## 8. Check privacy laws for your regions

Tell Nikasham where the people in the data live (`regions`) and where the data is stored (`storage_region`). It picks the matching policy packs.

```python
report = nk.run(df, suite, metadata=meta, regions=["DE", "IN", "US-CA"], storage_region="eu-west-1")
```

| You pass | Pack switched on |
|---|---|
| `EU`, `EEA` or a member country such as `DE`, `FR` | `gdpr` |
| `GB`, `UK` | `uk_gdpr` |
| `US-CA` | `ccpa` |
| `US-HIPAA` | `hipaa` |
| `IN` | `dpdp` |
| `SG` | `pdpa_sg` |
| `BR` | `lgpd` |
| `CA` | `pipeda` |

Name packs directly instead with `policies=["gdpr", "dpdp"]`. List them with `nikasham packs`.

Storage regions can be country codes or cloud regions such as `eastus`, `eu-west-1`, `uksouth` or `centralindia`.

Find the personal data on its own, without running any rules:

```python
for d in nk.scan_pii(df):
    print(d.column, d.entity, d.category, round(d.confidence, 2), d.protection)
```

The packs are starting points, not legal advice. Have your privacy counsel review them.

## 9. Read the report

```python
report.score             # 0-100, severity-weighted
report.passed            # False if any high or critical check failed
report.summary()         # scores by domain, pillar and policy; failures by severity
report.failures()        # only the failed checks
report.table             # every check: your test-case list
report.pii_inventory()   # personal data found, per column
report.policy_matrix()   # each policy clause and whether it passed
report.profile()         # column profile: types, nulls, distinct values
```

Compare two runs, for example before and after a fix:

```python
before = nk.run(df, suite, metadata=meta)
after = nk.run(fixed_df, suite, metadata=meta)
after.compare(before)    # score change, new failures, fixed checks, still failing
```

## 10. Export and share the results

```python
report.export("out")                                   # HTML, Excel, CSV, JSON and Markdown
report.export("out", formats=("html", "xlsx"))         # just some of them
report.to_html("customers_report.html")                # the interactive dashboard as one file
report.to_excel("customers_report.xlsx")               # sheets: Summary, Test cases, Failed rows,
                                                       # Personal data, Policies, Profile, Metadata
```

The HTML file is self-contained: open it in any browser, filter and search the checks, and print it to PDF. Values from personal-data columns are never written into any export.

## 11. Mask personal data and re-check

Mask everything Nikasham detects, with a sensible strategy per type of data:

```python
safe = nk.protect(df, salt="use-a-secret-from-your-vault")
```

Or choose per column:

```python
safe = nk.mask(df, {"email": "partial", "phone": "hash", "dob": "generalize", "aadhaar_number": "drop"})
```

Strategies: `redact`, `partial`, `hash`, `tokenize`, `generalize`, `null`, `drop`. Every column you name must exist in the table.

Then run the same checks again and compare. Masked, hashed and tokenized values are recognised as protected on the next run.

```python
after = nk.run(safe, suite, metadata=meta, regions=["EU", "IN"], storage_region="eastus")
after.compare(report)
```

Keep the salt secret and stable: the same salt gives the same hash, so joins on hashed keys keep working.

## 12. Run in Databricks, Fabric or Snowflake

**Databricks or Microsoft Fabric notebook**

```python
%pip install nikasham
```

```python
import nikasham as nk

ds = nk.Dataset.from_spark(spark.table("main.sales.customers"), name="customers",
                           sample_rows=100_000, metadata=meta)
report = nk.run(ds, suite, regions=["EU"], storage_region="westeurope")
report.show()
```

**Snowflake notebook**

Add `nikasham` from the notebook's package picker, then:

```python
import nikasham as nk
from snowflake.snowpark.context import get_active_session

session = get_active_session()
ds = nk.Dataset.from_snowpark(session.table("SALES.PUBLIC.CUSTOMERS"), name="customers", sample_rows=100_000)
report = nk.run(ds, suite)
report.show()
```

Large tables are sampled into pandas (100,000 rows by default) and the report shows the full row count. Raise `sample_rows` if you need more coverage. Checks that need every row, like exact uniqueness across billions of rows, are not pushed down to the engine yet.

## 13. Block bad data in CI

The command line returns exit code 1 when a gate fails, so any CI system can stop a bad load or merge.

```bash
nikasham run data/customers.csv \
  --suite suite.yaml --meta meta.yaml \
  --regions EU,IN --storage-region eastus \
  --out report \
  --fail-on-severity critical        # fail if any critical check fails
  # or: --fail-under 85              # fail if the score is below 85
```

A GitHub Actions job that runs the gate and keeps the report:

```yaml
name: Data quality gate
on: [pull_request]
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install nikasham
      - run: nikasham run data/customers.csv --suite suite.yaml --meta meta.yaml --out report --fail-on-severity critical
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: nikasham-report
          path: report/
```

For a quick gate without a rule file, use `nikasham check data/customers.csv --fail-under 85`.

Other commands: `nikasham scan FILE` lists personal data, `nikasham packs` lists policy packs, `nikasham rules` lists every rule, `nikasham use-cases` lists the starting points.

## 14. Add your own rule

Subclass `RowRule` for a row-by-row check. Return which rows pass, and optionally which rows count.

```python
from nikasham.rules import RowRule, register

@register
class PositiveQuantity(RowRule):
    type = "positive_quantity"        # the name used in YAML
    pillar = "Validity"
    default_severity = "high"

    def check(self, df, ctx):
        passed = df[self.column] > 0
        return passed, None           # None = every row counts

suite.add(PositiveQuantity("quantity"))
```

Because of `@register`, the rule can be saved to and loaded from YAML (`- positive_quantity: {column: quantity}`), as long as the class is imported before `Suite.from_yaml()` runs.

For a check on the whole table rather than each row, subclass `Rule`, implement `evaluate(self, ctx)` and return `self._result(passed, total, failed, message)`. `ctx.df` is the data, `ctx.meta` the metadata and `ctx.detections` the personal data found.

## 15. Add your own policy pack

A pack is a dict or YAML file with the regions it applies to and a list of checks. The check types are `protect`, `special`, `require_metadata`, `retention`, `transfer` and `minors`; copy one of the built-in files in `src/nikasham/privacy/packs/` as a template.

```python
company_policy = {
    "id": "company",
    "name": "Company data policy",
    "applies_to": ["INTERNAL"],
    "checks": [
        {"id": "owner", "type": "require_metadata", "title": "Owner and steward declared",
         "fields": ["owner", "steward"], "severity": "high"},
        {"id": "keep", "type": "retention", "title": "Kept for at most 2 years",
         "max_days": 730, "severity": "medium"},
    ],
}

report = nk.run(df, suite, metadata=meta, policies=[company_policy])   # or policies=["company_policy.yaml"]
```

## 16. Use it with other tools

| Tool | How |
|---|---|
| Great Expectations | `suite, skipped = nk.adapters.gx.from_gx_suite("expectations.json")` and `nk.adapters.gx.to_gx_suite(suite)` |
| pandera | `suite = nk.adapters.pandera.from_pandera(schema)` |
| Microsoft Presidio | `from nikasham.adapters.presidio import PresidioDetector`, then `nk.run(df, suite, detector=PresidioDetector())`. Needs `pip install "nikasham[presidio]"` and `python -m spacy download en_core_web_sm` |
| OpenLineage (Marquez, DataHub, ...) | `event = nk.adapters.openlineage.to_openlineage(report)`, then `nk.adapters.openlineage.send(event, "http://marquez:5000/api/v1/lineage")` |

## 17. Big tables, trends, plugins and AI assistants

**Big tables.** `check()` checks a random sample of up to 500,000 rows. The seed is fixed, so the same data gives the same score, and the report says it was sampled. Change the limit with `max_rows=`, or check every row with `max_rows=None`. For many tables, `check_many(..., workers=4)` checks them side by side.

**Trends.** Record each run and see the change since the last one:

```python
nk.check("customers.csv", history="runs.jsonl")     # prints "Since the last run: +3.2 (71.8 -> 75.0)"
nk.history("runs.jsonl")                            # every run as a table, ready to plot
```

**Your own use case.**

```python
nk.register_use_case(nk.UseCase(
    id="claims", title="Insurance claims", for_tables="Claims", checks="A unique claim id",
    build=lambda df: [nk.rules.unique("claim_id", severity="critical")], governance="basic"))
nk.check("claims.csv", "claims")
```

To share rules or use cases as a package, declare entry points in its `pyproject.toml`. The format is in [stability and extending](stability.md#extending).

**AI assistants.** `report.to_llm()` returns the scores and the to-do list as compact JSON lines to paste into an assistant or an agent.

**What stays stable.** See [stability and extending](stability.md) for the public surface, the deprecation policy and the report schema version.

## 18. Check documents before they feed an AI assistant

Point the AI readiness check at the folder your chatbot or RAG index reads:

```python
import nikasham as nk

folder = nk.datasets.sample_documents("acme_helpdesk_docs")     # or your own folder of .md, .txt, .html, .pdf, .csv
rep = nk.check_documents(folder, regions=["IN", "EU"], metadata=folder + "/nikasham-docs.yaml")
rep.profile()                       # one row per document: owner, label, personal data found, status
rep.ready_chunks(redact=True)       # what you can index today
rep.export("ai_readiness")          # dashboard, Excel, csv, json, markdown
```

Give each document an owner, a classification and a review date in its front matter or in one metadata file, and set the
labels the assistant may show with `allowed=["public", "internal"]`. In CI, `nikasham ai-ready docs/ --fail-on-severity critical`
fails the build while credentials or sensitive data remain. Everything else, including the metadata format and the limits, is in
[AI readiness](ai-readiness.md).

## 19. Troubleshooting

| What you see | What to do |
|---|---|
| `column 'x' not found` in a failed check | The rule names a column the table doesn't have. Check spelling and case; Snowflake column names are often upper case. |
| `rule error: ...` in a failed check | The rule raised an error, for example a bad expression. The other checks still ran. Fix the rule's parameters. |
| `storage region not declared` | Pass `storage_region=` or set `storage_region` in the metadata. |
| The score dropped after masking | Masked values can fail format rules that expected raw values (an email rule on a hashed email, for example). Drop or relax those rules for masked columns, and look at `compare()` for which checks were fixed. |
| `show()` only prints text | You're not in a notebook. Use `report.export("out")` and open the HTML file. |
| A custom lambda rule is missing from the YAML file | Lambdas can't be saved. Write a rule class instead ([step 14](#14-add-your-own-rule)). |
