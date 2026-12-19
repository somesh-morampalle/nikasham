import pandas as pd, pytest
import nikasham as nk
from nikasham.adapters import gx, openlineage


def test_gx_round_trip_and_skips():
    gx_suite = {"expectation_suite_name": "cust", "expectations": [
        {"expectation_type": "expect_column_values_to_not_be_null", "kwargs": {"column": "a", "mostly": 0.9}},
        {"expectation_type": "expect_column_values_to_be_between", "kwargs": {"column": "b", "min_value": 0, "max_value": 10}},
        {"expectation_type": "expect_column_values_to_be_in_set", "kwargs": {"column": "c", "value_set": ["x", "y"]}},
        {"expectation_type": "expect_column_kl_divergence_to_be_less_than", "kwargs": {"column": "b"}}]}
    suite, skipped = gx.from_gx_suite(gx_suite)
    assert skipped == ["expect_column_kl_divergence_to_be_less_than"] and len(suite.rules) == 3
    back = gx.to_gx_suite(suite)
    assert [e["expectation_type"] for e in back["expectations"]] == [e["expectation_type"] for e in gx_suite["expectations"][:3]]
    df = pd.DataFrame({"a": [1, None], "b": [5, 50], "c": ["x", "z"]})
    assert nk.run(df, suite, governance=None).table.status.tolist() == ["FAIL", "FAIL", "FAIL"]


def test_pandera_schema():
    pa = pytest.importorskip("pandera.pandas")
    schema = pa.DataFrameSchema({"id": pa.Column(int, unique=True), "age": pa.Column(int, pa.Check.in_range(0, 120)),
                                 "grade": pa.Column(str, pa.Check.isin(["A", "B"]), nullable=True)})
    from nikasham.adapters.pandera import from_pandera
    suite = from_pandera(schema)
    df = pd.DataFrame({"id": [1, 1], "age": [30, 200], "grade": ["A", "Q"]})
    failed = {r.rule_id for r in nk.run(df, suite, governance=None).results if not r.passed}
    assert {"unique(id)", "between(age)", "in_set(grade)"} <= failed


def test_openlineage_event(report):
    ev = openlineage.to_openlineage(report, namespace="snowflake://acct", job_name="nightly_dq")
    out = ev["outputs"][0]["facets"]
    assert ev["eventType"] == "COMPLETE" and ev["job"]["name"] == "nightly_dq"
    assert out["dataQualityAssertions"]["assertions"] and out["dataQualityMetrics"]["rowCount"] == len(report.dataset.df)


def test_presidio_detector():
    pytest.importorskip("presidio_analyzer")
    spacy = pytest.importorskip("spacy")
    try: spacy.load("en_core_web_sm")
    except OSError: pytest.skip("spaCy model not installed")
    from nikasham.adapters.presidio import PresidioDetector
    df = pd.DataFrame({"notes": ["Please call John Smith about the loan", "Meeting with Priya Sharma tomorrow", "Email from Michael Brown received",
                                 "Spoke to Sarah Johnson yesterday"] * 3, "code": ["A1", "B2", "C3", "D4"] * 3})
    det = {d.column: d for d in PresidioDetector().detect(df)}
    assert "notes" in det and det["notes"].entity == "PERSON_NAME" and det["notes"].method == "presidio" and "code" not in det
    rep = nk.run(df, nk.Suite("t", governance=None), policies=["gdpr"], detector=PresidioDetector())
    assert "notes" in {r for res in rep.results for r in res.details.get("columns", [])}


def test_cli(tmp_path, df, capsys):
    from nikasham.cli import main
    p = tmp_path / "customers.csv"; df.to_csv(p, index=False)
    assert main(["scan", str(p)]) == 0 and "IN_AADHAAR" in capsys.readouterr().out
    assert main(["suggest", str(p), "-o", str(tmp_path / "s.yaml")]) == 0
    code = main(["run", str(p), "--suite", str(tmp_path / "s.yaml"), "--regions", "EU", "--storage-region", "eu-west-1", "--out", str(tmp_path / "o"), "--fail-on-severity", "critical"])
    assert code == 1 and (tmp_path / "o" / "customers_report.html").exists()
    assert main(["packs"]) == 0
