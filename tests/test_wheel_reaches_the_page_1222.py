"""Source text: whether a wheel is swallowed is a CSS property the browser applies, so the rule is pinned where it is written.

The owner, 2026-12-22: "I opened the sources button under a chat response but when I hovered my mouse over it I could no
longer two finger scroll". `overscroll-behavior: contain` holds the wheel on a scroll container with nothing to scroll
too (Chromium 159: 0 of 1,680px moved over a 50px box, all of it without the property)."""

import re
from pathlib import Path

CSS = Path("frontend/css")

#: Layers that stand over a page, and surfaces that fill their own pane: nothing behind them should move.
CONTAINS = {
    ".modal-card", ".modal-content", ".graph-overlay .graph-options", "#notes-rail", ".page-aside", ".graph-popup", ".note-picker-list",
    ".media-pick-grid", ".manage-cat-scroll", ".rich-picker-list", ".doc-dictionary-dialog > .doc-dictionary-body",
    "#wb-boards-landing", ".select-menu", ".wb-help-sections", ".action-menu, .doc-dock-menu-list, .wb-board-menu, .ocr-region-popover, .help-popover",
    ".wb-side-section", ".wb-sidebar .wb-sidebar-panel", ".wb-pages-list", '.wb-side-section[data-side-panel="map"]',
    ".wb-export-body", ".dash-look-body", ".icon-picker-list", ".bookmark-groups-list", ".ocr-regions", ".wb-affinity-list",
    ".wb-format-body", ".lightbox-info", ".lightbox .lightbox-filmstrip", ".manual-contents", ".manual-topics",
    ".sp-viewport", ".stats-body",
    # The Activity popup's one scrolling part, and the two panes of the OCR workspace, which covers the page.
    ".activity-scroll", ".ocr-page", ".ocr-rail",
    # The chart maker's one scrolling part: a sheet over the page, its head and foot standing still.
    ".chart-maker-body",
    # The three panes of the meeting page, a sheet that covers the window.
    ".meeting-page .mp-left, .meeting-page .mp-main, .meeting-page .mp-side",
    # The new design's sheets and its More menu, each over the page.
    ':root[data-design="blend"] .sheet-card, :root[data-design="blend"] .sheet-list, :root[data-design="blend"] .blend-more-menu',
}  # fmt: skip


def _containers() -> set[str]:
    found = set()
    for path in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for rule in re.finditer(r"([^{};]+)\{([^{}]*)\}", text):
            if re.search(r"overscroll-behavior(-y)?:\s*contain", rule.group(2)):
                found.add(" ".join(rule.group(1).split()))
    return found


def test_only_a_layer_or_a_whole_pane_keeps_the_wheel_to_itself():
    extra = _containers() - CONTAINS
    assert not extra, f"a box inside a scrolling page swallows the wheel when it is short: {sorted(extra)}"


def test_the_list_names_only_rules_that_exist():
    assert not CONTAINS - _containers()


def test_the_source_cards_and_an_opened_note_hand_the_wheel_on():
    for selector in (".chat-sources-grid", "entry-long"):
        assert not any(selector in found for found in _containers()), selector
