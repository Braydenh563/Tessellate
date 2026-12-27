"""Source text: a blur is drawn by the browser's compositor (looked at in both themes, 2026-12-24); what is pinned here is which
bars are glass, the floors that keep their words readable, and that glass off or high contrast leaves them opaque. The
owner, 2026-12-24: "loses glass on scroll", "the formatting toolbar doesn't get any glass look either"."""

import re
from pathlib import Path

import pytest

from tests._app_js import frontend_text

CSS = Path("frontend/css/glass-bars-lazy.css").read_text(encoding="utf-8")
RULES = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def test_every_rule_waits_for_glass_and_steps_back_for_high_contrast():
    tops = [head.strip() for head in re.findall(r"(?m)^([^\s}][^{]*)\{", RULES)]
    gate = ':root:not([data-glass="off"]):not([data-contrast="on"])'
    assert tops[0] == gate and {head.split()[0] for head in tops[1:]} <= {"@supports", "@keyframes"}
    for block in re.findall(r"(?ms)^@supports.*?^\}", RULES):
        assert gate in block


def test_the_ground_and_the_blur_have_floors():
    assert "max(var(--glass-opacity), 0.45)" in RULES and "max(var(--glass-blur), 10px)" in RULES
    loose = [line for line in RULES.splitlines() if "backdrop-filter:" in line and not re.search(r"var\(--(bar-blur|glass-filter)\)|none", line)]
    assert loose == [], "one blur for every bar"


@pytest.mark.parametrize(
    "bar",
    [
        '#tab-notes .notes-subtabs[data-scrolled="1"]',
        ".note-composer > .note-toolbar",
        "#tab-documents.doc-focus #doc-toolbar",
        ".layout-sidebar-collapsed > .sidebar-collapsed.sidebar-collapsed:hover",
        ".layout-sidebar-collapsed > .sidebar-collapsed.sidebar-collapsed:is(:focus-visible, :has(:focus-visible))",
    ],
)
def test_the_bars_the_owner_named_are_panes(bar):
    assert bar in RULES.split("backdrop-filter: var(--bar-blur)")[0]


def _rule(selector):
    return RULES.split(selector)[1].split("{", 1)[1].split("}")[0]


def test_a_bar_with_nothing_behind_it_draws_no_slab():
    """The owner, 2026-12-25: the "documents tab formatting bars don't have glass look". The strip is above the box that
    scrolls (bar bottom 164, text from 169), so it is bare on its card's own glass."""
    rule = _rule("#tab-documents:not(.doc-focus) #doc-toolbar")
    assert "background: transparent" in rule and "backdrop-filter: var" not in rule


def test_the_librarys_strip_is_a_pane_that_looks_the_same_scrolled():
    """The owner, 2026-12-26: "The Library's tabs have no glass"; 2026-12-25: the top rows "lose the rounded edges and
    change in background" as the page scrolls. So one rule for both states: the card's glass, rounded."""
    rule = _rule("#tab-library .library-subtabs,\n  #tab-library .library-subtabs[data-scrolled=\"1\"]")
    for part in ("background: var(--card)", "backdrop-filter: var(--glass-filter)", "border-radius: var(--radius-strip)", "box-shadow: none"):
        assert part in rule, part


def test_nothing_clips_the_librarys_section_so_its_dock_can_blur():
    """A `clip-path` on the section is a backdrop root: the pane's blur drew nothing, titles under it sharp at 18px
    (measured in Chromium: largest step between pixels under the dock 109 with it, 1 without)."""
    assert "clip-path" not in RULES
    pane = RULES.split('.dock[data-dock-name^="library"][data-scrolled="1"]::before {')[2].split("}")[0]
    assert "inset-block-start: calc(-1 * var(--ring-room))" in pane


def test_dialogs_are_glass_with_more_ground_than_a_bar():
    """The owner, 2026-12-25: "should other popup panels have a bit of a glass aesthetic like the settings". At a bar's
    45% a light window was mid grey under grey words; 82% in the light and 55% in the dark read (Statistics, both themes)."""
    floors = re.findall(r":where\(\.card\.modal-card\)[^{},]*,[^{},]*:where\(\.card\.space-dialog\):not\(\.appearance-panel\)\s*\{\s*background:[^;]*max\(var\(--glass-opacity\), ([\d.]+)\)", RULES)
    assert floors == ["0.82", "0.55"]


def test_a_stuck_dock_blurs_from_its_layer_not_itself():
    """A dock with its own blur is the backdrop its layer sees, so the layer would smear nothing."""
    dock = RULES.split('.dock[data-dock-name="notes"][data-scrolled="1"],')[1].split("}")[0]
    assert "backdrop-filter: none" in dock and "background: transparent" in dock


def test_the_maps_dock_is_the_head_of_its_card_not_a_box_in_it():
    """The owner, 2026-12-26: "the glass in the graph top dock doesnt look right". With the Opacity dial at its full the
    bars' ground is solid, so in Classic dark the dock was rgb(24 27 37) on a card near rgb(54 58 78), with a border, a
    rim and a shadow of its own 8px inside the card's; the Library's dock is bare on its card. Drawn now on the card's own
    tint, and never under 44%: a panned map's darkest dot under it leaves its words 5.6:1 or more at the dial's least."""
    shared = RULES.split(".graph-overlay .dock[data-dock-name=\"graph\"],\n  .graph-legend-row {")[1].split("}")[0]
    assert "color(from var(--card) srgb r g b / calc(max(var(--glass-opacity), 0.8) * 0.55))" in shared and "backdrop-filter: var(--bar-blur)" in shared
    base = Path("frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
    #: The head's shape holds with glass off too (L-graph-8200), so it lives in the map's own sheet.
    head = base.split('.graph-overlay .dock[data-dock-name="graph"] {')[1].split("}")[0]
    assert "box-shadow: none" in head and "border-color: transparent transparent var(--border)" in head


def test_the_maps_card_keeps_its_glass_on_a_layer_so_its_dock_can_blur_the_map():
    """With a background scene on the card blurs what is behind it, and a dock inside a blurred box smeared nothing:
    a dot panned under it stayed sharp (Aurora, 35% opacity)."""
    card = '#graph-card:not(:root:not([data-bg-art="on"]) .graph-fullscreen)'
    assert "backdrop-filter: none" in _rule(card + ",") and "backdrop-filter: var(--glass-filter)" in _rule(card + "::before")


def test_no_other_sheet_uses_the_bars_blur():
    from pathlib import Path

    assert [p.name for p in Path("frontend/css").glob("*.css") if "--bar-blur" in p.read_text(encoding="utf-8")] == ["glass-bars-lazy.css"]


def test_glass_on_loads_the_sheet():
    assert 'ensureModule("glassBars")' in frontend_text("settings.js")


def test_nothing_that_holds_a_stuck_dock_is_clipped():
    """A `clip-path` ancestor is the backdrop's root in Chromium: the Library dock's blur saw no rows, and card titles
    read straight through it (L-ui-modernisation-6554)."""
    assert ".library-view-section" not in "".join(part for part in RULES.split("}") if "clip-path" in part)


def test_frosted_is_paler_than_thick_in_the_dark():
    """The owner, 2026-12-26: "Frosted and thick glass look nearly the same in the dark". Measured on the Notes card in
    every glass look's palette: a step darker by 3 before, paler by 10 to 13 now, its quiet words at 5.8:1 or more."""
    veil = "color-mix(in srgb, white 6%, var(--card))"
    assert f"background-color: {veil}" in _rule(':where(&[data-mode="dark"][data-glass-frost="on"]) .card:not(:where(.modal-card, .space-dialog))')
    assert f"background: {veil}" in _rule('&[data-mode="dark"][data-glass-frost="on"] #tab-notes #browse::before')
    assert "root.dataset.glassFrost =" in frontend_text("settings.js")
