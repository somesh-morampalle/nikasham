# Notes for AI coding assistants

- Read [DEVELOPMENT.md](DEVELOPMENT.md) for the code map and [docs/stability.md](docs/stability.md) for what must not change.
- Run `python -m pytest -q` and `ruff check src tests scripts` before proposing changes.
- Do not claim support for a platform (Databricks, Fabric, Snowflake or others) that was not tested.
- Personal-data values must not appear in reports, logs or test snapshots.
- If you add or change a rule, regenerate `docs/rules.md` with `python scripts/make_rules_doc.py`.
- Commit messages describe the change accurately and carry no tool attribution unless the maintainer asks for it.
