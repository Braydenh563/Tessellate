"""Source text: a forced layout is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1107, 1111 (L-general-574): `switchTab` focused the arriving page while focus sat on the body (a jump from Tasks to a
note, a chord, the palette): `focus()` settles style and layout, 49 + 22ms at 4x on a 1,000-element page, inside the call.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABS = (ROOT / "frontend" / "js" / "navigation-tabs.js").read_text(encoding="utf-8")


def test_the_arriving_page_takes_focus_after_the_frame_not_inside_the_switch():
    assert "document.activeElement === document.body) focusArrivingPage(name);" in TABS
    block = TABS[TABS.index("function focusArrivingPage(name) {") :][:500]
    assert "afterFrames(() => setTimeout(() => {" in block
    # Checked again then: a field focused meanwhile keeps it, and a tab left meanwhile is not pulled back.
    assert 'prefs.get("activeTab") !== name' in block  # unset reads as "", which no tab is named
    assert block.index("afterFrames(") < block.index("focus({ preventScroll: true })")
