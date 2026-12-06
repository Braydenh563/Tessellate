"""Source text: the popup file loads lazily in a browser over a laid-out map, so this reads its wiring.

A note's map popup lists notes that name it without a link, one click writes the link (L-graph-30)."""

from __future__ import annotations

from tests._app_js import app_js_text, raw_with_pieces

MENTIONS = raw_with_pieces("graph-popup-mentions.js")
LAZY = raw_with_pieces("lazy-entries.js")


def _fn(name: str) -> str:
    start = MENTIONS.index(f"function {name}(")
    return MENTIONS[start : MENTIONS.index("\n}\n", start)]


def test_the_piece_loads_with_the_graph_after_the_popup() -> None:
    assert LAZY.index("graph-popup-more.js") < LAZY.index("graph-popup-mentions.js") < LAZY.index("graph-minimap.js")


def test_popup_open_draws_the_strip() -> None:
    popup = raw_with_pieces("graph-popup.js")
    assert "renderGraphPopupMentions(entry)" in popup


def test_rows_are_notes_only_once_each() -> None:
    body = _fn("graphMentionRows")
    assert 'm.kind !== "note"' in body and "seen.has(m.id)" in body


def test_the_chip_writes_the_link_then_reloads_the_map() -> None:
    body = _fn("graphMentionChip")
    assert "linkNoteMention(entry.id, m, chipEl)" in body
    assert body.index("ensureModule(\"connections\")") < body.index("linkNoteMention(") < body.index("refreshEntries([entry.id, m.id])") < body.index("renderGraph()")
    assert "linkable === false" in body, "an unlinkable name is disabled with its reason"


def test_the_strip_reads_backlinks_and_guards_a_stale_note() -> None:
    body = _fn("renderGraphPopupMentions")
    assert "/entries/${entry.id}/backlinks" in body
    assert "graphPopupId !== entry.id" in body
    assert "Mentioned, not linked" in body


def test_helpers_are_in_the_global_scope_bundle() -> None:
    assert "linkNoteMention" in app_js_text()
