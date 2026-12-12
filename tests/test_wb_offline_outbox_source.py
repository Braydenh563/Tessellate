"""Source text: which board writes take the offline path is a choice of call site (L-whiteboard-118), and the live run
in test_wb_offline_outbox.py drives only the clone, the branch and the pasted picture; the picture uploads for a
replaced picture, a fill and a topic would each need their own panel driven, so their call sites are read here."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _fn_body(path: str, name: str) -> str:
    text = (ROOT / "frontend" / "js" / path).read_text(encoding="utf-8")
    start = text.index(name)
    return text[start : start + 2400]


def test_a_card_that_makes_its_note_goes_through_the_board_outbox():
    """Source text: a note card's clone and a mind-map branch make their note and card through
    `wbInstances.outbox.create` with the note's body (L-whiteboard-118), not a bare POST /entries that throws
    offline, and the outbox sends the note first under its own key."""
    for path, name in (("whiteboard-place.js", "async function wbCloneNoteCard"), ("whiteboard-tree.js", "async function wbMindMapAddCard")):
        body = _fn_body(path, name)
        assert 'outbox.create("node"' in body, path
        assert 'apiJson("/entries"' not in body.split("wbEditNodeText")[0], path
    outbox = (ROOT / "frontend" / "js" / "whiteboard-instances.js").read_text(encoding="utf-8")
    assert '"/entries"' in outbox and "-note`" in outbox


def test_a_picture_for_a_board_item_keeps_its_bytes_offline():
    """Source text: replacing a picture, a fill picture and a topic's picture upload through
    `wbInstances.outbox.upload`, which keeps the file on the tab when no server answers (L-whiteboard-118)."""
    for path in ("whiteboard-format.js", "whiteboard-effects.js", "whiteboard-map-strip.js"):
        text = (ROOT / "frontend" / "js" / path).read_text(encoding="utf-8")
        assert "wbInstances.outbox.upload(" in text, path
        assert 'apiJson("/media/upload"' not in text, path
