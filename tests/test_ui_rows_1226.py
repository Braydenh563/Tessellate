"""L-ui-modernisation-8351..8358: menu rows, focus rings, hover fills, phone targets.

Source text: each fault is a CSS cascade one (specificity, order, a missing slot), measured in the running
app with a browser; the words of the rules are all the suite can hold without one.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import css_text


def _rules(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css):
        yield " ".join(m.group(1).split()), m.group(2)


def test_an_unavailable_menu_row_draws_no_dashed_border():
    css = css_text()
    rules = list(_rules(css))
    dashed = [i for i, (sel, body) in enumerate(rules) if "button.ai-unavailable" in sel and "dashed" in body]
    cleared = [i for i, (sel, body) in enumerate(rules) if ".action-menu .menu-item.ai-unavailable" in sel and "border-style: none" in body]
    assert dashed and cleared and max(cleared) > max(dashed)


def test_a_category_dot_takes_the_icon_slot_in_a_menu():
    slot = [body for sel, body in _rules(css_text()) if "i.category-mark:first-child" in sel]
    assert any("width: 1.25em" in body and "font-size: round(1.15em, 2px)" in body for body in slot)


def test_a_tool_list_icon_never_shrinks_and_the_phone_list_opens_from_its_button():
    rules = list(_rules(css_text()))
    assert any(sel == ".wb-tool-list > .wb-menu-item > svg" and "flex: none" in body for sel, body in rules)
    assert any(sel.endswith(".wb-rail .wb-shape-menu") and "calc(100% + var(--space-1))" in body for sel, body in rules)


def test_narrow_dashboard_words_are_a_full_target_on_touch():
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    block = re.search(r"\.focus-presets-seg button,\s*\.dash-pace-caption > \.link-button \{\s*min-width: var\(--target-min\);", css)
    assert block and "@media (pointer: coarse)" in css[: block.start()][-200:]


def test_the_chat_composer_wears_a_two_pixel_ring():
    shadows = [body for sel, body in _rules(css_text()) if sel == ".chat-dock:focus-within"]
    assert any("inset 0 0 0 1px var(--accent-text)" in body and "border-color: var(--accent-text)" in body for body in shadows)


def test_the_open_phone_sidebar_scrolls_and_a_shut_one_is_not_reported_clipped():
    opened = [body for sel, body in _rules(css_text()) if "#sidebar" in sel and "#skills-sidebar" in sel]
    assert any("overflow-y: auto" in body or "overflow: auto" in body for body in opened)
    sweep = (Path(__file__).parents[1] / "scratchpad/ui-sweeps/errors.js").read_text(encoding="utf-8")
    assert "!e.closest('[inert]')" in sweep
