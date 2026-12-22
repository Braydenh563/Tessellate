"""Source text: how far a class change restyles shows only in a Chromium trace, which the unit suite does not run.

Showing a lazy tab restyles its direct children, not its whole pane (L-general-780).

`.tab-page.tab-revealing > :not(.tab-placeholder)` has no class to narrow by, so Chromium restyled every
element under the page each time its class changed: 582 elements and 21 ms at 4x CPU when the Library's
outline left. With the children named, the elements restyled by the Library's first show went from a median
of 4,086 to 2,619, and style work from 259 to 226 ms (five runs each).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = re.compile(r"\.tab-(?:loading|revealing)(?![\w-])[^,{]*[ >]\s*(?:\*|:not\()")


def test_the_detector_knows_the_shape() -> None:
    assert STATE.search(".tab-page.tab-loading > :not(.tab-placeholder) {")
    assert STATE.search(".tab-page.tab-revealing * {")
    assert not STATE.search(".tab-page.tab-loading > .tab-part {")
    assert not STATE.search(".tab-page:not(.hidden, .tab-loading) {")


def test_a_page_state_names_the_children_it_reaches() -> None:
    for path in sorted((ROOT / "frontend/css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        assert not STATE.search(css), f"{path.name}: {STATE.search(css).group(0)}"


def test_every_child_is_named_before_the_page_hides_them() -> None:
    js = (ROOT / "frontend/js/navigation-tabs.js").read_text(encoding="utf-8")
    body = js[js.index("function tabPlaceholder(") :]
    body = body[: body.index("\n}\n")]
    name = body.index('for (const part of page.children) part.classList.add("tab-part");')
    assert name < body.index("page.prepend(ph);") < body.index('page.classList.add("tab-loading");')
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ".tab-page.tab-loading > .tab-part {" in css
    assert ".tab-page.tab-revealing > .tab-part {" in css
