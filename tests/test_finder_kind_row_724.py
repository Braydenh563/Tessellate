"""Source text: layout and fit need a real browser (the sweep measured it), so this pins the structure. L-chat-724: Find anything's kind row is one line ordered by count."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_the_kind_row_is_one_nowrap_row_with_a_more_menu() -> None:
    css = _read("frontend/css/07-whiteboard-misc.css")
    block = css.split(".finder-filters {", 1)[1].split("}", 1)[0]
    block += css.split(".finder-filters {", 2)[2].split("}", 1)[0]
    assert "flex-wrap: nowrap" in block
    js = _read("frontend/js/search-filters.js")
    assert 'labelledMenu("More"' in js
    assert "EMPTY_SHOWN = 5" in js
    # zero-match kinds sit greyed at the bottom of More, and a pick takes the last visible slot
    assert '? "none" : "found"' in js and "disabled: none" in js
    assert "chosen" in js


def test_the_row_is_built_by_the_lazy_search_bundle_and_search_calls_it() -> None:
    assert '"/js/search-filters.js"' in _read("frontend/js/app.js")
    assert "finderState.filters.render()" in _read("frontend/js/search.js")


def test_the_row_no_longer_scrolls_sideways() -> None:
    html = _read("frontend/index.html")
    tag = html.split('id="finder-filters"', 1)[1].split(">", 1)[0]
    assert "scroll-row" not in tag and "edge-fade" not in tag


def test_the_menu_helper_greys_unavailable_items() -> None:
    src = _read("frontend/js/sheets-selects.js")
    assert "menu-item-unavailable" in src and 'aria-disabled' in src


def test_help_and_guide_say_the_row_stays_on_one_line() -> None:
    assert "More holds the rest" in _read("src/tessellate/ai/help_topics_more.py")
    assert "More holds the rest" in _read("frontend/index.html")
