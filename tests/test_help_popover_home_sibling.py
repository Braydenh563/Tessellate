"""Source text: the throw needs a sibling moved mid-popover, which no test here can drive.

A help popover going home must not trust a remembered sibling.

`wireHelpPopover` records the panel's parent and next sibling on open and puts
the panel back before that sibling on close. A sibling that has left the
parent meanwhile made `insertBefore` throw (a page error seen five times in
random-click runs at 360 wide, after "About the agent" then "Close"), and the
panel stayed in the wrong tree. The move now falls back to the parent's end.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def test_the_move_home_checks_the_sibling_is_still_there() -> None:
    """Source text: the throw needs a sibling moved while the popover is open, which only a browser can drive."""
    js = app_js_text()
    start = js.index("function wireHelpPopover")
    body = js[start : js.index("\nfunction ", start + 10)]
    calls = re.findall(r"homeParent\.insertBefore\(panel,\s*([^;]+)\);", body)
    assert calls, "the move home is gone: rewrite this test for what replaced it"
    for arg in calls:
        assert arg.strip() != "homeNext", "homeNext is used without checking it is still a child of homeParent"
        assert "homeNext.parentNode === homeParent" in arg, arg
