# Rule gallery

Every built-in rule, with its domain, pillar and default severity. This page is generated from the code by `scripts/make_rules_doc.py`; do not edit it by hand.

37 rules. In Python they live in `nikasham.rules`, for example `nk.rules.not_null("email")`. Browse them any time with `nk.catalog()` or `nikasham rules`.

## Data quality (27)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `between` | Accuracy | medium | Numbers (or dates) must lie between min and max (inclusive). |
| `matches_reference` | Accuracy | medium | Values must exist in reference data (a list, or a reference registered on the Dataset). |
| `mean_between` | Accuracy | medium | The average of a numeric column must lie between min and max. |
| `outliers` | Accuracy | medium | Flag extreme values. method='iqr' (default k=1.5) or 'zscore' (default k=3). |
| `not_empty` | Completeness | medium | Text must not be blank or whitespace-only. |
| `not_null` | Completeness | medium | Value must be present. |
| `required_columns` | Completeness | medium | The listed columns must all exist in the table. |
| `row_count_between` | Completeness | medium | The number of rows must lie between min and max. |
| `column_compare` | Consistency | medium | Compare two columns row by row: column <op> other, e.g. start_date <= end_date. |
| `conditional` | Consistency | medium | If <when> then <then> must hold. Both are pandas expressions, e.g. when="status == 'closed'", then="closed_at.notna()". |
| `consistent_format` | Consistency | medium | Text style must be uniform: case='lower'|'upper'|'title', strip=True (no stray spaces). |
| `expression` | Consistency | medium | Any row-level pandas expression that must be true, e.g. 'quantity * unit_price == total'. |
| `schema_match` | Consistency | medium | Columns and types must match a contract: columns={'id': 'int', 'email': 'str'}; strict=True forbids extras. |
| `foreign_key` | Integrity | medium | Every value must exist in another table's key (a registered reference or a list). |
| `primary_key` | Integrity | medium | Never null and unique. |
| `drift` | Stability | medium | Compare a column with a reference dataset. method='psi' (default, threshold 0.2) or 'ks' (p-value threshold 0.05). |
| `freshness` | Timeliness | medium | Newest value in a timestamp column must be recent: max_age='24h' / '7d'. |
| `no_future_dates` | Timeliness | medium | Dates must not be later than today. |
| `no_duplicate_rows` | Uniqueness | medium | No row may be an exact copy of an earlier row. |
| `unique` | Uniqueness | medium | Column (or combination of columns) must be unique. Use columns=[...] for a composite key. |
| `custom` | Validity | medium | Your own Python function: fn(df) -> boolean Series (True = row is fine). |
| `date_format` | Validity | medium | Text must parse as a date with the given strptime format, e.g. '%Y-%m-%d'. |
| `dtype` | Validity | medium | Column must have a given type: int, float, numeric, str, bool, datetime. |
| `format` | Validity | medium | Text must look like a known format: email, phone, url, uuid, ipv4, iso_date, zip_us, pincode_in, postcode_uk. |
| `in_set` | Validity | medium | Values must come from an allowed list (values=[...]). |
| `length_between` | Validity | medium | Text length must lie between min and max characters. |
| `regex` | Validity | medium | Text must match a regular expression. |

## Governance (7)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `pii_classified` | Classification | high | Every detected personal-data column must carry a classification, tag or pii flag in metadata. |
| `contract_match` | Contract | high | The dataset must match the contract in metadata (contract: {columns: {id: int, ...}}). |
| `lineage_declared` | Lineage | low | The table must declare at least one upstream source in its metadata. |
| `column_descriptions` | Ownership & documentation | medium | At least min_ratio of columns must have a description (default 0.8). |
| `require_metadata` | Ownership & documentation | medium | Asset-level metadata fields must be filled in: fields=['owner', 'description', ...]. |
| `retention_defined` | Retention | medium | The table must say how long data is kept (retention_days), optionally within max_days. |
| `naming_convention` | Standards | low | Column names must match a pattern (default: lower snake_case). |

## Privacy (3)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `no_pii` | Minimisation | high | The dataset must hold no personal data (e.g. an open or analytics zone). |
| `pii_protected` | Protection | high | Personal data columns must be masked / hashed / encrypted / tokenized (declared in metadata or detected in the values). |
| `policy_check` | Validity | medium | One check from a policy pack (created for you by nikasham.run). |

## Country policy packs

Each pack is a YAML file that turns clauses of a law into checks. They are starting points, not legal advice.

| Pack | Short name | Applies to | Law |
|---|---|---|---|
| `ccpa` | CCPA | US-CA, CA-US, CALIFORNIA | California Consumer Privacy Act / CPRA |
| `dpdp` | DPDP | IN | India Digital Personal Data Protection Act, 2023 |
| `gdpr` | GDPR | EU, EEA | EU General Data Protection Regulation |
| `hipaa` | HIPAA | US-HIPAA, HIPAA, US-HEALTH | US HIPAA Privacy Rule (de-identification) |
| `lgpd` | LGPD | BR | Brazil Lei Geral de Proteção de Dados |
| `pdpa_sg` | PDPA (SG) | SG | Singapore Personal Data Protection Act |
| `pipeda` | PIPEDA | CA | Canada PIPEDA |
| `uk_gdpr` | UK GDPR | GB, UK | UK GDPR and Data Protection Act 2018 |

Pick packs with `regions=["EU", "IN"]` or `policies=["gdpr"]`. To write your own, see the [how-to guide](how-to.md).
