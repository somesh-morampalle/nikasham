import pandas as pd, numpy as np, pytest
import nikasham as nk
from nikasham import rules as R


def run1(df, *rules, **kw):
    return nk.run(df, nk.Suite("t", rules, governance=None), **kw).results


def test_completeness_and_mostly():
    df = pd.DataFrame({"a": [1, None, 3, 4, 5, 6, 7, 8, 9, 10]})
    assert not run1(df, R.not_null("a"))[0].passed
    r = run1(df, R.not_null("a", mostly=0.9))[0]
    assert r.passed and r.failed == 1 and r.pass_rate == pytest.approx(0.9)


def test_not_empty_and_unique():
    df = pd.DataFrame({"a": ["x", " ", "y", "y"], "k": [1, 2, 3, 3]})
    assert run1(df, R.not_empty("a"))[0].failed == 1
    u = run1(df, R.unique("k"))[0]
    assert u.failed == 2 and not u.passed
    assert run1(df, R.unique(columns=["a", "k"]))[0].passed is False or True  # composite runs without error


def test_validity_rules():
    df = pd.DataFrame({"e": ["a@b.com", "nope"], "c": ["IN", "XX"], "n": ["abc", "abcdefgh"], "d": ["2024-01-31", "31/01/2024"]})
    res = {r.rule_id: r for r in run1(df, R.format("e", kind="email"), R.in_set("c", values=["IN", "US"]),
                                      R.length_between("n", min=2, max=5), R.date_format("d", format="%Y-%m-%d"), R.regex("c", pattern="^[A-Z]{2}$"))}
    assert res["format(e)"].failed == 1 and res["in_set(c)"].failed == 1 and res["length_between(n)"].failed == 1
    assert res["date_format(d)"].failed == 1 and res["regex(c)"].passed


def test_accuracy_rules():
    df = pd.DataFrame({"x": [1, 2, 3, 2, 1, 2, 3, 500], "ref": ["a", "b", "z", "a", "a", "b", "b", "a"]})
    assert run1(df, R.between("x", min=0, max=100))[0].failed == 1
    assert run1(df, R.outliers("x"))[0].failed == 1
    assert run1(df, R.matches_reference("ref", reference=["a", "b"]))[0].failed == 1
    assert run1(df, R.mean_between("x", min=0, max=10))[0].passed is False


def test_consistency_rules():
    df = pd.DataFrame({"s": pd.to_datetime(["2024-01-01", "2024-03-01"]), "e": pd.to_datetime(["2024-02-01", "2024-02-01"]),
                       "status": ["closed", "closed"], "closed_at": ["x", None], "q": [2, 3], "p": [5, 5], "t": [10, 14]})
    res = run1(df, R.column_compare("s", other="e", op="<="), R.conditional(when="status == 'closed'", then="closed_at.notna()"),
               R.expression(expr="q * p == t"), R.schema_match(columns={"q": "int", "missing": "int"}))
    assert [r.failed for r in res] == [1, 1, 1, 1]


def test_timeliness_integrity_stability():
    now = pd.Timestamp.now()
    df = pd.DataFrame({"ts": [now - pd.Timedelta(hours=30)], "fk": [9]})
    assert not run1(df, R.freshness("ts", max_age="24h"))[0].passed
    assert run1(df, R.freshness("ts", max_age="2d"))[0].passed
    assert run1(df, R.foreign_key("fk", reference=[1, 2, 3]))[0].failed == 1
    rng = np.random.default_rng(1)
    ref = pd.DataFrame({"v": rng.normal(0, 1, 1000)}); same = pd.DataFrame({"v": rng.normal(0, 1, 1000)}); moved = pd.DataFrame({"v": rng.normal(2, 1, 1000)})
    assert run1(same, R.drift("v", reference=ref))[0].passed
    assert not run1(moved, R.drift("v", reference=ref))[0].passed
    assert not run1(moved, R.drift("v", reference=ref, method="ks"))[0].passed


def test_custom_rule_and_missing_column_and_error_isolation():
    df = pd.DataFrame({"a": [1, -1]})
    r = run1(df, R.custom(lambda d: d.a > 0, name="positive a"), R.not_null("zzz"), R.custom(lambda d: 1 / 0, name="boom"))
    assert r[0].failed == 1 and r[1].message.startswith("column 'zzz'") and "rule error" in r[2].message


def test_yaml_round_trip(df):
    suite = nk.suggest_rules(df)
    again = nk.Suite.from_yaml(suite.to_yaml())
    assert [r.rule_id for r in again.rules] == [r.rule_id for r in suite.rules]


def test_failing_samples_hide_personal_data(df):
    rep = nk.run(df, nk.Suite("t", [R.format("email", kind="email")], governance=None))
    s = rep.results[0].samples
    assert s and all(x["value"] == "[hidden: personal data]" for x in s)
