import json

from sighttrace.reporting import Report


def test_add_and_highest():
    r = Report(tool="t")
    r.add("info", "a")
    r.add("high", "b")
    r.add("low", "c")
    assert r.highest() == "high"


def test_json_roundtrips():
    r = Report(tool="t", target="x")
    r.add("medium", "finding", "detail", key="value")
    data = json.loads(r.to_json())
    assert data["tool"] == "t"
    assert data["highest_level"] == "medium"
    assert data["findings"][0]["data"]["key"] == "value"


def test_markdown_contains_title():
    r = Report(tool="t")
    r.add("high", "Big problem", "details")
    md = r.to_markdown()
    assert "Big problem" in md and "HIGH" in md


def test_unknown_level_coerced_to_info():
    r = Report(tool="t")
    f = r.add("banana", "x")
    assert f.level == "info"
