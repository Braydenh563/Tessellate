"""Source text: the rule is that no board-creating path pushes an undo step that bins the open board (L-whiteboard-84), and a call site is only visible in the script's words.

One Ctrl+Z on a new board used to bin it while it stayed open; the step
`wbBoardMadeStep` is gone and nothing may bring it back.
"""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_no_made_the_board_undo_step():
    """No made the board undo step: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    hits = []
    for p in JS.glob("*.js"):
        if p.name == "app.js":
            continue
        text = p.read_text(encoding="utf-8")
        if "wbBoardMadeStep" in text or "Made the board “" in text:
            hits.append(p.name)
    assert hits == []
