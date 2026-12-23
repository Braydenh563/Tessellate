"""INBOX 1575, a31c: the companion's placement after a tab switch (the lag log's `avatars.js go`,
`TimerHandler:setTimeout` 749 ms, forced layout 500 ms).

Reproduced at 4x CPU on a 2,000-note notebook with the companion on (a click through nine tabs):
`nameMarkBuddyNextSpot` 22.3 s in all (Library 7.3 s, Timeline 3.7 to 4.8 s), 1,010 to 1,412
`elementsFromPoint` calls a switch, one `nameMarkBuddyWordsUnder` on the Dashboard 2.2 s. Each cause
is pinned here by the shape that fixed it. The new names are members of `nmb` (the global-names
ratchet: tests/test_global_scope_ratchet.py).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
AV = frontend_text("avatars.js")


def _body(source: str, head: str) -> str:
    start = source.index(head)
    depth = 0
    for i in range(source.index("{", start), len(source)):
        depth += source[i] == "{"
        depth -= source[i] == "}"
        if depth == 0:
            return source[start : i + 1]
    raise AssertionError(head)


def _fn(name: str) -> str:
    return _body(AV, f"function {name}(")


UNDER = _body(AV, "  under(px, py) {")
ROOT_WORDS = _body(AV, "  rootWords(root) {")


def test_a_hit_test_asks_for_the_top_element_not_the_whole_stack() -> None:
    assert UNDER.index("document.elementFromPoint(px, py)") < UNDER.index("document.elementsFromPoint(px, py)")
    assert 'closest("#nm-buddy")' in UNDER, "the stack is asked for only when the hit is the companion"
    # The two placement paths use it; the stack call is not made anywhere in the choice.
    assert "nmb.underCell(px, py)" in _fn("nameMarkBuddyCoverPoint")
    assert "nmb.underCell(px, py)" in _fn("nameMarkBuddyWordsUnder")
    assert "elementsFromPoint" not in _fn("nameMarkBuddyCoverPoint") + _fn("nameMarkBuddyWordsUnder")


def test_the_sampled_share_stops_at_three_covered_points() -> None:
    covers = _fn("nameMarkBuddyCovers")
    assert "coverStop: 3" in AV
    assert covers.count("if (covered >= nmb.budget.coverStop) break;") == 2, "after a fresh hit test and after a cached one"


def test_the_search_has_a_budget_the_same_on_every_machine() -> None:
    choose = _fn("nameMarkBuddyChoose")
    assert "budget: { ms: 70, hits: 180, fitMs: 35, fitHits: 80, cell: 12," in AV
    assert "if (!nmb.fitting) {" in choose and "nmb.budget.left = nmb.budget.hits;" in choose
    assert "if (scored > 0 && (nmb.budget.left <= 0 || performance.now() > nmb.budget.until)) break;" in choose
    # The retry at the smaller size has its own, smaller, budget; it is set before the recursion.
    assert choose.index("nmb.budget.left = nmb.budget.fitHits;") < choose.index("return nameMarkBuddyChoose(tab, obstacles, near, per, visit);")
    # The budget is spent by hit tests and by a measured block (twenty of them).
    assert "nmb.budget.left -= 1;" in _fn("nameMarkBuddyCoverPoint")
    assert "nmb.budget.left -= 20;" in _fn("nameMarkBuddyWordsUnder")


def test_a_block_is_walked_once_a_placement() -> None:
    assert "nmb.wordsCache?.get(root)" in ROOT_WORDS and "nmb.wordsCache?.set(root, rects)" in ROOT_WORDS
    choose = _fn("nameMarkBuddyChoose")
    assert "reads: () => nmb.piece || { words: new Map(), cells: new Map() }" in AV, "one made in pieces goes on from its last piece's"
    assert "const read = nmb.reads();" in choose
    assert choose.index("nmb.wordsCache = read.words;") < choose.index("queueMicrotask(() => {"), "dropped when the stack unwinds"
    assert "nmb.wordsCache = null;" in choose[choose.index("queueMicrotask(() => {") :]


def test_the_words_walk_counts_elements_and_passes_drawings() -> None:
    assert "wordsEl: 1500" in AV
    assert "looked > nmb.budget.wordsEl || nmb.budget.noWords.test(node.localName)" in ROOT_WORDS
    assert ROOT_WORDS.index("nmb.budget.noWords.test(node.localName)") < ROOT_WORDS.index("node.checkVisibility("), "a drawing is passed before the visibility check"
    assert "looked <= nmb.budget.wordsEl" in ROOT_WORDS


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_points_of_one_cell_share_a_hit_test_while_a_place_is_chosen() -> None:
    """L-general-4818: a choice asked 110 to 200 hit tests of points a few px apart."""
    code = (
        "let hits = 0;\nconst nmb = { budget: { cell: 12 }, cells: null, spent() {}, under: (x, y) => { hits += 1; return x < 24 ? 'a' : null; },\n"
        + _body(AV, "  underCell(px, py) {")
        + " };\nconst ask = () => [[1, 1], [11, 11], [13, 1], [40, 1], [45, 2]].map(([x, y]) => nmb.underCell(x, y));\n"
        "const plain = [ask(), hits];\nhits = 0;\nnmb.cells = new Map();\n"
        "process.stdout.write(JSON.stringify([plain, [ask(), hits]]));"
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-800:]
    same = ["a", "a", "a", None, None]
    assert json.loads(run.stdout) == [[same, 5], [same, 3]]
    choose = _fn("nameMarkBuddyChoose")
    assert "nmb.cells = null;" in choose[choose.index("queueMicrotask(() => {") :], "let go with the stack, as the words are"
