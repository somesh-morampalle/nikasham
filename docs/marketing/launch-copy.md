# Nikasham launch copy

Dec 19, 2026 · @Pooja

## Positioning

Nikasham is an open-source Python library that tests your data for quality, governance and privacy in one call, and hands back a report you can open, share and export.

The name comes from the Sanskrit nikasha, the touchstone that goldsmiths rub gold against to test its purity. The library does the same for a table: it rubs your data against rules and tells you what is pure and what is not. It runs on your own machine or in a notebook, uses no cloud service, and costs nothing to run.

- **37 built-in rules** across data quality (8 pillars), governance and privacy, plus your own custom rules.
- **8 country and sector policy packs**: GDPR, UK GDPR, CCPA, HIPAA, India DPDP, Singapore PDPA, Brazil LGPD and Canada PIPEDA.
- **One report**: a weighted trust score, an interactive dashboard, and exports to HTML, Excel, CSV, JSON and Markdown.

## Taglines

Lead with “Test your data like gold.” and pair it with “Quality, governance and privacy checks in one call.” The first carries the name, the second says what it does.

1. Test your data like gold.
2. The touchstone for your data.
3. Quality, governance and privacy checks in one call.
4. Know what is pure in your data.
5. Check your data before it checks you.
6. From messy table to trusted report.
7. A trust score for every table.
8. Data quality that speaks GDPR and DPDP.
9. Is it right? Is it governed? Is it safe? One library answers all three.
10. Rub your data against the rules.

## Launch posts

Post these only after the package is on PyPI, so the install line works.

### LinkedIn (data leaders and practitioners)

```markdown
I've open-sourced Nikasham: a Python library that tests your data the way a goldsmith tests gold.

Data quality, governance and privacy checks usually live in three different tools. Nikasham runs all three in one call and gives you one report.

What it does
- 37 built-in rules across 8 data quality pillars, plus governance and privacy rules
- 8 policy packs: GDPR, UK GDPR, CCPA, HIPAA, India DPDP, Singapore PDPA, Brazil LGPD, Canada PIPEDA
- Finds personal data from the values, using Luhn, Verhoeff and IBAN checksums, not only column names
- A weighted trust score, an interactive dashboard, and exports to HTML, Excel, CSV, JSON and Markdown
- Runs on a laptop or in a notebook. No cloud service, no tokens, MIT licensed

The name is from the Sanskrit nikasha, the touchstone used to test the purity of gold.

It is version 0.2, so feedback is very welcome. Link in the comments.

#DataQuality #DataGovernance #DataPrivacy #Python #OpenSource
```

### Developer post (Reddit r/dataengineering, dev.to, Hacker News)

```markdown
Title: Nikasham: data quality, governance and privacy checks in one Python call

I built a small open-source library that runs quality, governance and privacy checks on a DataFrame and produces a single report.

    import nikasham as nk

    report = nk.run(df, nk.suggest_rules(df), regions=["EU", "IN"])
    report.show()          # interactive dashboard in a notebook

suggest_rules reads the data and proposes checks; you add your own with nk.rules.* or a lambda. Policy packs (GDPR, DPDP and six more) are YAML you can read and edit. Personal data is detected from values with checksums, then masked with redact, partial, hash, tokenize, generalize, null or drop.

It connects to Presidio, pandera, Great Expectations (JSON import and export) and OpenLineage. Spark and Snowpark tables are sampled into pandas (100k rows by default), so it is not a replacement for in-warehouse checks on very large tables.

MIT licensed, Python 3.9+, 37 tests. Policy packs are starting points, not legal advice.

Repo and docs: <link>. I would like to hear which checks you wish existed.
```

## Announcement and thread

Use the short version where space is tight, and the thread on X or Mastodon.

```markdown
Short
Nikasham 0.2 is out: open-source Python checks for data quality, governance and privacy, with 8 policy packs and one interactive report. pip install nikasham

Thread
1/ Nikasham tests your data the way a goldsmith tests gold. Quality, governance and privacy checks in one Python call, one report.

2/ 37 built-in rules: 27 quality checks across 8 pillars (completeness, validity, uniqueness, timeliness and more), 7 governance, 3 privacy. Add your own with a lambda.

3/ 8 policy packs: GDPR, UK GDPR, CCPA, HIPAA, DPDP, PDPA, LGPD, PIPEDA. Readable YAML you can edit. Starting points, not legal advice.

4/ It finds personal data from the values, not only column names: Luhn for cards, Verhoeff for Aadhaar, IBAN checksums. Then it masks it: redact, partial, hash, tokenize, generalize, null or drop.

5/ One report: a trust score, an interactive dashboard, and exports to HTML, Excel, CSV, JSON and Markdown. Runs on a laptop or in a notebook. MIT licensed. <link>
```

## PyPI and GitHub text

| Where | Text |
| --- | --- |
| GitHub description (one line) | Test your data like gold. Data quality, governance and privacy checks in one Python call, with country policy packs, an interactive report and exports. |
| PyPI summary (the `description` field) | Data quality, governance and privacy checks with country policy packs, an interactive report and exports to HTML, Excel, CSV, JSON and Markdown. |
| GitHub topics | data-quality, data-governance, data-privacy, pii, gdpr, dpdp, hipaa, pandas, python, data-validation, notebooks |
| Social preview image text | Nikasham. Test your data like gold. Quality, governance and privacy in one call. |
| Release note (v0.2.0) | Adds rule catalog (`nk.catalog()`), report comparison (`report.compare(previous)`), a `rules` command in the CLI, and 33 more tests. |

## Facts and limits

Every number above was counted from the code on 19 December 2026: 37 rules from `nk.catalog()` (27 quality, 7 governance, 3 privacy), 8 packs from `nikasham packs`, and 37 passing tests.

- **Do not say** “compliant”, “certified” or “legal”. The packs are starting points, not legal advice.
- **Do not say** it is tested on Databricks, Fabric or Snowflake. Spark and Snowpark tables are sampled into pandas (100k rows by default) and have not been run on live platforms yet.
- **Do not claim** users, benchmarks or speed. None have been measured.
- **Install line:** use `pip install nikasham` only after the package is published to PyPI. Today the name is free but unregistered.
- **Fix before publishing:** the package summary in `pyproject.toml` ends with “Runs in Databricks, Fabric and Snowflake notebooks”. Soften it to “Works in notebooks” until those are tested.
- **Not yet checked:** trademark searches, the `nikasham.com` domain and the GitHub organisation name.
