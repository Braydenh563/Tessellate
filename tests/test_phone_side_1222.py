"""Source text: insets, the keyboard and a coarse pointer need a phone-shaped browser, which pytest has not.
The phone, upright and on its side (UI_MODERNISATION_PLAN, "the phone on its side is a phone").

`scratchpad/ui-sweeps/iphone1011.js` measures all of this in a browser at 390x844,
360x740 and 844x390; these hold the causes, so a missing rule fails without one."""

import re

import pytest
from tests._css_paths import CSS_DIR, CSS_FILES

SIDE = "(min-width: 600px) and (max-height: 520px) and (pointer: coarse)"
SIDE_CSS = "phone-side-lazy.css"


def frontend_text(name: str) -> str:
    return (CSS_DIR.parent / "js" / name).read_text(encoding="utf-8")


def css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S)


def rule(sheet: str, selector: str) -> str:
    for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css(sheet)):
        if selector in [part.strip() for part in re.split(r",(?![^()]*\))", selectors)]:
            return body
    raise AssertionError(f"{selector} is not in {sheet}")


def test_a_phone_on_its_side_is_asked_for_in_one_place():
    status = frontend_text("status-bar.js")
    assert f'const PHONE_SIDE = window.matchMedia("{SIDE}")' in status
    assert '"/css/phone-side-lazy.css"' in status and "data-phone-side" in status
    assert "`${PHONE_TABS}, ${PHONE_SIDE.media}`" in frontend_text("phone-shell.js")
    assert "matchMedia(PHONE_STATUS)" in frontend_text("whiteboard-bar.js")
    assert CSS_DIR / SIDE_CSS in CSS_FILES


def test_its_rules_touch_nothing_else():
    """The sheet stays loaded once a phone is turned back, so every rule in it carries the attribute."""
    for selectors in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{", css(SIDE_CSS)):
        if selectors.strip().startswith("@"):
            continue
        for part in re.split(r",(?![^()]*\))", selectors):
            assert part.strip().startswith(":root[data-phone-side]"), part.strip()


@pytest.mark.parametrize("sheet", ["board-lazy.css", "library-lazy.css", "09-editor.css"])
def test_the_board_has_the_phones_one_row_bar_on_its_side(sheet):
    """The full rail took two rows there, 99px of a 308px board."""
    assert f"@media (max-width: 599.98px), {SIDE} {{" in css(sheet)


def test_a_shape_tools_caret_leaves_its_picture_room():
    """At a finger's size the caret was drawn 44px wide and the shape 0px."""
    assert "padding: calc(var(--target-min) * 0.38)" in css("board-lazy.css")
    toggle = rule("board-lazy.css", "#wb-tools-panel .wb-shape-picker > button:has(> .wb-shape-caret)")
    assert "width: auto" in toggle and "aspect-ratio: auto" in toggle


def test_a_dock_is_lifted_by_the_part_of_the_keyboard_that_covers_it():
    """The whole keyboard was paid on top of what the dock already stood over: Chat's box floated 113px above the keys."""
    tokens = css("00-tokens-shell.css")
    lift = re.search(r"--dock-bottom-inset: ([^;]+);", tokens).group(1)
    for part in ("--page-bottom", "--status-bar-h", "--bottom-tabs-h"):
        assert f"- var({part})" in lift
    assert "- env(safe-area-inset-bottom, 0px)" in lift


def test_the_strip_over_a_document_does_not_pay_for_the_keyboard():
    """It stands above the text: a 336px keyboard grew it from 59px to 335 and pushed the text behind the keys."""
    for sheet in ("05-sidebars-themes.css", "07-whiteboard-misc.css"):
        for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", css(sheet)):
            assert "doc-toolbar" not in selectors or "keyboard" not in body and "dock-bottom-inset" not in body, selectors
    assert "var(--dock-bottom-inset)" in rule("10-responsive.css", "html.keyboard-open #tab-documents")
    for part in ("#doc-toolbar", ".doc-statusbar"):
        assert "display: none" in rule("library-lazy.css", f"html.keyboard-open #tab-documents:has(.cm-focused) {part}")


def test_focus_mode_keeps_clear_of_the_notch_and_the_indicator():
    """It covers the page that did: on its side its text began at x 6, and both ways its last lines lay behind the bar."""
    focus = "#tab-documents.doc-focus"
    assert "var(--page-gutter)" in rule(SIDE_CSS, f":root[data-phone-side] {focus}:not(.doc-focus-sidebar) .doc-main")
    assert "var(--page-gutter)" in rule(SIDE_CSS, f":root[data-phone-side] {focus}.doc-focus-sidebar .doc-sidebar")
    assert "safe-area-inset-bottom" in rule("library-lazy.css", f"{focus}:not(.doc-focus-sidebar)")


def test_a_document_on_its_side_has_the_window():
    """Its text had 35px of 390, and none with the keyboard up."""
    assert "display: none" in rule(SIDE_CSS, ":root[data-phone-side] #doc-toolbar")
    assert "display: flex" in rule(SIDE_CSS, ":root[data-phone-side] .doc-phone-bar")
    assert "nowrap" in rule(SIDE_CSS, ":root[data-phone-side] #tab-documents .doc-dock")


def test_a_dialog_ends_above_the_keyboard():
    """iOS does not shrink the page for it: New reminder's sheet was wholly behind the keys."""
    sheet = css("10-responsive.css")
    assert re.search(r"html\.keyboard-open \.modal-overlay \{\s*padding-bottom: var\(--keyboard-inset\)", sheet)
    assert re.search(r"html\.keyboard-open [^{]*\.modal-card \{\s*max-height: calc\(100dvh - var\(--keyboard-inset\)", sheet)
    side = rule(SIDE_CSS, ":root[data-phone-side] .modal-overlay:not(.sheet-overlay)")
    assert "var(--keyboard-inset)" in side


def test_the_emoji_panel_is_a_sheet_under_a_finger():
    """At 390 it hung as a popover and took the focus into its search, which raises the keyboard over it."""
    js = frontend_text("icon-picker.js")
    assert 'classList.toggle("icon-picker-foot", phone)' in js
    assert 'const home = matchMedia("(pointer: coarse)").matches ? panel : search' in js
    assert ".icon-picker-foot" in css("icon-picker.css")


def test_attaching_from_a_phone_on_its_side_is_a_sheet():
    """The popover ran from 558 to 1102 of an 844px window."""
    picker = frontend_text("chat-picker.js")
    start = picker.index("function openNotePicker")
    assert "matchMedia(PHONE_STATUS)" in picker[start : start + 3000]


def test_a_dashboard_reminders_tick_stands_beside_its_words():
    """Each row was 86px: a 44px empty box over its title."""
    assert "display: flex" in rule("01-forms-settings.css", ".dash-list li:has(> :is(.dash-check, .date-ahead-mark))")
    tick = rule("01-forms-settings.css", ".dash-list li > input.dash-check:is(:not(:checked), :checked)")
    assert "appearance: none" in tick and "border-color: transparent" in tick


def test_a_reminders_note_chip_does_not_clip_its_own_press():
    assert "overflow: visible" in rule("reminders-lazy.css", "#reminder-groups .reminder-facts > .chip-interactive")
    reach = rule("reminders-lazy.css", "#reminder-groups .reminder-facts > .chip-interactive::after")
    assert "var(--target-min)" in reach


def test_tab_follows_the_phones_dock_as_it_is_drawn():
    """Title, search, filter, then back up to Reload: the search is drawn under the actions."""
    assert re.search(r"@media \(max-width: 599\.98px\) \{\s*\.dock \{\s*reading-flow: flex-visual;", css("07-whiteboard-misc.css"))
