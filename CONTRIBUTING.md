# Contributing to Nikasham

Thanks for helping. Bug reports, new rules, new country policy packs, docs fixes and ideas are all welcome.

## Ways to help
- **Report a bug.** Open an issue with the smallest table or snippet that shows it, your Python and pandas versions (`python -m pip list | grep -i -E "pandas|nikasham"`), and what you expected.
- **Ask for a feature.** Open an issue first and describe the job you are trying to do. It is easier to agree on the shape before code is written.
- **Add a policy pack.** A pack is a YAML file in `src/nikasham/privacy/packs/`. Look at `gdpr.yaml`, cite the clauses, and say in the file what it does not cover. Packs are a starting point, not legal advice.
- **Add a rule.** See the [how-to guide](docs/how-to.md#14-add-your-own-rule). A rule needs a docstring (its first line appears in the [rule gallery](docs/rules.md)) and tests.
- **Improve the docs.** Fix anything that confused you.

## Set up
```bash
git clone https://github.com/somesh-morampalle/nikasham
cd nikasham
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install        # optional: runs the lint checks before each commit
```

## Before you open a pull request
```bash
python -m pytest -q                      # all tests pass
ruff check src tests scripts             # no lint errors
python scripts/make_rules_doc.py         # if you added or changed a rule, regenerates docs/rules.md
```

- Keep a pull request to one change. Add or update tests for it.
- Do not claim a platform or feature works unless it was tested. If something is untested, say so in the code comment, the docs and the pull request.
- Write commit messages that say what changed and why, in plain words.
- Public behaviour is covered by [docs/stability.md](docs/stability.md). A change to it needs a deprecation period.
- By contributing you agree that your work is released under the [MIT license](LICENSE).

## Where things are
See [DEVELOPMENT.md](DEVELOPMENT.md) for a map of the code and the release steps, and [docs/architecture.md](docs/architecture.md) for the design.
