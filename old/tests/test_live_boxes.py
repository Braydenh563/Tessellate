"""Source text: the drive is a browser's (measured in the app: 3 boxes in cells, quoted boxes 16px inside the bar); Live draws a task in a quote
and in a table cell as a box, where Read does (L-documents-3283, 3284)."""

from tests._app_js import JS_DIR
from tests._app_js import app_js_text


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def test_a_quoted_list_reads_its_marker_after_the_quote_mark():
    live = _js("documents-cm.js")
    assert "const body = line.text.slice(quoted.length);" in live
    assert ".exec(body);" in live
    assert "`.cm-md-${box}.cm-md-li-${depth}`" in _js("documents-cm-theme-rules.js")


def test_a_cells_marker_is_a_box():
    live = _js("documents-cm.js")
    assert "docCellWords(record, ranges, rangeRevealed, row.cells[c]" in live[live.index("const docLiveTablesPass") :]
    cell = _js("documents-cm-widgets.js").split("const docCellWordsFor")[1][:600]
    assert "new DocTaskWidget(" in cell and "inclusiveStart: true" in cell


def test_a_nested_task_on_a_notes_card_stands_under_its_parent():
    """L-documents-3289: the card draws a task inline, so its depth is set on the piece."""
    assert "item.style.marginInlineStart = `${Math.min(depth, 4) * 1.5}em`" in app_js_text()
