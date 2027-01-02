"""Source text: INBOX 1904, the owner 2026-12-13: "should the top panels in the other pages like the library also be
floating and sticky like the notes top dock?" Answer taken: yes. Every Library sub-tab dock sticks at the top of
its own scroller (a section scrolls, the sub-tab strip is a sibling above it, so no strip height is needed), on the
Notes dock's opaque ground and edge fade, in the same window as Notes (600x480 and up), all in library-lazy.css
because the boot sheets are at their cap. Measured at 1280x800: the dock stays at y 97.6 (the section's top, 9.6px
under the strip) before and after a 400px scroll, `data-scrolled` toggles, a selection bar (98 to 148) covers the
dock (98 to 144); at 390x844 and 640x400 the dock stays in flow."""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]

CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
START = CSS.rindex("@media (min-width: 600px) and (min-height: 480px) {", 0, CSS.index('  .library-view-section .dock[data-dock-name^="library"] {\n    position: sticky;'))
BLOCK = CSS[START:]
DOCKS = (
    "library", "library-docs", "library-skills", "library-boards", "library-media", "library-links",
    "library-recordings", "library-contents",
)


def test_every_library_dock_is_in_the_sticky_selector_and_the_notes_window():
    assert BLOCK.startswith("@media (min-width: 600px) and (min-height: 480px) {")
    assert '.library-view-section .dock[data-dock-name^="library"] {\n    position: sticky;' in BLOCK
    assert "top: calc(var(--selectbar-top) - var(--ring-room));" in BLOCK
    assert "z-index: calc(var(--layer-stuck) + 1);" in BLOCK
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for name in DOCKS:
        assert re.search(rf'class="dock"[^>]*data-dock-name="{name}"|data-dock-name="{name}"', index), name


def test_the_stuck_dock_stands_off_the_top_so_its_own_edge_shows():
    """The owner, 2026-12-22: "the top dock doesnt properly flaot off the top of the panel". Stuck flush, its top
    border was cut by the scroller. The scroller's top is `--ring-room` above the page's own gutter now
    (L-ui-modernisation-6953), so that much puts the stuck dock where the resting one stands."""
    assert ".library-view-section {\n    --selectbar-top: var(--ring-room);\n  }" in BLOCK


def test_the_all_view_dock_sticks_inside_the_card_that_holds_its_list():
    """Was "a child of the scroller" by `display: contents` on the card, when the list was the card's sibling. The
    card holds the list now (L-ui-modernisation-543, tests/test_library_all_panel_543.py), so the dock's sticky
    range is the list's, the shape the other docks stick in; the intent (the dock stays over its list) is the same."""
    assert "display: contents" not in BLOCK.split("}\n}\n")[0]


def test_the_stuck_dock_takes_the_opaque_ground_and_fades_its_edges():
    sel = '.library-view-section .dock[data-dock-name^="library"][data-scrolled="1"]'
    stuck = BLOCK[BLOCK.index(f"{sel} {{") :].split("}")[0]
    for line in ("border-color: var(--border);", "border-radius: var(--radius-lg);", "background: var(--modal-bg-opaque);", "box-shadow: var(--shadow-sm);"):
        assert line in stuck, line
    assert "linear-gradient(to bottom, var(--modal-bg-opaque), transparent)" in BLOCK
    # The geometry is pinned in tests/test_dock_bleed_1214.py.
    assert "backdrop-filter" not in BLOCK


def test_the_scroll_marker_marks_the_library_docks():
    js = frontend_text("shell-reminders.js")
    assert "[data-dock-name=notes], [data-dock-name^=library]" in js
