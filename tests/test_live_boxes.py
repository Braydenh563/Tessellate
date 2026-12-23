"""Source text: the drive is a browser's (measured in the app: 3 boxes in cells, quoted boxes 16px inside the bar); Live draws a task in a quote
and in a table cell as a box, where Read does (L-documents-3283, 3284)."""

from tests._app_js import JS_DIR


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def test_a_quoted_list_reads_its_marker_after_the_quote_mark():
    live = _js("documents-cm.js")
    assert "const body = line.text.slice(quoted.length);" in live
    assert ".exec(body);" in live
    assert "`.cm-md-${box}.cm-md-li-${depth}`" in _js("documents-cm-theme-rules.js")


def test_a_cells_marker_is_a_box():
    live = _js("documents-cm.js")
    tables = live[live.index("const docLiveTablesPass") :]
    assert "new DocTaskWidget(" in tables and "inclusiveStart: true" in tables
