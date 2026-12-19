import nikasham as gk


def test_catalog_lists_every_pillar():
    c = gk.catalog()
    assert {"Completeness", "Uniqueness", "Validity", "Accuracy", "Consistency", "Timeliness", "Integrity", "Stability"} <= set(c.pillar)
    assert {"quality", "governance", "privacy"} <= set(c.domain) and c.rule.is_unique


def test_compare_runs(df):
    suite = gk.suggest_rules(df)
    before = gk.run(df, suite)
    fixed = df.copy(); fixed["email"] = fixed["email"].fillna("a@b.com")
    after = gk.run(fixed, suite)
    d = after.compare(before)
    assert d["score_change"] == round(after.score - before.score, 1) and isinstance(d["fixed"], list)
    assert gk.run(df, suite).compare(before)["new_failures"] == []


def test_cli_rules(capsys):
    from nikasham.cli import main
    assert main(["rules"]) == 0 and "not_null" in capsys.readouterr().out
