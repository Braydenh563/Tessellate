"""Source text: the restyle is measured in a browser (4x CPU, a trace), which pytest has none of; this pins the rules that stop it.

The owner's lag log, 2026-12-22: a press on the companion, slow style after a handler that took no time.

`cursor` is inherited, and the press sets `grabbing` on the face and takes it off again: with Atlas on, 715 parts were
restyled twice a press (97 and 82 ms at 4x CPU). Nothing in the drawing takes the pointer, so it holds its own cursor.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")


def test_the_drawing_does_not_inherit_what_a_press_changes_on_the_face() -> None:
    rule = re.search(r"^#nm-buddy \.nm-buddy-face > :not\(\.nmb-size-grip\) \{([^}]*)\}", CSS, re.M).group(1)
    #: The cursor may be dropped only because the pointer never meets the drawing: the two stand together.
    assert "pointer-events: none;" in rule and "cursor: default;" in rule
