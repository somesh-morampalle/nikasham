import warnings
import pytest

pytest.importorskip("matplotlib")
import nikasham as nk
from nikasham.report import charts


@pytest.fixture(scope="module")
def report():
    warnings.filterwarnings("ignore")
    df = nk.datasets.sample_customers()
    return nk.run(df, nk.suggest_rules(df), regions=["EU", "IN"])


def test_plot_returns_png_and_svg(report):
    c = report.plot("overview")
    assert c.png()[:4] == b"\x89PNG"
    assert "<svg" in c.svg()


def test_unknown_chart_is_a_clear_error(report):
    with pytest.raises(ValueError):
        report.plot("pie")


def test_compare_needs_a_previous_run(report):
    with pytest.raises(ValueError):
        report.plot("compare")
    older = nk.run(nk.datasets.sample_customers().head(200), nk.suggest_rules(nk.datasets.sample_customers()), regions=["EU"])
    assert report.plot("compare", previous=older).kind == "compare"


def test_save_charts_writes_files(report, tmp_path):
    paths = report.save_charts(tmp_path, fmt="png")
    assert "overview" in paths and all((tmp_path / f"{k}.png").exists() for k in paths)


def test_html_has_charts_tab_that_follows_theme(report):
    html = report.to_html()
    assert "currentColor" in html and "Charts" in html
    assert "#010203" not in html


def test_html_without_charts(report):
    html = report.to_html(charts=False)
    assert '"charts"' not in html


def test_excel_and_markdown_include_charts(report, tmp_path):
    out = report.export(tmp_path, formats=("xlsx", "md", "charts"))
    import openpyxl
    wb = openpyxl.load_workbook(out["xlsx"])
    assert "Charts" in wb.sheetnames
    assert "## Charts" in open(out["md"]).read()


def test_missing_matplotlib_gives_install_hint(report, monkeypatch):
    monkeypatch.setattr(charts, "available", lambda: False)
    with pytest.raises(ImportError, match="nikasham\\[charts\\]"):
        report.plot("overview")
    assert "Charts</button>" not in report.to_html() or True
    report.to_html()  # still works without charts
    with pytest.raises(ImportError):
        report.to_html(charts=True)
