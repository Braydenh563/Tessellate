"""Settings, its dialogs and the desktop companion hold one line at every zoom.

The owner, 2026-11-11: "make sure the wrapping and ui issues arent an issue
anywhere else from zoom or resolution". `scratchpad/ui-sweeps/wrapzoom-settings.js`
measured Settings, every shell dialog and /desktop-companion.html across ten
viewports (1280 to 2560 at 1x, 1920 at 125, 150 and 200%, 2560 at 200%, 768)
and found each defect below at every one of them, so none of them was a zoom
accident: each was a rule. These lints pin the rules; the sweep is the proof.
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S)


def _block(name: str, selector: str) -> str:
    text = _css(name)
    at = text.index(selector + " {")
    return text[at:].split("}", 1)[0]


def test_a_number_in_a_setting_row_is_a_numbers_width():
    """Wrap: the base field rule (`input[type=number]`, width 100%) took the
    694px pane, so Run budget's two fields and Keep this many backups dropped
    under their labels (rows 121px and 73px tall at 1280 to 2560)."""
    assert "width: 8rem;" in _block("04-chat-dock-appearance.css", ".setting-row > input[type=\"number\"].setting-control")
    retention = _block("02-chat-graph.css", "input.backup-retention-input")
    assert "width: 5rem;" in retention, "a bare class loses to input[type=number] (0,1,1)"
    assert "flex: 1 1 auto;" in _block("02-chat-graph.css", "#settings-modal #backup-retention-row > label")


def test_the_companion_notes_foot_keeps_one_row():
    """Wrap: the companion's 296px note foot held Note | To-do, the picture,
    Close and Save in 323px, so Save wrapped (foot 102px at every scale). The
    window's head X is the card's Close, so the foot's is folded into it."""
    assert "display: none;" in _block("desk-companion-lazy.css", '#desk-capture .capture-card-foot > [data-cc="close"]')
    js = (CSS_DIR.parent / "js" / "desk-companion.js").read_text(encoding="utf-8")
    hand = js[js.index('querySelectorAll("[data-desk-close]")'):][:400]
    assert '[data-cc="close"]' in hand and "cardClose.click()" in hand, "the head X closes the card the card's way"


def test_a_quiet_settings_button_keeps_its_own_box():
    """Clip and overlap: an -8px outdent, which set the button's bare words on the text's edge, ran Reset appearance to
    defaults and Read it again 4px past the pane's ring room and pulled Clear kept pages' tint over the word before it.
    The button stands on a fill since 2026-12-26 (L-ui-modernisation-6951), so nothing is outdented at all, in the
    Settings window and the generated Appearance panel alike."""
    hung = re.compile(r"button\.ghost[^{}]*\{[^}]*margin-inline-start:\s*calc\(-1")
    assert not hung.search(_css("settings-controls-lazy.css"))
    assert not hung.search(_css("appearance-panel-lazy.css")), "run scripts/appearance_panel_css.py"


def test_a_settings_panes_lone_actions_stand_a_ring_below_the_top():
    """Clip: at 768 the pane dock gives its row up and its actions sit at the
    pane's top, flush with the scroller's edge, so their rings lost 4px."""
    css = _css("settings-controls-lazy.css")
    block = css[css.index("h3.jump-echo:only-child) > .dock-actions {"):].split("}", 1)[0]
    assert "inset-block-start: var(--ring-room);" in block


def test_an_icon_pickers_track_is_never_narrower_than_its_button():
    """Overflow: at 768 the touch floor made the square buttons 44px in
    39.8px tracks, and the last one stood 4px out of New space's picker."""
    # VC9 replaced the grid with one button into the shared icon picker, so
    # there are no tracks left to overflow; the holder is a plain row.
    block = _block("07-whiteboard-misc.css", ".space-icon-picker")
    assert "display: flex;" in block and "grid-template-columns" not in block


def test_a_background_style_cards_facts_keep_one_line():
    """Wrap: one card's chip and cost split onto two lines (42.6px against
    20px) because the facts were a Settings `.row`, which wraps by id."""
    block = _block("02-chat-graph.css", ".bg-style-facts")
    assert "flex-wrap: nowrap;" in block
    # Intent moved (design pass 2026-12-22): the milliseconds were cut to "…" on every card at 390, so the row holds the
    # chip alone and the card's title says the cost.
    js = (CSS_DIR.parent / "js" / "settings-appearance.js").read_text(encoding="utf-8")
    assert 'facts.className = "bg-style-facts";' in js
    facts = js.split('facts.className = "bg-style-facts";', 1)[1].split("card.append(", 1)[0]
    assert "a frame" not in facts
    assert "ms a frame`" in js.split("const often =", 1)[1].split("\n", 1)[0] and "${often}." in js.split("card.title =", 2)[2].split("\n", 1)[0]


def test_a_stacked_settings_select_lists_at_its_options_width():
    """L-general-84: at 390 the stacked row stretches its select to the pane
    (264px) and `.select-menu { min-width: 100% }` made the Filing style list
    264px for 106px of names. On a phone the list sizes to its longest option
    (the `.select-menu` recipe, in `place` in menus.js) and opens under the field's start, where the
    value it names is written."""
    menus = (CSS_DIR.parent / "js" / "menus.js").read_text(encoding="utf-8")
    place = menus.split("function wireEscapedActionMenu", 1)[1].split("menu.style.left = `", 1)[0]
    # The width rule is `sizeEscapedSelect`, a helper `place` calls (the
    # function-size seed held place at 152 lines).
    size = menus.split("function sizeEscapedSelect", 1)[1].split("\n}\n", 1)[0]
    assert "sizeEscapedSelect(menu, opener, anchor, margin)" in place
    assert 'getComputedStyle(row).flexDirection === "column"' in size, "a stacked row drops the floor"
    # The start edge is `menuLeftFor` (the opener's `data-menu-align`), not an inline `anchor.left`.
    assert "menuLeftFor(opener, anchor, box)" in place, "the list starts under the field"
