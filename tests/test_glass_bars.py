"""Source text: a blur is drawn by the browser's compositor (looked at in both themes, 2026-12-24); what is pinned here is which
bars are glass, the floors that keep their words readable, and that glass off or high contrast leaves them opaque. The
owner, 2026-12-24: "loses glass on scroll", "the formatting toolbar doesn't get any glass look either"."""

import re

import pytest

from tests._app_js import frontend_text

CSS = open("frontend/css/glass-bars-lazy.css", encoding="utf-8").read()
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
        '#tab-library .library-subtabs[data-scrolled="1"]',
        ".note-composer > .note-toolbar",
        "#tab-documents #doc-toolbar",
        '.graph-overlay .dock[data-dock-name="graph"]',
        ".layout-sidebar-collapsed > .sidebar-collapsed.sidebar-collapsed:hover",
        ".layout-sidebar-collapsed > .sidebar-collapsed.sidebar-collapsed:is(:focus-visible, :has(:focus-visible))",
    ],
)
def test_the_bars_the_owner_named_are_panes(bar):
    assert bar in RULES.split("backdrop-filter: var(--bar-blur)")[0]


def test_a_stuck_dock_blurs_from_its_layer_not_itself():
    """A dock with its own blur is the backdrop its layer sees, so the layer would smear nothing."""
    dock = RULES.split('.dock[data-dock-name="notes"][data-scrolled="1"],')[1].split("}")[0]
    assert "backdrop-filter: none" in dock and "background: transparent" in dock


def test_no_other_sheet_uses_the_bars_blur():
    from pathlib import Path

    assert [p.name for p in Path("frontend/css").glob("*.css") if "--bar-blur" in p.read_text(encoding="utf-8")] == ["glass-bars-lazy.css"]


def test_glass_on_loads_the_sheet():
    assert 'ensureModule("glassBars")' in frontend_text("settings.js")
