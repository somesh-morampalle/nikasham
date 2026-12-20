# Rule gallery

Every built-in rule, with its domain, pillar and default severity. This page is generated from the code by `scripts/make_rules_doc.py`; do not edit it by hand.

48 rules. In Python they live in `nikasham.rules`, for example `nk.rules.not_null("email")`. Browse them any time with `nk.catalog()` or `nikasham rules`.

## Data quality (31)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `between` | Accuracy | medium | Numbers (or dates) must lie between min and max (inclusive). |
| `matches_reference` | Accuracy | medium | Values must exist in reference data (a list, or a reference registered on the Dataset). |
| `mean_between` | Accuracy | medium | The average of a numeric column must lie between min and max. |
| `outliers` | Accuracy | medium | Flag extreme values. method='iqr' (default k=1.5) or 'zscore' (default k=3). |
| `doc_text_extracted` | Completeness | high | Every document gives readable text (not an empty file, a scanned image without a text layer, or garbled characters). |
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
| `doc_stale` | Timeliness | medium | Documents were reviewed within max_age_days (default 365) and are not past their review_by date. |
| `freshness` | Timeliness | medium | Newest value in a timestamp column must be recent: max_age='24h' / '7d'. |
| `no_future_dates` | Timeliness | medium | Dates must not be later than today. |
| `doc_duplicates` | Uniqueness | medium | No exact or near-duplicate chunks (word-shingle similarity of threshold or more, default 0.85), such as old copies of a policy. |
| `no_duplicate_rows` | Uniqueness | medium | No row may be an exact copy of an earlier row. |
| `unique` | Uniqueness | medium | Column (or combination of columns) must be unique. Use columns=[...] for a composite key. |
| `custom` | Validity | medium | Your own Python function: fn(df) -> boolean Series (True = row is fine). |
| `date_format` | Validity | medium | Text must parse as a date with the given strptime format, e.g. '%Y-%m-%d'. |
| `doc_chunk_size` | Validity | low | Chunks hold between min_words (default 20) and max_words (default 800) words, so retrieval gets whole thoughts. |
| `dtype` | Validity | medium | Column must have a given type: int, float, numeric, str, bool, datetime. |
| `format` | Validity | medium | Text must look like a known format: email, phone, url, uuid, ipv4, iso_date, zip_us, pincode_in, postcode_uk. |
| `in_set` | Validity | medium | Values must come from an allowed list (values=[...]). |
| `length_between` | Validity | medium | Text length must lie between min and max characters. |
| `regex` | Validity | medium | Text must match a regular expression. |

## Governance (10)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `doc_access_level` | Classification | high | No document is labelled above what the assistant may show (allowed, default public and internal). |
| `doc_classification` | Classification | medium | Every document carries a classification label (public, internal, confidential, restricted). |
| `pii_classified` | Classification | high | Every detected personal-data column must carry a classification, tag or pii flag in metadata. |
| `contract_match` | Contract | high | The dataset must match the contract in metadata (contract: {columns: {id: int, ...}}). |
| `lineage_declared` | Lineage | low | The table must declare at least one upstream source in its metadata. |
| `column_descriptions` | Ownership & documentation | medium | At least min_ratio of columns must have a description (default 0.8). |
| `doc_owner` | Ownership & documentation | high | Every document names an owner who answers for its content. |
| `require_metadata` | Ownership & documentation | medium | Asset-level metadata fields must be filled in: fields=['owner', 'description', ...]. |
| `retention_defined` | Retention | medium | The table must say how long data is kept (retention_days), optionally within max_days. |
| `naming_convention` | Standards | low | Column names must match a pattern (default: lower snake_case). |

## Privacy (5)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `no_pii` | Minimisation | high | The dataset must hold no personal data (e.g. an open or analytics zone). |
| `doc_personal_data` | Protection | high | No personal data in document text bound for an AI index (emails, phones, ID numbers, cards, labelled fields such as date of birth). |
| `doc_policy_check` | Protection | high | One country-pack check applied to document text (created for you by check_documents). |
| `pii_protected` | Protection | high | Personal data columns must be masked / hashed / encrypted / tokenized (declared in metadata or detected in the values). |
| `policy_check` | Validity | medium | One check from a policy pack (created for you by nikasham.run). |

## Security (2)

| Rule | Pillar | Default severity | What it checks |
|---|---|---|---|
| `doc_prompt_injection` | Prompt safety | high | No text that tries to instruct an AI assistant ("ignore previous instructions", chat-template tokens, invisible characters). |
| `doc_secrets` | Secrets | critical | No credentials in document text: passwords, API keys, private keys, tokens, connection strings. |

Rules whose name starts with `doc_` are the AI readiness checks. They run on documents cut into chunks, through `nk.check_documents()` or `nikasham ai-ready`. See [AI readiness](ai-readiness.md).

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
