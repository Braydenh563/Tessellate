"""The Library rows of w-designlook-1226 (L-ui-modernisation-6963 on). Source text throughout: each is a measured
look (computed styles in the running app), and the rule that gives it is all there is to hold."""

from __future__ import annotations

import re

from tests._app_js import frontend_text
from tests._css_paths import css_text

JS = frontend_text("library-render.js") + frontend_text("library-doc-types.js")
CSS = css_text()


def rule(selector: str) -> str:
    found = re.findall(rf"(?m)^\s*{re.escape(selector)} \{{([^}}]*)\}}", CSS)
    assert found, selector
    return "".join(found)


def test_the_library_cards_are_one_height_a_row() -> None:
    assert "display: grid;" in rule("#library-boards-grid:not(.library-list)")
    assert "library-col" not in JS and "watchLibraryColumns" not in JS
    #: A list row's preview is a block of one line, so the clamp reaches cards alone (no exclusion, L-ui-modernisation-3061).
    assert "-webkit-line-clamp: 4;" in rule(".library-note .library-card-preview")
    assert "display: block;" in CSS.split(".library-list .library-card-preview,\n#library-docs-list", 1)[1].split("}", 1)[0]


def test_a_chip_is_plain_words_until_chosen_and_a_run_of_one_time_is_said_once() -> None:
    assert "background: transparent;" in rule("#tab-library .library-chip:not(.active, :hover, :focus-visible)")
    assert 'classList.toggle("library-card-when-repeat"' in JS
    assert "opacity: 0;" in rule(".library-card-when-repeat:not(:hover, :focus-within) .library-card-when")


def test_contents_has_two_sizes_and_the_rail_has_air() -> None:
    quiet = re.search(r"\.contents-count,\n\.contents-heading-row,\n\.contents-row \.library-file-meta \{([^}]*)\}", CSS)
    assert quiet and "var(--text-sm)" in quiet.group(1)
    assert "var(--text-lg)" in rule(".contents-heading-name")
    rail = rule(".contents-rail")
    assert "gap: var(--space-1);" in rail and "padding: var(--ring-room);" in rail


def test_a_pictures_facts_wait_for_the_pointer_and_are_in_its_menu():
    """Source text: hover and touch are only seen in a browser (measured there); these hold the two rules and the menu row."""
    css = css_text()
    assert '.library-image-tile:not(:hover, :focus-within, :has([aria-expanded="true"])) .library-image-meta {\n    opacity: 0;' in css
    assert "@media (hover: none) {\n  .library-image-tile .library-image-meta {\n    display: none;" in css
    assert "label: `ph:clock Added ${relativeTime(image.created_at)}" in frontend_text("library.js")
