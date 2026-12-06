"""Source text: a blocking wheel region and a style invalidation are browser internals, so the wiring is asserted, not the cost.

L-general-160: two page-wide costs a Timeline scroll paid, taken off the page.

Traced at 4x CPU over 15 wheel ticks with 2,000 notes: the document carried a
non-passive wheel listener (the companion's), which made the whole window a
blocking wheel region, and `.card:has(details.dock-menu[open])` was re-checked
for every row the feed built (300 `Affected by :has()` marks on the card).
"""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
AV = frontend_text("avatars.js")
MENUS = (ROOT / "frontend/js/menus.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_no_blocking_wheel_listener_sits_on_the_document():
    assert not re.search(r'document\.addEventListener\(\s*"wheel"[^;]*passive: false', AV, re.S)
    assert 'buddy.addEventListener("wheel", nameMarkBuddyWheel, { passive: false });' in AV


def test_the_companions_wheel_handler_reads_its_own_element():
    start = AV.index("function nameMarkBuddyWheel(event) {")
    body = AV[start : AV.index("\n  }\n", start)]
    assert "event.currentTarget" in body and "buddy.contains(event.target)" in body
    assert "if (nmb.grabbed || nmb.flight) return event.preventDefault();" in body


def test_a_card_with_an_open_dock_menu_is_a_class_not_a_has():
    rules = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    assert not re.search(r"\.card[^{]*:has\(details\.dock-menu", rules)
    assert ".card:not(.doc-main).dock-menu-open," in rules
    assert 'document.addEventListener("toggle"' in MENUS and '"dock-menu-open"' in MENUS
