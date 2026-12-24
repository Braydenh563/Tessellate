"""Source text: the ranker runs in node, and the Settings row is browser code with no runner here.

L-documents-314: the word-suggestion ranker tunes itself to each user, on the device.

A simulated user (seeded generator, no clock) writes "protocol" after "pro" although "project" is the
commoner word in the notebook. Suggestions taken, skipped (typed past) and undone move small stored
weights; the hit rate of the first row rises over sessions and the skipped word falls. The weights are a
preference in the data dir, bounded and decayed, and Settings has a reset."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js" / "documents-complete.js"
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def run():
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, str(ROOT / "tests" / "_word_tune_node.js"), str(JS)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_hit_rate_rises_over_sessions(run):
    first, last = run["sessions"][0], run["sessions"][-1]
    assert last >= first + 0.5, run["sessions"]
    assert last >= 0.9, run["sessions"]


def test_a_skipped_word_falls_in_the_rows(run):
    trace = run["skippedTrace"]
    assert run["plain"][0] == "project"  # untuned, the common word leads
    assert trace[-1] >= 1, trace  # tuned, "project" is no longer the first row for "pro"


def test_undo_costs_more_than_a_take_earned(run):
    assert run["takeWeight"] > 0
    assert run["undoWeight"] < 0


def test_weights_stay_bounded(run):
    assert run["maxWeight"] <= 4
    assert run["wideSize"] <= 300


def test_no_weights_keeps_the_vocabulary_order(run):
    assert run["plain"][:3] == ["project", "process", "problem"]


def test_the_weights_are_a_preference_with_a_reset(client):
    before = client.get("/preferences").json()
    assert before["word_tune"] == {}
    put = client.put("/preferences", json={"word_tune": {"protocol": 1.6, "project": -0.6}})
    assert put.status_code == 200, put.text
    stored = client.get("/preferences").json()
    assert stored["word_tune"] == {"protocol": 1.6, "project": -0.6}
    cleared = client.put("/preferences", json={"word_tune": {}})
    assert cleared.status_code == 200
    emptied = client.get("/preferences").json()
    assert emptied["word_tune"] == {}
    too_many = client.put("/preferences", json={"word_tune": {f"w{i}": 1 for i in range(301)}})
    assert too_many.status_code == 422
    too_big = client.put("/preferences", json={"word_tune": {"x": 99}})
    assert too_big.status_code == 422


def test_settings_has_the_reset_with_its_help():
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert 'id="pref-word-tune-reset"' in html
    assert 'data-help-for="word-tune-help"' in html and 'id="word-tune-help"' in html
    rows = (ROOT / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8")
    assert "pref-word-tune-reset" in rows and "word_tune" in rows
    complete = JS.read_text(encoding="utf-8")
    for event in ('"take"', '"skip"', '"undo"'):
        assert event in complete
