"""Source text: a stylesheet's media rule cannot run here, so the rule is read as text. L-whiteboard-110.

At 390px the Boards and maps list row (a 20rem title track plus counts and the menu) was 584px wide in a
337px card: the menu sat off the right edge. Measured in a browser; this holds the narrow rule that wraps it.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/library-lazy.css").read_text()


def _narrow_block() -> str:
    for m in re.finditer(r"@media \(max-width: 819\.98px\) \{", CSS):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(CSS[i], 0)
            i += 1
        block = CSS[m.end() : i]
        if ".library-list .library-card," in block:
            return block
    return ""


def test_a_board_row_stacks_on_a_phone_so_nothing_runs_off_the_card():
    """A board row is the Library's one row now (2026-12-22), so the narrow rule is the shared grid's, not a wrap of its own."""
    block = _narrow_block()
    assert block, "no narrow rule for .library-list .library-card"
    # The only track that can grow may also shrink to nothing: no fixed title track is left to push the menu off.
    assert re.search(r"grid-template-columns: max\(1\.75rem, var\(--target-min\)\) auto minmax\(0, 1fr\) auto;", block)
    # The title has the first line, the counts a line of their own under it.
    assert re.search(r"\.library-card-title,[^{]*\{[^}]*grid-row: 1;", block)
    assert re.search(r"library-card-meta,[^{]*\{[^}]*grid-row: 3;", block)
    assert "20rem" not in block
