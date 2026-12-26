"""Back with a question over the manual or Statistics closes the question, not the page (L-general-7350)."""

from __future__ import annotations

import shutil

import pytest

from tests._js_run import function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = """
const said = { escaped: 0, went: [], closed: 0 };
const ask = { dispatchEvent: () => { said.escaped += 1; } };
let asking = true;
const document = {
  querySelector: () => null, getElementById: () => null,
  querySelectorAll: (s) => (s === ".confirm-overlay" && asking ? [ask] : []),
};
const window = { setTimeout: () => 0, clearTimeout: () => {} };
const history = { go: (n) => said.went.push(n) };
class KeyboardEvent {}
const OVERLAY_TABS = { Manual: 1, Statistics: 1 };
const routerBack = { swallow: 0, timer: 0, browse: null };
const tabHistory = { index: 1, stack: [{ navId: 1, tab: "notes" }, { navId: 2, tab: "Manual" }] };
const manualOpen = { close: () => { said.closed += 1; } };
"""
SOURCE = "\n".join(function("router-overlays.js", n) for n in ("routerCloseTopOverlay", "routerBackHook"))


def test_back_answers_the_question_and_keeps_the_manual() -> None:
    said = run(SOURCE, PAGE, "return { spent: routerBackHook({ state: { navId: 1 } }), ...said };")
    assert said == {"spent": True, "escaped": 1, "went": [1], "closed": 0}


def test_back_with_nothing_over_the_manual_is_left_to_the_history() -> None:
    said = run(SOURCE, PAGE, "asking = false; return { spent: routerBackHook({ state: { navId: 1 } }), ...said };")
    assert said == {"spent": False, "escaped": 0, "went": [], "closed": 0}
