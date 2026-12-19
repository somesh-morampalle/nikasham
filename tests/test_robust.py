import json
import warnings

import numpy as np
import pandas as pd
import pytest

import nikasham as nk

NASTY = {
    "empty": pd.DataFrame(),
    "no rows": pd.DataFrame({"a": [], "b": []}),
    "one row": pd.DataFrame({"a": [1]}),
    "all null": pd.DataFrame({"a": [None] * 5, "b": [np.nan] * 5}),
    "dup cols": pd.DataFrame([[1, 2], [3, 4]], columns=["a", "a"]),
    "int cols": pd.DataFrame({0: [1, 2], 1: ["x", "y"]}),
    "mixed": pd.DataFrame({"a": [1, "x", None, 2.5, [1]], "email": [1, 2, 3, 4, 5]}),
    "unicode": pd.DataFrame({"नाम": ["अ", "ब"], "e\u0301mail": ["a@b.co", "x"]}),
    "multiindex": pd.DataFrame({"a": [1, 2]}, index=pd.MultiIndex.from_tuples([(1, 2), (3, 4)])),
    "dup index": pd.DataFrame({"a": [1, 2]}, index=[0, 0]),
    "categorical": pd.DataFrame({"a": pd.Categorical(["x", "y", "x"]), "d": pd.to_datetime(["2020-01-01", None, "2030-01-01"])}),
    "tz": pd.DataFrame({"created_at": pd.to_datetime(["2020-01-01", "2021-01-01"]).tz_localize("UTC")}),
    "bytes and dicts": pd.DataFrame({"a": [b"x", b"y"], "customer_id": [1, 1], "j": [{"k": 1}, {"k": 2}]}),
    "inf": pd.DataFrame({"age": [1.0, np.inf, -np.inf], "total": [1, 2, 3]}),
}


@pytest.mark.parametrize("name", list(NASTY))
@pytest.mark.parametrize("use_case", [None, "customers", "finance", "healthcare", "hr", "orders", "marketing"])
def test_check_never_raises_on_odd_tables(name, use_case):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = nk.check(NASTY[name], use_case, ["EU"], quiet=True, live=False)
    assert 0 <= r.score <= 100
    r.todo(); r.scorecard(); r.to_llm(); r.to_json()


def test_sanitize_leaves_clean_frames_alone():
    from nikasham.dataset import sanitize
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    assert sanitize(df) is df


def test_sampling_is_repeatable_and_disclosed(capsys):
    df = pd.DataFrame({"id": range(3000), "v": np.arange(3000) % 7})
    a = nk.check(df, max_rows=1000, quiet=True, live=False)
    b = nk.check(df, max_rows=1000, quiet=True, live=False)
    assert a.dataset.sampled and a.dataset.total_rows == 3000 and len(a.dataset.df) == 1000
    assert a.score == b.score
    assert a.to_dict()["meta"]["sampled"] is True
    nk.check(df, max_rows=1000, live=False)
    assert "random sample of 1,000 of 3,000" in capsys.readouterr().out
    assert not nk.check(df, max_rows=None, quiet=True, live=False).dataset.sampled


def test_report_schema_version():
    r = nk.check(pd.DataFrame({"a": [1, 2]}), quiet=True)
    assert r.to_dict()["meta"]["schema_version"] == "1"


def test_history_trend(tmp_path, capsys):
    h = tmp_path / "h.jsonl"
    df = pd.DataFrame({"id": [1, 2, 3], "x": [1, 2, 3]})
    nk.check(df, name="t", history=h, live=False)
    assert "Since the last run" not in capsys.readouterr().out
    nk.check(pd.DataFrame({"id": [1, 1, 3], "x": [1, 2, 3]}), name="t", history=h, live=False)
    out = capsys.readouterr().out
    assert "Since the last run" in out or "Same score" in out
    hist = nk.history(h)
    assert list(hist["table"]) == ["t", "t"] and len(json.loads(h.read_text().splitlines()[0])) >= 8
    assert nk.history(tmp_path / "none.jsonl").empty


def test_history_survives_garbage_line(tmp_path):
    h = tmp_path / "h.jsonl"; h.write_text("not json\n")
    nk.check(pd.DataFrame({"a": [1]}), name="t", history=h, quiet=True, live=False)
    assert len(nk.history(h)) == 1


def test_custom_use_case_and_plugin_registry():
    uc = nk.UseCase("claims", "Insurance claims", "Claims", "A unique claim id", lambda df: [nk.rules.unique("claim_id", severity="critical")], "basic")
    nk.register_use_case(uc)
    try:
        r = nk.check(pd.DataFrame({"claim_id": [1, 1, 2]}), "claims", quiet=True, live=False)
        assert "claim_id has duplicates" in " ".join(r.todo()["title"])
        assert "claims" in set(nk.use_cases()["use_case"])
    finally:
        from nikasham import usecases; usecases.USE_CASES.pop("claims")
    with pytest.raises(TypeError): nk.register_use_case("nope")
    with pytest.raises(ValueError): nk.register_use_case(nk.UseCase("x", "x", "x", "x", lambda d: [], "weird"))


def test_broken_plugin_is_skipped(monkeypatch):
    from nikasham import plugins

    class Bad:
        name = "bad"
        def load(self): raise RuntimeError("boom")
    monkeypatch.setattr(plugins, "_entry_points", lambda g: [Bad()])
    with pytest.warns(UserWarning, match="skipped"):
        assert plugins.load_plugins(force=True) == []


def test_check_many_parallel_and_isolated_failures(tmp_path):
    frames = {f"t{i}": pd.DataFrame({"id": range(50), "v": range(50)}) for i in range(4)}
    (tmp_path / "broken.csv").write_bytes(b"")
    ws = nk.check_many({**frames, "broken": tmp_path / "broken.csv"}, workers=3, quiet=True)
    assert set(ws.reports) == set(frames) and "broken" in ws.errors
    seq = nk.check_many(frames, workers=1, quiet=True)
    assert {k: r.score for k, r in ws} == {k: r.score for k, r in seq}


def test_to_llm_is_json_lines():
    df = pd.DataFrame({"order_id": [1, 1, 2], "qty": [1, -1, 2]})
    lines = nk.check(df, "orders", quiet=True, live=False).to_llm().splitlines()
    head = json.loads(lines[0])
    assert head["trust_score"] is not None and head["schema_version"] == "1"
    assert all("fix" in json.loads(x) for x in lines[1:])
