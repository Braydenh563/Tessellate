"""Source text: a stylesheet's media rule cannot run here, so the rule is read as text. L-whiteboard-110.

At 390px the Boards and maps list row (a 20rem title track plus counts and the menu) was 584px wide in a
337px card: the menu sat off the right edge. Measured in a browser; this holds the narrow rule that wraps it.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/library-lazy.css").read_text()


def _narrow_block() -> str:
    for m in re.finditer(r"@media \(max-width: 599\.98px\) \{", CSS):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(CSS[i], 0)
            i += 1
        block = CSS[m.end() : i]
        if ".library-list .library-board-card" in block:
            return block
    return ""


def test_a_board_row_wraps_on_a_phone_so_nothing_runs_off_the_card():
    block = _narrow_block()
    assert block, "no narrow rule for .library-list .library-board-card"
    assert re.search(r"\.library-list \.library-board-card \{[^}]*flex-wrap: wrap;", block)
    # The fixed 20rem title track must not apply there, and the counts take a line.
    assert re.search(r"library-card-title \{[^}]*flex: 1 1 4rem;", block)  # the basis 8rem became 4rem so the menu stays on the line (spacing.js orphan, 73609149a)
    assert re.search(r"library-card-meta \{[^}]*flex: 1 0 100%;", block)
