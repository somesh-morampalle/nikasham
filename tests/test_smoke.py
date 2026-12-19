"""Smoke tests: the quickstart flow, exports, masking and the command line."""
import subprocess
import sys

import nikasham as nk


def test_version():
    from importlib.metadata import version
    assert nk.__version__ == version("nikasham")


def test_quickstart_flow(tmp_path):
    df = nk.datasets.sample_customers()
    found = nk.scan_pii(df)
    assert any(d.column == "email" for d in found)

    meta = nk.datasets.SAMPLE_METADATA
    suite = nk.suggest_rules(df)
    suite.add(nk.rules.freshness("updated_at", max_age="24h"),
              nk.rules.between("age", min=0, max=120, severity="high"))
    assert "rules" in suite.to_yaml() or len(suite.to_yaml()) > 0

    report = nk.run(df, suite, metadata=meta, regions=["EU", "IN"], storage_region="eastus")
    assert 0 <= report.score <= 100
    assert len(report.failures()) > 0  # the sample has deliberate problems

    paths = report.export(str(tmp_path / "out"))
    assert set(paths) >= {"html", "xlsx", "json"}

    safe = nk.protect(df, salt="change-me")
    after = nk.run(safe, suite, metadata=meta, regions=["EU", "IN"], storage_region="eastus")
    critical = lambda r: sum((not x.passed) and x.severity == "critical" for x in r.results)
    assert critical(after) < critical(report)
    assert isinstance(after.compare(report), dict)


def test_catalog_and_packs():
    assert len(nk.catalog()) > 0
    assert {"gdpr", "dpdp"} <= set(nk.available_packs())


def test_cli(tmp_path):
    csv = tmp_path / "customers.csv"
    nk.datasets.sample_customers().to_csv(csv, index=False)
    for args in (["--help"], ["packs"], ["rules"], ["scan", str(csv)],
                 ["suggest", str(csv), "-o", str(tmp_path / "suite.yaml")]):
        r = subprocess.run([sys.executable, "-m", "nikasham.cli", *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    r = subprocess.run([sys.executable, "-m", "nikasham.cli", "run", str(csv), "--suite", str(tmp_path / "suite.yaml"),
                        "--out", str(tmp_path / "rep"), "--regions", "EU"], capture_output=True, text=True)
    assert r.returncode in (0, 1), r.stderr
