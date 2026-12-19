import pandas as pd
import pytest

import nikasham as nk
from nikasham.cli import main


@pytest.fixture
def folder(tmp_path):
    nk.datasets.sample_customers().to_csv(tmp_path / "customers.csv", index=False)
    o = pd.DataFrame({"order_id": [1, 2, 3, 3], "qty": [1, 2, -1, 1], "total": [5.0, 6.0, 7.0, 8.0]})
    o.to_csv(tmp_path / "orders.csv", index=False)
    return tmp_path


def test_check_path_and_dataframe(folder):
    r = nk.check(folder / "orders.csv", "orders", quiet=True)
    assert 0 <= r.score <= 100
    titles = " ".join(r.todo()["title"])
    assert "order_id has duplicates" in titles and "qty has values out of range" in titles
    r2 = nk.check(pd.read_csv(folder / "orders.csv"), quiet=True)
    assert r2.dataset.name == "table"


def test_check_prints_plain_summary(folder, capsys):
    nk.check(folder / "customers.csv", "customers", ["EU"])
    out = capsys.readouterr().out
    assert "Trust score" in out and "Fix first" in out and "Fix:" in out


def test_use_cases_and_unknown():
    u = nk.use_cases()
    assert {"customers", "finance", "healthcare", "hr", "orders", "marketing"} <= set(u["use_case"])
    with pytest.raises(ValueError, match="unknown use case"):
        nk.check(pd.DataFrame({"a": [1]}), "nope", quiet=True)


def test_healthcare_adds_hipaa():
    r = nk.check(pd.DataFrame({"patient_id": [1, 2], "age": [30, 40]}), "healthcare", quiet=True)
    assert any(p.id == "hipaa" for p in r.packs)


def test_scorecard_and_todo(folder):
    r = nk.check(folder / "customers.csv", "customers", quiet=True)
    sc = r.scorecard()
    assert {"metric", "value", "status", "what it means"} <= set(sc.columns)
    assert "Trust score" in set(sc["metric"])
    assert list(r.todo().columns)[:2] == ["severity", "area"]


def test_check_many_summary_and_export(folder, tmp_path):
    ws = nk.check_many(folder, quiet=True)
    s = ws.summary()
    assert set(s["table"]) == {"customers", "orders"} and s["score"].is_monotonic_increasing
    assert len(ws.todo()) > 0
    out = tmp_path / "out"
    paths = ws.export(out)
    for k in ("index", "summary_csv", "summary_xlsx", "to_do"):
        assert (tmp_path / "out").exists() and pd.io.common.file_exists(paths[k])
    assert "customers" in (out / "index.html").read_text()
    assert (out / "customers").is_dir() and (out / "orders").is_dir()


def test_check_many_dict_and_bad_file(tmp_path):
    (tmp_path / "bad.csv").write_text("")
    ws = nk.check_many({"a": pd.DataFrame({"x": [1, 2]}), "b": tmp_path / "bad.csv"}, quiet=True)
    assert "a" in ws.reports and "b" in ws.errors
    assert "could not read" in ws.summary().set_index("table").loc["b", "status"]


def test_empty_folder(tmp_path):
    with pytest.raises(ValueError):
        nk.check_many(tmp_path, quiet=True)


def test_cli_check_and_use_cases(folder, tmp_path, capsys):
    assert main(["use-cases"]) == 0 and "healthcare" in capsys.readouterr().out
    assert main(["check", str(folder / "orders.csv"), "--use-case", "orders", "--out", str(tmp_path / "r")]) == 0
    assert main(["check", str(folder), "--fail-under", "99"]) == 1
    assert main(["check", str(folder / "missing.csv")]) == 2


def test_rules_gallery_is_up_to_date():
    import subprocess, sys
    from pathlib import Path
    script = Path(__file__).resolve().parent.parent / "scripts" / "make_rules_doc.py"
    if not script.exists():
        pytest.skip("repository scripts are not available in an installed copy")
    assert subprocess.run([sys.executable, str(script), "--check"]).returncode == 0, "run: python scripts/make_rules_doc.py"
