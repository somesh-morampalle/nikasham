# Nikasham architecture

This page explains how Nikasham is put together, based on the code in `src/nikasham`. The diagrams are written in [Mermaid](https://mermaid.js.org/), which GitHub draws for you.

- [The big picture](#the-big-picture)
- [What happens inside `run()`](#what-happens-inside-run)
- [Package layout](#package-layout)
- [Rules and the registry](#rules-and-the-registry)
- [Privacy: detection and policy packs](#privacy-detection-and-policy-packs)
- [Scoring](#scoring)
- [Where Nikasham runs](#where-nikasham-runs)
- [Build and release pipeline](#build-and-release-pipeline)

## The big picture

You give Nikasham a table, some rules and (optionally) metadata about the table. It runs three kinds of checks and returns one `Report` that you can view or export.

```mermaid
flowchart LR
    subgraph IN["Inputs"]
        DF["Table<br/>pandas, CSV, Parquet, JSON, Excel,<br/>Spark, Snowpark, SQL"]
        SU["Suite<br/>rules in code or YAML"]
        ME["Metadata<br/>owner, retention, regions,<br/>column classification"]
        RG["Regions<br/>where people live,<br/>where data is stored"]
    end

    subgraph CORE["nikasham.run()"]
        DS["Dataset"]
        CTX["Context<br/>data + metadata + regions<br/>+ personal-data scan"]
        Q["Quality rules<br/>8 pillars"]
        G["Governance baseline<br/>basic / standard / strict"]
        P["Policy pack checks<br/>GDPR, DPDP, CCPA, ..."]
    end

    subgraph OUT["Report"]
        SC["Score 0-100<br/>by domain, pillar, policy"]
        TB["Test-case table<br/>failed rows, PII inventory,<br/>policy matrix, profile"]
        EX["Dashboard and exports<br/>HTML, Excel, CSV, JSON, Markdown,<br/>OpenLineage"]
    end

    DF --> DS
    ME --> DS
    DS --> CTX
    RG --> CTX
    SU --> Q
    CTX --> Q
    CTX --> G
    CTX --> P
    Q --> SC
    G --> SC
    P --> SC
    SC --> TB --> EX
```

Every check produces the same `Result` record (`model.py`), whether it is a quality rule, a governance rule or a clause from a privacy law. That is why one report, one score and one Excel sheet can hold all three.

## What happens inside `run()`

`suite.run()` in `suite.py` is the single entry point that the Python API and the command line both use.

```mermaid
sequenceDiagram
    autonumber
    actor U as You
    participant R as run()
    participant D as Dataset
    participant K as Policy packs
    participant C as Context
    participant X as Each rule
    participant P as Report

    U->>R: run(data, suite, metadata, regions, storage_region)
    R->>D: wrap DataFrame and load metadata (pydantic AssetMeta)
    R->>K: load packs named in the suite or policies=
    R->>K: add packs that apply to regions (EU -> GDPR, IN -> DPDP, ...)
    R->>C: build Context(df, meta, regions, storage_region, references)
    R->>R: rules = suite rules + governance baseline + one PolicyCheck per pack clause
    loop for every rule
        R->>X: evaluate(ctx)
        X->>C: read data, metadata, ctx.detections (personal-data scan runs once, on first use)
        X-->>R: Result (passed, pass rate, failing samples)
        Note over R,X: if a rule raises an error it becomes a failed Result,<br/>so one broken rule never hides the others
    end
    R->>P: Report(dataset, results, context, packs, suite)
    P-->>U: score, tables, show(), export()
```

Points worth knowing:

- **Personal data is scanned lazily.** `Context.detections` calls `privacy.detect.scan()` the first time any rule needs it, then reuses the answer.
- **Personal data never appears in a report.** `Context.samples()` replaces values from personal-data columns with `[hidden: personal data]` before they are stored as failing-row samples.
- **Duplicate rule ids are numbered.** Two `not_null("email")` rules become `not_null(email)` and `not_null(email)#2`.
- **Spark and Snowpark tables are sampled.** `Dataset.from_spark()` and `Dataset.from_snowpark()` pull up to 100,000 rows (by default) into pandas. Checks run on that sample, and the report records the full row count.

## Package layout

```mermaid
flowchart TB
    INIT["nikasham/__init__.py<br/>public API: run, Suite, Dataset, rules,<br/>scan_pii, mask, protect, catalog, show"]

    subgraph CORE["Core"]
        SUITE["suite.py<br/>Suite, run()"]
        DATASET["dataset.py<br/>Dataset.from_path / from_spark /<br/>from_snowpark / from_sql"]
        META["meta.py<br/>AssetMeta, ColumnMeta (pydantic)"]
        CONTEXT["context.py<br/>Context shared by all rules"]
        MODEL["model.py<br/>Result, pillars, severities, weights"]
        SUGGEST["suggest.py<br/>suggest_rules(df)"]
        CATALOG["catalog.py<br/>catalog() of every rule"]
        CLI["cli.py<br/>nikasham run / scan / suggest / packs / rules"]
        SAMPLE["datasets.py<br/>sample_customers(), SAMPLE_METADATA"]
    end

    subgraph RULES["rules/"]
        BASE["base.py<br/>Rule, RowRule, REGISTRY, register"]
        QUAL["quality.py<br/>27 quality rules, PSI / KS drift"]
    end

    subgraph GOV["governance/"]
        GRULES["rules.py<br/>metadata, docs, naming,<br/>retention, contract, lineage"]
        BASEL["baseline.py<br/>basic / standard / strict sets"]
    end

    subgraph PRIV["privacy/"]
        DETECT["detect.py<br/>value + name detection,<br/>Luhn, Verhoeff, IBAN checks"]
        MASK["masking.py<br/>mask(), protect()"]
        PACKS["packs.py + packs/*.yaml<br/>8 country policy packs"]
        REGIONS["regions.py<br/>cloud region -> country -> area"]
        PRULES["rules.py<br/>PolicyCheck, pii_protected, no_pii"]
    end

    subgraph REP["report/"]
        REPORT["report.py<br/>Report: scores, tables, compare()"]
        EXPORTS["exports.py<br/>HTML, Excel, CSV, JSON, Markdown"]
        NB["notebook.py<br/>show() per platform"]
        UI["template.html, dashboard.js,<br/>dashboard.css"]
    end

    subgraph AD["adapters/"]
        GX["gx.py<br/>Great Expectations"]
        PA["pandera.py"]
        PR["presidio.py<br/>PresidioDetector"]
        OL["openlineage.py"]
    end

    INIT --> SUITE & DATASET & SUGGEST & CATALOG & REPORT & MASK & DETECT
    CLI --> SUITE
    SUITE --> DATASET & CONTEXT & BASE & BASEL & PACKS & PRULES & REPORT
    DATASET --> META
    CONTEXT --> DETECT
    QUAL --> BASE
    GRULES --> BASE
    PRULES --> BASE
    BASEL --> GRULES
    PACKS --> REGIONS
    PRULES --> REGIONS
    BASE --> MODEL
    REPORT --> EXPORTS & NB
    EXPORTS --> UI
    GX & PA --> SUITE
    PR --> DETECT
    OL --> REPORT
```

Only pandas, NumPy, SciPy, PyYAML, pydantic, Jinja2 and openpyxl are required. Presidio, pandera, PySpark and Snowpark are optional extras that are imported only when you use them.

## Rules and the registry

A rule is a small class with a `type` name, a `domain` (quality, governance or privacy), a `pillar`, a default severity and an `evaluate(ctx)` method that returns a `Result`.

```mermaid
classDiagram
    class Rule {
        type
        domain
        pillar
        default_severity
        column
        severity
        mostly
        evaluate(ctx) Result
        to_dict() dict
    }
    class RowRule {
        check(df, ctx) passed_rows, considered_rows
        evaluate(ctx) Result
    }
    class PolicyCheck {
        pack
        spec
        _protect / _special / _require_metadata
        _retention / _transfer / _minors
    }
    class Result {
        rule_id
        name
        domain
        pillar
        severity
        passed
        pass_rate
        threshold
        message
        policy
        reference
        samples
    }
    Rule <|-- RowRule
    Rule <|-- PolicyCheck
    Rule <|-- Freshness
    Rule <|-- RequireMetadata
    RowRule <|-- NotNull
    RowRule <|-- Unique
    RowRule <|-- Between
    Rule ..> Result : returns
```

- `@register` adds a rule class to `REGISTRY` under its `type`. That is how `Suite.from_yaml()` turns `- not_null: {column: email}` back into a rule.
- `RowRule` handles the counting for you. You return which rows pass and which rows count; it applies `mostly` (the share of rows that must pass) and collects a few failing rows.
- The built-in rules are available as `nikasham.rules.<type>`, for example `nikasham.rules.not_null("email")`. Run `nikasham.catalog()` or `nikasham rules` for the full list.

## Privacy: detection and policy packs

```mermaid
flowchart LR
    subgraph DET["Find personal data (privacy/detect.py)"]
        V["Values<br/>regex + checksums<br/>(Luhn, Verhoeff, IBAN)"]
        N["Column names<br/>email, dob, aadhaar, ..."]
        PRS["Optional Presidio NLP<br/>names and places in free text"]
        PROT["Already protected?<br/>masked, hashed, tokenized,<br/>or declared in metadata"]
    end

    subgraph PACK["Policy pack (YAML)"]
        AP["applies_to<br/>EU, IN, US-CA, ..."]
        CK["checks<br/>protect, special,<br/>require_metadata, retention,<br/>transfer, minors"]
    end

    REG["regions=['EU','IN']"] --> AP
    SR["storage_region='eastus'"] --> TR["transfer check<br/>cloud region -> country -> area"]
    V & N & PRS --> DTS["Detections<br/>column, entity, category,<br/>confidence, protection"]
    PROT --> DTS
    DTS --> CK
    AP --> CK
    CK --> TR
    CK --> RES["One Result per clause,<br/>with the legal reference"]
```

Each pack is a YAML file in `privacy/packs/` with an `id`, the regions it `applies_to` and a list of `checks`. The six check types are implemented once in `privacy/rules.py` (`PolicyCheck`), so adding a law is a matter of writing YAML, not code. You can pass your own pack as a dict or a YAML path with `policies=[...]`.

The packs are starting points, not legal advice.

## Scoring

```mermaid
flowchart LR
    R1["Result: pass rate 1.00<br/>severity critical (weight 5)"] --> W
    R2["Result: pass rate 0.80<br/>severity high (weight 3)"] --> W
    R3["Result: pass rate 0.50<br/>severity low (weight 1)"] --> W
    W["Weighted average<br/>(5x1.00 + 3x0.80 + 1x0.50) / 9"] --> S["Score 87.8 / 100"]
    S --> D1["by domain"]
    S --> D2["by quality pillar"]
    S --> D3["by policy pack"]
```

- The score is the severity-weighted average of each check's pass rate: critical 5, high 3, medium 2, low 1.
- `report.passed` is `True` only when no high or critical check failed. The command line uses the same idea for `--fail-on-severity`.
- Because the score uses pass rates, a fix that turns several small failures into fewer, more serious ones can move the score in a surprising direction. Look at `report.failures()` and `report.compare(previous)` as well as the number.

## Where Nikasham runs

```mermaid
flowchart TB
    subgraph NB["Notebooks"]
        DBX["Databricks<br/>Dataset.from_spark(...)<br/>show() uses displayHTML"]
        FAB["Microsoft Fabric<br/>Dataset.from_spark(...)<br/>show() uses displayHTML"]
        SNO["Snowflake notebooks<br/>Dataset.from_snowpark(...)<br/>show() uses Streamlit components"]
        JUP["Jupyter / VS Code<br/>pandas DataFrame<br/>show() uses an isolated iframe"]
    end

    subgraph AUTO["Automation"]
        CLI2["Command line<br/>nikasham run data.csv --suite suite.yaml"]
        CI["CI pipeline<br/>exit code 1 blocks the merge"]
    end

    LIB(("nikasham<br/>library"))
    DBX & FAB & SNO & JUP --> LIB
    CLI2 --> LIB
    CI --> CLI2
    LIB --> FILES["Report files<br/>HTML, Excel, CSV, JSON, Markdown"]
    LIB --> OLN["OpenLineage endpoint<br/>Marquez, DataHub, ..."]
```

`report/notebook.py` detects the environment: a `displayHTML` function means Databricks or Fabric (told apart by `DATABRICKS_RUNTIME_VERSION`), Snowpark plus Streamlit means a Snowflake notebook, any other IPython kernel means Jupyter. Outside a notebook, `show()` prints the summary and asks you to export instead.

## Build and release pipeline

```mermaid
flowchart LR
    PUSH["Push or pull request<br/>to main"] --> CI["CI workflow<br/>pytest on Python 3.9 - 3.13"]
    RUN["Run the Publish workflow<br/>by hand in GitHub Actions"] --> B["Build sdist and wheel<br/>twine check, test the wheel"]
    B --> PUB["Upload to PyPI<br/>trusted publishing,<br/>no stored token"]
    PUB --> PIP["pip install nikasham"]
```

To release a new version, raise `version` in `pyproject.toml` and `__version__` in `src/nikasham/__init__.py`, push, then run **Actions > Publish > Run workflow**. PyPI never accepts the same version number twice.
