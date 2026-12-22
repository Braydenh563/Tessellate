"""The node popup writes a note only when Save is pressed (INBOX 1769).

History: audit G2 made every way out of the popup (Escape, the X, a click on
the map, another note) save a dirty edit. The owner, 2026-11-11, reversed it:
"I just clicked off the popup and it saved ... it should have canceled unless I
pressed save", with a confirm offering cancel. The test's stated intent moved,
so it now pins the opposite: leaving asks, and only Save calls the PUT route.
"""

from pathlib import Path
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parent.parent
GRAPH = with_pieces("graph.js")


def _fn(name: str, kind: str = "function") -> str:
    start = GRAPH.index(f"{kind} {name}(")
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def test_close_and_switch_both_ask_before_going():
    assert "graphPopupMayLeave()" in _fn("closeGraphPopup", "async function")
    assert "graphPopupMayLeave()" in _fn("openGraphPopup", "async function")


def test_the_card_offers_discard_changes_or_keep_editing():
    body = _fn("graphPopupMayLeave", "async function")
    assert "graphPopupIsDirty()" in body
    assert "confirmDialog(" in body
    assert 'confirmLabel: "Discard changes"' in body
    assert 'cancelLabel: "Keep editing"' in body


def test_the_guard_only_counts_a_loaded_dirty_popup():
    #: The field waits empty under a "Loading the note…" placeholder (DESIGN.md, "Loading, one family"),
    #: not with the words as its text, so the guard reads the loading flag the opener sets.
    assert "graphPopupClean.loading" in _fn("graphPopupIsDirty")
    assert "loading: true" in GRAPH and '"Loading…"' not in GRAPH


def test_nothing_saves_on_the_way_out():
    assert "keepGraphPopupEdit" not in GRAPH
    assert "leaving" not in _fn("saveGraphPopup", "async function")
    # The only callers of the write are the Save button, its chord (Ctrl+S or Ctrl+Enter, L-graph-62) and Enter in the
    # empty tag field (audit a3; its own caller since the tags are chips, 2026-12-22): a press, never a close.
    assert GRAPH.count("saveGraphPopup(") == 4  # the definition, the click, the chord and the field
    assert "saveGraphPopup();\n  });\n});" in GRAPH  # the chord's call is the popup's keydown handler's last line


def test_a_late_save_does_not_close_or_overwrite_the_next_popup():
    body = _fn("saveGraphPopup", "async function")
    assert body.count("graphPopupId === id") >= 2
