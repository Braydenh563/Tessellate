"""Source text: the arrangement of sheets, menus and empty states is CSS and frontend JS that no runtime draws in pytest; the ui sweeps measure it.

What appears over every page is one family (w-dsgn-overlays-1222).

A sheet above a phone is a centred dialog; a menu that picks one of several says
which one is on in the menu recipe's way; a name inside a message is in curly
quotes, as the rest of the app writes them.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text, frontend_text, script_file_text


def test_above_a_phone_a_sheet_stands_in_the_middle_of_the_window() -> None:
    """Measured at 1440x900: a two-line question sat at y 766 to 900 while every other dialog was centred."""
    css = frontend_text("css/09-editor.css")
    start = css.index(".sheet-overlay:not(.sheet-corner, .sheet-page) {")
    assert css.rfind("@media (min-width: 600px) {", 0, start) > css.rfind("\n}\n", 0, start), "the rule left its width"
    assert "align-items: center" in css[start : css.index("}", start)]
    card = css[css.index(".sheet-card:not(.sheet-card-corner, .sheet-card-page) {") :]
    card = card[: card.index("}")]
    assert "border-radius: var(--radius)" in card and "max-height: 80dvh" in card


def test_no_menu_row_wears_a_tick_for_its_icon() -> None:
    """L-ui-modernisation-2933: a drawn tick is not said aloud; `radio` and `current` are, and look the same everywhere."""
    drawn = re.compile(r'label: `\$\{[^`}]*\? "ph:check" : "ph:[\w-]+"\}')
    assert not drawn.findall(app_js_text()), "a one-of-several row draws its own tick: use radio and current"


def test_every_menu_of_one_choice_says_it_is_one() -> None:
    for name, wanted in {
        "settings-controls-lan.js": "radio: true, current: pref.tier === tier",
        "diagram-joins.js": "radio: true,\n      current: isKind(edge, kind)",
        "search-kinds.js": "radio: true,\n        current: finderKind === key",
        "note-edit-panels.js": 'radio: option.value !== "__new__"',
        "chat-order.js": "radio: true, current: chatView[key] === value",
        "whiteboard-workspace.js": "radio: true, current: w.name === current",
        "documents-base.js": "radio: true, current: name === model[pickKey]",
        "entity-page.js": "radio: true,\n          current: page.kind === key",
        "companion-menu.js": "({ label, radio: true, current: on })",
    }.items():
        assert wanted in script_file_text(name), name


def test_a_name_in_a_message_is_in_curly_quotes() -> None:
    """Straight quotes round a name stood beside curly ones in the same toast stack."""
    call = re.compile(r"\b(?:toast|toastAction|confirmDialog|promptDialog|pushUndo|offerUndo)\([^\n]*\"\$\{")
    found = [line.strip()[:120] for line in app_js_text().splitlines() if call.search(line)]
    assert not found, found


def test_the_suggestions_tools_stand_on_the_panes_one_line() -> None:
    """The Links ⋯ had a row of its own with nothing else on it."""
    js = script_file_text("suggestions-inbox.js")
    assert 'inboxEl("div", "inbox-line")' in js
    assert "list.appendChild(tools)" not in js


def test_a_flyouts_choice_gives_the_focus_back_before_it_runs() -> None:
    """Customise, View, Compact left the focus on the page's body: the menu was drawn again under it."""
    js = app_js_text()
    run = js[js.index("buildMenuItemButton.run = async") :]
    run = run[: run.index("await run()")]
    assert "keep.opener?.focus({ preventScroll: true })" in run


def test_the_empty_map_draws_its_own_mark() -> None:
    """Every other page's empty state has its picture; the map's slot arrives after the boot has drawn the rest."""
    js = script_file_text("graph-canvas-render.js")
    shown = js[js.index("function gcShowEmpty(") :]
    shown = shown[: shown.index("if (isFiltered) gcWhyEmpty")]
    assert "renderEmblemWhenShown(mark, 52, true)" in shown
