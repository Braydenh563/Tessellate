"""Source text: the finder is browser-only code, so its behaviour is read from the source. L-chat-958 and L-chat-959: Find anything draws no suggestion list under its own results, a row's snippet
does not open with its title again, and "In Default space" is left off when every row says it."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_space_is_left_off_when_every_row_says_the_same_one():
    js = (ROOT / "frontend/js/search.js").read_text(encoding="utf-8")
    assert "rows.every((row) => row.where === rows[0].where)" in js and 'oneSpace ? "" : hit.where' in js


def test_the_suggestion_list_stays_down_while_results_are_drawn_under_the_box():
    js = (ROOT / "frontend/js/search-suggest.js").read_text(encoding="utf-8")
    assert 'input.id === "finder-input"' in js and '.finder-row' in js


def test_a_snippet_that_opens_with_the_row_title_drops_it():
    js = (ROOT / "frontend/js/search-kinds.js").read_text(encoding="utf-8")
    assert "while (hit.title && own.startsWith(hit.title))" in js
