"""The live-suite runner: its fixtures, its summary and how it splits the tests."""
import re
from pathlib import Path

import pytest

from tools import live_suite as ls

ROOT = Path(__file__).resolve().parent.parent


def test_fixtures_are_collected_from_every_live_test_file():
    wanted = set()
    for f in (ROOT / "tests" / "live").glob("*.py"):
        wanted |= set(re.findall(r'live\.load\("([a-z_0-9]+)"\)', f.read_text()))
    assert set(ls.required_fixtures()) == wanted


def test_summarize_keeps_the_skip_reason(tmp_path):
    xml = tmp_path / "live.xml"
    xml.write_text('<testsuite><testcase classname="tests.live.test_x" name="test_a"><skipped message="fixture saves/live/foo.ss1 missing"/></testcase>'
                   '<testcase classname="tests.live.test_x" name="test_b"/></testsuite>')
    res = ls.summarize(xml)
    assert res["passed"] == 1 and res["skipped"] == 1
    assert "fixture saves/live/foo.ss1 missing" in res["skips"][0]


def _weights():
    import json
    return json.loads((ROOT / "tests" / "live" / "durations.json").read_text())


def test_shards_cover_every_test_exactly_once_in_collection_order():
    tests = [f"tests/live/test_x.py::t{i}" for i in range(23)]
    weights = {t: (i % 5) + 0.1 for i, t in enumerate(tests)}
    groups = ls.shard(tests, weights, 4)
    assert len(groups) == 4
    assert sorted(t for g in groups for t in g) == sorted(tests)
    for g in groups:
        assert g == sorted(g, key=tests.index)


def test_shards_balance_by_weight_not_by_count():
    w = {"a": 100, "b": 30, "c": 30, "d": 30, "e": 10}
    totals = sorted(sum(w[t] for t in g) for g in ls.shard(list(w), w, 2))
    assert totals == [100, 100]          # the heavy test alone against the other four


def test_more_jobs_than_tests_makes_no_empty_shard():
    assert ls.shard(["a", "b"], {}, 6) == [["a"], ["b"]]


def test_an_unweighed_test_still_lands_somewhere():
    groups = ls.shard(["a", "new"], {"a": 50}, 2)
    assert sorted(t for g in groups for t in g) == ["a", "new"]


def test_recorded_durations_only_name_real_live_tests():
    tests = set(ls.collect_tests())
    if not tests:
        pytest.skip("live tests cannot be collected here")
    assert set(_weights()) <= tests, "tests/live/durations.json names a test that no longer exists: regenerate it (docs/testing.md)"
