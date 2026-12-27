"""Source text: the box's rest list kept across a close is frontend JS that pytest cannot run, so the test holds the shape of the reuse.

L-general-521: each open rebuilt the rest rows (+599 nodes, 61 ms script, 270 ms task at 4x CPU). The list now lives in find-box.js
(L-general-8506), where a reopen measured 228 ms of long task against 68 without it.
"""

from pathlib import Path

BOX = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "find-box.js").read_text(encoding="utf-8")
RENDER = BOX[BOX.index("  function render() {") : BOX.index("  //: The list's own `scrollTop`")]


def test_the_rest_list_is_kept_only_when_the_same_rows_would_be_drawn():
    assert "const rest = restKey(query, rows);" in RENDER
    kept = RENDER[RENDER.index("if (rest && rest === finderState.rest && results.childElementCount)") :][:400]
    assert "reopened(results, rows);" in kept and "return" in kept
    again = BOX[BOX.index("  function reopened(") :][:300]
    assert "finderState.view.rows = rows;" in again, "fresh actions replace the kept ones"
    assert "light(0);" in again
    assert RENDER.index("finderState.rest = rest;") < RENDER.index("results.replaceChildren()"), "any change draws afresh"


def test_typed_words_are_never_the_kept_list():
    key = BOX[BOX.index("  function restKey(") :][:500]
    assert 'if (query) return "";' in key
    assert "row.label" in key and "row.section" in key
