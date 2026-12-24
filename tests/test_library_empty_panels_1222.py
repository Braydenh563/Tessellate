"""Source text: what stands on screen in an empty space is only seen in a browser (measured there with a sweep of every
Library tab, twice each, 2026-12-22); these hold the lines that made it right.

The owner: placeholders stayed on Boards & maps beside "No boards yet", and the panels stopped half way down the window."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def test_the_boards_gallery_clears_placeholders_before_it_can_return_early():
    body = frontend_text("boards-gallery.js").split("async function renderLibraryBoardsGallery() {", 1)[1].split("\n}\n", 1)[0]
    cleared = re.search(r"^  clearSkeletons\(grid\);$", body, re.M)
    assert cleared, "cleared on a condition: the sub-tab's own placeholders stay for good when nothing changed"
    assert cleared.start() < body.index("text === libraryBoardsLastText) return;")


def test_the_boards_press_draws_no_placeholders_over_a_known_empty_page():
    text = (JS / "library-selectbars.js").read_text(encoding="utf-8")
    line = next(row for row in text.splitlines() if 'showSkeletons($("library-boards-grid")' in row)
    assert 'library-boards-empty' in line


def test_every_library_panel_fills_the_window_and_centres_its_empty_state():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = css.split(".library-view-section > section.card,\n#wb-boards-landing > section.card {", 1)[1].split("}", 1)[0]
    assert "min-height: 100%" in rule and "display" not in rule, "tests/test_library_panel_layout_1222.py says why"
    empty = css.split(":has(> .empty-state:not(.hidden), .recordings-empty, .contacts-empty) {", 1)[1].split("\n}\n", 1)[0]
    assert "flex-direction: column" in empty and "margin-block: auto" in empty
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    for view in ("documents", "docs", "media", "links", "contacts", "recordings", "contents"):
        after = page.split(f'id="library-view-{view}"', 1)[1]
        assert re.search(r"<section class=\"card[^\"]*\"", after[:400]), f"{view} has no panel the rule reaches"


def test_the_centring_rule_reaches_a_list_inside_its_pane_and_the_one_action_is_filled():
    """The Recordings list moved into `.beside-list` and its empty state went back to the top of the panel;
    All's Create and Open recorder were text buttons where every other tab's was filled (seen 2026-12-23)."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "& > .beside-list > :is(.contacts-list, .recordings-list) {" in css
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    assert 'id="recordings-list"' in page.split('<div class="beside-list"><ul ')[-1][:40]
    assert 'id="library-empty-create" class="small hidden"' in page
    assert 'record.className = "small"' in (JS / "meetings-recordings.js").read_text(encoding="utf-8")


def test_a_kind_row_with_nothing_to_choose_is_not_drawn():
    body = (JS / "library-doc-types.js").read_text(encoding="utf-8").split("function renderLibraryFilters() {", 1)[1].split("\n}\n", 1)[0]
    assert 'box.classList.toggle("hidden", !box.querySelector(".library-chip:not(.is-empty):not(.active)"));' in body


def test_a_folded_captions_button_says_one_name():
    """On a phone the folded button read "Captions Live captions": the fold adds the title unless the word is marked."""
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    button = page.split('id="recordings-captions"', 1)[1].split("</button>", 1)[0]
    assert '<span class="dock-word">Captions</span>' in button
