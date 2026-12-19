# Nikasham architecture

This page explains how Nikasham is put together, based on the code in `src/nikasham`. The diagrams are written in [Mermaid](https://mermaid.js.org/), which GitHub draws for you.

- [At a glance](#at-a-glance)
- [The big picture](#the-big-picture)
- [What happens inside `run()`](#what-happens-inside-run)
- [Package layout](#package-layout)
- [Rules and the registry](#rules-and-the-registry)
- [Privacy: detection and policy packs](#privacy-detection-and-policy-packs)
- [Scoring](#scoring)
- [Built not to break](#built-not-to-break)
- [Extending](#extending)
- [Where Nikasham runs](#where-nikasham-runs)
- [Build and release pipeline](#build-and-release-pipeline)

## At a glance

![Nikasham architecture at a glance: your data goes through one front door into an engine of quality, governance and privacy checks, and comes out as a score, a fix-first list, a dashboard and files](img/nikasham-architecture.svg)

Four steps. Your table goes in (1). One front door, `check()`, `check_many()` or `nikasham check`, learns rules from the data, adds your use case and picks the privacy laws for your regions (2). The engine runs quality, governance and privacy checks, and every check returns the same `Result` record, so one score covers all three (3). You get a score, a fix-first list in plain English, a dashboard and files to share (4). The rest of this page shows what is inside each box. The PNG version is [here](img/nikasham-architecture.png).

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

    FD["Front door<br/>check() / check_many()<br/>learns rules, adds use case"]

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
        PL["Plain English<br/>explain(), todo(), scorecard()"]
        EX["Dashboard and exports<br/>HTML, Excel, CSV, JSON, Markdown,<br/>charts, OpenLineage"]
    end

    DF --> FD
    FD --> SU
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
    SC --> PL
```

Every check produces the same `Result` record (`model.py`), whether it is a quality rule, a governance rule or a clause from a privacy law. That is why one report, one score and one Excel sheet can hold all three.

## What happens inside `run()`

`suite.run()` in `suite.py` is the engine that everything uses. `check()` and `nikasham check` prepare the suite and then call it. The full command and the Python API call it directly.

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
    INIT["nikasham/__init__.py<br/>public API: check, check_many, run, Suite,<br/>Dataset, rules, scan_pii, mask, protect,<br/>catalog, use_cases, show"]

    subgraph CORE["Core"]
        SUITE["suite.py<br/>Suite, run()"]
        DATASET["dataset.py<br/>Dataset.from_path / from_spark /<br/>from_snowpark / from_sql<br/>sanitize() for odd tables"]
        META["meta.py<br/>AssetMeta, ColumnMeta (pydantic)"]
        CONTEXT["context.py<br/>Context shared by all rules"]
        MODEL["model.py<br/>Result, pillars, severities, weights"]
        SUGGEST["suggest.py<br/>suggest_rules(df)"]
        CATALOG["catalog.py<br/>catalog() of every rule"]
        EASY["easy.py<br/>check(), check_many(), Workspace, history()"]
        USEC["usecases.py<br/>customers, finance, healthcare,<br/>hr, orders, marketing"]
        PLAIN["plain.py<br/>fix hints, scorecard, summary text"]
        PLUG["plugins.py<br/>entry-point plugins"]
        LIVE["live.py<br/>moving progress view"]
        CLI["cli.py<br/>nikasham check / use-cases /<br/>run / scan / suggest / packs / rules"]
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
        CH["charts.py<br/>optional matplotlib charts"]
        UI["template.html, dashboard.js,<br/>dashboard.css"]
    end

    subgraph AD["adapters/"]
        GX["gx.py<br/>Great Expectations"]
        PA["pandera.py"]
        PR["presidio.py<br/>PresidioDetector"]
        OL["openlineage.py"]
    end

    INIT --> SUITE & DATASET & SUGGEST & CATALOG & REPORT & MASK & DETECT
    CLI --> EASY
    EASY --> SUITE & USEC & SUGGEST & PLAIN
    USEC --> PLUG
    SUITE --> LIVE
    REPORT --> CH & PLAIN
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

Only pandas, NumPy, SciPy, PyYAML, pydantic, Jinja2 and openpyxl are required. Presidio, pandera, matplotlib (charts), PySpark and Snowpark are optional extras that are imported only when you use them.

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

## Built not to break

```mermaid
flowchart LR
    IN["Any table<br/>empty, duplicate column names,<br/>list cells, infinities, 3M rows"] --> SAN["sanitize()<br/>text names, unique names,<br/>flat index, text for list cells"]
    SAN --> SMP["max_rows sample<br/>fixed seed, disclosed in the report"]
    SMP --> EACH["Each rule runs alone"]
    EACH -->|"error"| FAIL["Failed Result with the error text<br/>other rules carry on"]
    EACH -->|"ok"| RES["Result"]
    FAIL --> REP["Report"]
    RES --> REP
    MANY["check_many()"] -->|"one bad table"| LIST["Listed with the reason,<br/>other tables carry on"]
```

- **Odd tables are cleaned up first.** `dataset.sanitize()` turns column names into text, makes duplicates unique, flattens a MultiIndex and turns list or dict cells into text. A clean table is passed through untouched.
- **Failure stays local.** A rule that raises becomes a failed check. A table that cannot be read becomes a line in the summary. A display problem in the live view never fails a run. A plugin that fails to load is skipped with a warning.
- **Big tables are sampled.** `check()` uses a random sample of up to 500,000 rows (`max_rows`), with a fixed seed, so the same data gives the same score. The report records the full row count and that it was sampled.
- **The report format is versioned.** `meta.schema_version` in the JSON is `"1"`. The promises, and what may change, are in [stability and extending](stability.md).

## Extending

```mermaid
flowchart LR
    subgraph YOU["Your code or package"]
        R["Rule class<br/>@nk.rules.register"]
        U["UseCase<br/>nk.register_use_case(...)"]
        P["Policy pack<br/>YAML file or dict"]
    end
    EP["Python entry points<br/>nikasham.rules, nikasham.use_cases"] --> LOAD["plugins.load_plugins()<br/>once, failures skipped"]
    R --> REG["REGISTRY"]
    U --> UC["USE_CASES"]
    LOAD --> REG & UC
    P --> PK["load_pack()"]
    REG & UC & PK --> RUN["check() / run()"]
```

A use case is a function that looks at the table and returns rules, plus a governance level and optional policy packs. The built-in ones look for columns by name, so read the report to see which rules were added. Examples are in [stability and extending](stability.md#extending).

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
        CLI2["Command line<br/>nikasham check data/ --out reports<br/>nikasham run data.csv --suite suite.yaml"]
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
    PUSH["Push or pull request<br/>to main"] --> CI["CI workflow<br/>pytest on Python 3.9 - 3.13<br/>and on the oldest allowed dependencies"]
    RUN["Run the Publish workflow<br/>by hand in GitHub Actions"] --> B["Build sdist and wheel<br/>twine check, test the wheel"]
    B --> PUB["Upload to PyPI<br/>trusted publishing,<br/>no stored token"]
    PUB --> PIP["pip install nikasham"]
```

To release a new version, raise `version` in `pyproject.toml` and `__version__` in `src/nikasham/__init__.py`, push, then run **Actions > Publish > Run workflow**. PyPI never accepts the same version number twice.
