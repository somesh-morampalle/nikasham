import json, re, zipfile, pandas as pd
import nikasham as nk


def test_scores_and_tables(report):
    s = report.summary()
    assert 0 <= s["score"] <= 100 and s["checks"] == len(report.results) == len(report.table)
    assert set(s["by_domain"]) == {"quality", "governance", "privacy"} and {"GDPR", "DPDP"} <= set(s["by_policy"]) | {"GDPR", "DPDP"}
    assert not report.passed and report.failures().severity.isin(["critical", "high", "medium", "low"]).all()
    assert list(report.frames()) == ["summary", "checks", "failed_rows", "personal_data", "policies", "profile", "metadata"]
    assert (report.profile().query("column == 'email'").example == "[hidden]").all()


def test_clean_data_scores_high():
    df = pd.DataFrame({"id": range(100), "city": ["Pune"] * 100})
    meta = {"owner": "a@b.com", "description": "demo", "retention_days": 30, "columns": {"id": {"description": "key"}, "city": {"description": "city"}}}
    rep = nk.run(df, nk.Suite("t", [nk.rules.unique("id"), nk.rules.not_null("city")]), metadata=meta)
    assert rep.score == 100 and rep.passed


def test_exports(report, tmp_path):
    paths = report.export(tmp_path)
    assert set(paths) == {"html", "xlsx", "csv", "json", "md"}
    from openpyxl import load_workbook
    wb = load_workbook(paths["xlsx"]); assert {"Summary", "Test cases", "Personal data", "Policies"} <= set(wb.sheetnames)
    assert wb["Test cases"].max_row == len(report.results) + 1
    d = json.loads(open(paths["json"]).read()); assert d["summary"]["score"] == report.score
    assert (tmp_path / "customers_csv" / "checks.csv").exists()
    assert "# Data trust report" in open(paths["md"]).read()


def test_html_is_self_contained_and_safe(df, tmp_path):
    df["customer_id"] = df["customer_id"].astype(object)
    df.loc[0, "customer_id"] = "</script><script>alert(1)</script>"
    rep = nk.run(df, nk.suggest_rules(df), name="x</script>")
    html = rep.to_html()
    assert "<script src" not in html and "http://" not in html.replace("http://www.w3.org", "") and "https://cdn" not in html
    blob = re.search(r'<script id="report-data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert "</script>" not in blob and "NaN" not in blob
    assert json.loads(blob.replace("<\\/", "</"))["meta"]["dataset"] == "x</script>"
    assert "<title>Nikasham · x&lt;/script&gt;</title>" in html


def test_repr_and_notebook_fallback(report, capsys):
    assert "score" in repr(report) and "report.show()" in report._repr_html_()
    report.show()
    assert "no notebook found" in capsys.readouterr().out


def test_dataset_loading_and_sampling(tmp_path, df):
    p = tmp_path / "c.csv"; df.to_csv(p, index=False)
    ds = nk.Dataset.from_path(p); assert ds.name == "c" and len(ds.df) == len(df)
    class FakeSpark:                      # stands in for a Spark DataFrame
        def count(self): return 1000
        def sample(self, *a): return self
        def limit(self, n): self.n = n; return self
        def toPandas(self): return df.head(self.n)
    ds = nk.Dataset.from_spark(FakeSpark(), "t", sample_rows=100)
    assert ds.total_rows == 1000 and len(ds.df) == 100 and ds.sampled


def test_governance_levels(df):
    assert len(nk.baseline("basic")) < len(nk.baseline("standard")) < len(nk.baseline("strict"))
    rep = nk.run(df, nk.Suite("t"), governance="strict")
    assert any("Upstream lineage" in r.name and not r.passed for r in rep.results)
