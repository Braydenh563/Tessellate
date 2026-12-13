"""Source text: the hidden list a screen reader walks is markup in index.html, and no browser or screen reader runs in pytest.

L-world-class-901: the map is a canvas, so its search matches get a hidden
list a screen reader can walk. One item per highlighted note, empty and
hidden when there is no search."""
from pathlib import Path
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "frontend/index.html").read_text()
GRAPH = with_pieces("graph.js")


def test_list_element_is_visually_hidden_and_starts_hidden():
    i = HTML.index('id="graph-search-list"')
    tag = HTML[HTML.rfind("<", 0, i) : HTML.index(">", i)]
    assert tag.startswith("<ul")
    assert "visually-hidden" in tag
    assert " hidden" in tag
    assert "aria-label=" in tag


def test_refresh_fills_one_item_per_match():
    body = GRAPH.split("function graphSearchRefresh(query) {", 1)[1].split("\n}\n", 1)[0]
    assert 'graph-search-list' in body
    assert "found.list" in body
    assert "list.hidden" in body
    assert "replaceChildren" in body
