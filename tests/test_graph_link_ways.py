"""The graph offers the ways to link two notes the rest of the app does (L-graph-27): choose from your notes, and suggestions by meaning, on the existing APIs."""

from __future__ import annotations

from tests._app_js import raw_with_pieces

POPUP = raw_with_pieces("graph-popup-more.js")
#: The runs the menu hands to (`graphPopupRuns`) live in graph-popup.js.
RUNS = raw_with_pieces("graph-popup.js")


def _action(key: str) -> str:
    """The action's entry, and the run it hands to in `graphPopupRuns` (graph-popup.js) when it has one."""
    start = POPUP.index(f'key: "{key}"')
    body = POPUP[start : POPUP.index("\n    },", start)]
    if f"graphPopupRuns.{key}(" in body:
        at = RUNS.index(f"  async {key}(entry) {{", RUNS.index("const graphPopupRuns = {"))
        body += RUNS[at : RUNS.index("\n  },", at)]
    return body


def test_link_to_picks_a_note_then_asks_how_they_connect() -> None:
    body = _action("linkto")
    assert "pickEntryDialog(" in body and "linkByDrop(" in body
    assert "closeGraphPopup()" in body
    assert "other.id === entry.id" in body or "picked.id === entry.id" in body


def test_suggest_links_reads_related_notes_and_reuses_the_chip_row() -> None:
    body = POPUP[POPUP.index("async function graphSuggestLinks(") :]
    body = body[: body.index("\n}\n")]
    assert "/entries/${entry.id}/related" in body
    assert 'ensureModule("notePanels")' in body and "similarNoteRow(" in body
    assert "graphAdjacency" in body, "notes already linked are not offered again"
    assert "graph-popup-suggest" in body
    assert 'key: "suggest"' in POPUP


def test_the_rows_leave_a_stale_strip_behind_never() -> None:
    body = POPUP[POPUP.index("function renderGraphPopupActions(") :]
    body = body[: body.index("\n}\n")]
    assert "graph-popup-suggest" in body and "remove()" in body
