"""Source text: a layout number (a dock wider than its window at a 200% root font) is measured in a browser sweep; this pins the rule that fixed it.

L-ui-modernisation-607: `.dock-actions` was `flex: 0 0 auto` on one nowrap row, so at a 200% root font the dashboard's four actions (624 px) overflowed the 608 px dock and the ⋯ stood 20 px past the window (1280 wide: right edge 1300). Shrinkable and wrapping it fits (0 elements past the window on Dashboard, Notes, Chat, Library, Timeline, Reminders; the tab strips scroll inside themselves).
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_the_dock_actions_group_shrinks_and_wraps_instead_of_overflowing():
    rule = re.search(r"\.dock-actions \{\s*margin-left: auto;(.*?)\n\}", CSS, flags=re.S)
    assert rule, "the .dock-actions rule with margin-left: auto is gone"
    body = rule.group(1)
    assert "flex: 0 1 auto;" in body and "flex-wrap: wrap;" in body and "max-width: 100%;" in body
