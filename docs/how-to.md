# Nikasham how-to guide

Step-by-step recipes for the common jobs. Each one stands on its own, so jump to the one you need. For how the pieces fit together, see [the architecture page](architecture.md).

1. [Install](#1-install)
2. [Run your first check in two minutes](#2-run-your-first-check-in-two-minutes)
3. [Check your own table](#3-check-your-own-table)
4. [Write rules for your data](#4-write-rules-for-your-data)
5. [Describe the table with metadata](#5-describe-the-table-with-metadata)
6. [Check privacy laws for your regions](#6-check-privacy-laws-for-your-regions)
7. [Read the report](#7-read-the-report)
8. [Export and share the results](#8-export-and-share-the-results)
9. [Mask personal data and re-check](#9-mask-personal-data-and-re-check)
10. [Run in Databricks, Fabric or Snowflake](#10-run-in-databricks-fabric-or-snowflake)
11. [Block bad data in CI](#11-block-bad-data-in-ci)
12. [Add your own rule](#12-add-your-own-rule)
13. [Add your own policy pack](#13-add-your-own-policy-pack)
14. [Use it with other tools](#14-use-it-with-other-tools)
15. [Troubleshooting](#15-troubleshooting)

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

## 2. Run your first check in two minutes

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

## 3. Check your own table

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

## 4. Write rules for your data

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

Rules made with a Python `lambda` (`rules.custom`) can't be written to YAML, so they are left out of the file. Put that logic in your own rule class instead (see [step 12](#12-add-your-own-rule)).

You can also write a starter file from the command line:

```bash
nikasham suggest customers.csv -o suite.yaml
```

## 5. Describe the table with metadata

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

## 6. Check privacy laws for your regions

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

## 7. Read the report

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

## 8. Export and share the results

```python
report.export("out")                                   # HTML, Excel, CSV, JSON and Markdown
report.export("out", formats=("html", "xlsx"))         # just some of them
report.to_html("customers_report.html")                # the interactive dashboard as one file
report.to_excel("customers_report.xlsx")               # sheets: Summary, Test cases, Failed rows,
                                                       # Personal data, Policies, Profile, Metadata
```

The HTML file is self-contained: open it in any browser, filter and search the checks, and print it to PDF. Values from personal-data columns are never written into any export.

## 9. Mask personal data and re-check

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

## 10. Run in Databricks, Fabric or Snowflake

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

## 11. Block bad data in CI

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

Other commands: `nikasham scan FILE` lists personal data, `nikasham packs` lists policy packs, `nikasham rules` lists every rule.

## 12. Add your own rule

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

## 13. Add your own policy pack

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

## 14. Use it with other tools

| Tool | How |
|---|---|
| Great Expectations | `suite, skipped = nk.adapters.gx.from_gx_suite("expectations.json")` and `nk.adapters.gx.to_gx_suite(suite)` |
| pandera | `suite = nk.adapters.pandera.from_pandera(schema)` |
| Microsoft Presidio | `from nikasham.adapters.presidio import PresidioDetector`, then `nk.run(df, suite, detector=PresidioDetector())`. Needs `pip install "nikasham[presidio]"` and `python -m spacy download en_core_web_sm` |
| OpenLineage (Marquez, DataHub, ...) | `event = nk.adapters.openlineage.to_openlineage(report)`, then `nk.adapters.openlineage.send(event, "http://marquez:5000/api/v1/lineage")` |

## 15. Troubleshooting

| What you see | What to do |
|---|---|
| `column 'x' not found` in a failed check | The rule names a column the table doesn't have. Check spelling and case; Snowflake column names are often upper case. |
| `rule error: ...` in a failed check | The rule raised an error, for example a bad expression. The other checks still ran. Fix the rule's parameters. |
| `storage region not declared` | Pass `storage_region=` or set `storage_region` in the metadata. |
| The score dropped after masking | Masked values can fail format rules that expected raw values (an email rule on a hashed email, for example). Drop or relax those rules for masked columns, and look at `compare()` for which checks were fixed. |
| `show()` only prints text | You're not in a notebook. Use `report.export("out")` and open the HTML file. |
| A custom lambda rule is missing from the YAML file | Lambdas can't be saved. Write a rule class instead ([step 12](#12-add-your-own-rule)). |
