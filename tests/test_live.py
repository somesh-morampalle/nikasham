import warnings

import nikasham as nk
from nikasham import live


def _df():
    warnings.filterwarnings("ignore")
    return nk.datasets.sample_customers()


def test_quiet_when_output_is_piped(capsys):
    df = _df()
    nk.run(df, nk.suggest_rules(df), live=True)       # even forced: no terminal, so nothing is drawn
    assert capsys.readouterr().out == ""


def test_off_switch_and_env(monkeypatch):
    assert live.mode(False) == "off"
    monkeypatch.setenv("NIKASHAM_LIVE", "0")
    assert live.mode(None) == "off"


def test_terminal_frames_show_progress_and_running_score(capsys, monkeypatch):
    df = _df()
    rep = nk.run(df, nk.suggest_rules(df), live=False)
    t = live.Terminal("demo", len(rep.results), pace=0)
    monkeypatch.setenv("NO_COLOR", "1"); t.color = False
    for r in rep.results[:10]: t.results.append(r)
    text = "\n".join(t.frame())
    assert "10/%d" % len(rep.results) in text and "trust score" in text
    t.results = list(rep.results)
    final = "\n".join(t.frame(done=True))
    assert "done in" in final and f"{live._score(rep.results):.1f}" in final
    t.finish()
    capsys.readouterr()


def test_running_score_ends_at_the_report_score():
    df = _df()
    rep = nk.run(df, nk.suggest_rules(df), live=False)
    assert live._score(rep.results) == rep.score


def test_a_broken_display_never_fails_the_run(monkeypatch):
    class Boom:
        def push(self, *a): raise RuntimeError("draw failed")
        def finish(self): pass
    monkeypatch.setattr(live, "start", lambda *a, **k: Boom())
    df = _df()
    assert nk.run(df, nk.suggest_rules(df), live=True).results


def test_notebook_html_is_accessible_and_escaped():
    df = _df()
    rep = nk.run(df, nk.suggest_rules(df), live=False, name="x<b>")
    n = live.Notebook.__new__(live.Notebook)
    live._Base.__init__(n, "x<b>", len(rep.results), 0)
    n.results = list(rep.results)
    html = n.html(done=True)
    assert "role='status'" in html and "x&lt;b&gt;" in html and "x<b>" not in html
    assert "prefers-reduced-motion" in html
