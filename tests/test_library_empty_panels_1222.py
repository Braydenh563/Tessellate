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


def test_every_library_panel_fills_the_window_and_starts_its_empty_state_at_the_top():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = css.split(".library-view-section > section.card,\n#wb-boards-landing > section.card {", 1)[1].split("}", 1)[0]
    assert "min-height: 100%" in rule and "display" not in rule, "tests/test_library_panel_layout_1222.py says why"
    #: Every empty state starts where the first row would (L-ui-modernisation-6964): none is pushed to the middle of the panel.
    assert ".recordings-empty, .contacts-empty)" not in css and ".dock .dock-group[inert] {" in css
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    for view in ("documents", "docs", "media", "links", "contacts", "recordings", "contents"):
        after = page.split(f'id="library-view-{view}"', 1)[1]
        assert re.search(r"<section class=\"card[^\"]*\"", after[:400]), f"{view} has no panel the rule reaches"


def test_an_empty_page_dims_its_finding_controls_in_one_place():
    """Source text: `nounCount.dock` knows the count is nothing, so it alone switches the dock's search, sort and filter off."""
    body = frontend_text("library-doc-types.js").split("nounCount.dock = function", 1)[1].split("\n};\n", 1)[0]
    assert 'querySelectorAll(".dock-find, .dock-arrange")) group.inert = idle;' in body
    assert '!of && dock !== "library"' in body


def test_a_kind_row_with_nothing_to_choose_is_not_drawn():
    body = (JS / "library-doc-types.js").read_text(encoding="utf-8").split("function renderLibraryFilters() {", 1)[1].split("\n}\n", 1)[0]
    # Moved 2026-12-27 (L-general-10653): the row also holds what a search found elsewhere, so that alone draws it.
    assert 'box.classList.toggle("hidden", !beside.length && !box.querySelector(".library-chip:not(.is-empty):not(.active)"));' in body


def test_a_folded_captions_button_says_one_name():
    """On a phone the folded button read "Captions Live captions": the fold adds the title unless the word is marked."""
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    button = page.split('id="recordings-captions"', 1)[1].split("</button>", 1)[0]
    assert '<span class="dock-word">Captions</span>' in button
