"""INBOX 1471: a second click on the note whose panel is open closes it.

The owner: "if I click on a graph node and it shows the popup, if I click on
the same one again the popup should close". A click on another note still
switches the panel (`openGraphPopup` re-targets it), Escape and a click on
empty canvas still close it, and Enter or Space on the focused note toggles it
the same way. Measured with a real mouse by a Playwright sweep at 1440 by 900:
click 1 shown, click 2 hidden, click 3 shown, another note switched, Escape and
an outside click hid it, Enter and Space each toggled.
"""

from pathlib import Path
from tests._js_scope import canvas_text
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parents[1]
GRAPH = with_pieces("graph.js")
CANVAS = canvas_text()


def _function(source: str, name: str, kind: str = "function") -> str:
    start = source.index(f"{kind} {name}(")
    return source[start : source.index("\n}\n", start)]


def test_the_open_check_needs_the_same_note_and_a_visible_panel() -> None:
    body = _function(GRAPH, "graphPopupShows")
    assert "graphPopupId === node.id" in body
    assert 'classList.contains("hidden")' in body


def test_a_click_on_the_open_note_closes_before_it_would_reopen() -> None:
    body = _function(CANVAS, "gcClickNode")
    assert body.index("graphPopupShows(node)") < body.index("openGraphPopup(")
    assert "closeGraphPopup();" in body[body.index("graphPopupShows(node)") :]


def test_enter_and_space_toggle_the_same_way() -> None:
    # The category-focus branch also tests Enter/Space (with Escape); the note toggle is the bare form.
    start = GRAPH.index('if (event.key === "Enter" || event.key === " ") {')
    assert "graphEnterNode(current);" in GRAPH[start : start + 120]
    block = GRAPH[GRAPH.index("function graphEnterNode(") :][:900]
    assert "graphPopupShows(current)" in block and "closeGraphPopup(true)" in block
    assert "gcClickNode(" in block, "opening is the click's own (`openGraphPopup` for a note)"
