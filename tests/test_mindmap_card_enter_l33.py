"""Source text: the card editor's keys run in a browser, so `wbEditNodeText` is read as text. L-mindmap-33.

Enter that finished a note card's text also added a branch beside it when the save ran at once (the
text unchanged, or a waiting card offline): `finish` took down the card's keydown guard and the
editor before that same Enter had bubbled past the card, so the board's Enter-adds-a-sibling handler
saw it with the card selected and nothing being typed in. Measured 2026-12-12 on a board and a map:
cards 1 to 2 on one Enter (server 2), offline 2 to 3. The guard now stays up until the key is done.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TREE = (ROOT / "frontend/js/whiteboard-tree.js").read_text()


def _finish() -> str:
    start = TREE.index("const finish = async (save) => {")
    return TREE[start : TREE.index("\n    };", start)]


def test_the_key_that_finishes_the_card_cannot_reach_the_board():
    body = _finish()
    # Taken down a task later, so the Enter (or Escape) still in flight is stopped at the card.
    assert "setTimeout(() => listening.abort(), 0)" in body
    assert "\n      listening.abort();" not in body


def test_the_guard_is_on_the_card_content():
    assert 'content.addEventListener("keydown", (event) => event.stopPropagation()' in TREE
