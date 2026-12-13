"""The persona and length pill in the chat's composer bar (the owner,
2026-12-13: "quick button dropdown to select a persona or response style??").

Persona and answer length were behind the gear. Now one pill beside the model
picker shows the persona's mark, its name and the length ("Atlas · Normal")
and opens a `kebabMenu` of two headed groups of radio rows. The rows write the
two selects that hold the state, through their own change handlers, so the
preference, the greeting redraw and the persona peek stay one path each; the
gear keeps what remains (private chat, the persona peek, search tuning).

Both groups work with no model: a persona opens and closes a composed answer
in its voice (`tests/test_persona_composer_1207.py`) and the length cuts or
extends it (`composer_tone.fit`), so neither is gated and the persona heading
says what changes without one. Measured 2026-12-13: 167 to 190 px wide at 1440, in the gear sheet at 390 (bar 346, no overflow).
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text, index_html_text, with_pieces

INDEX = index_html_text()
PANEL = with_pieces("chat-model-panel.js")


def _tag(element_id: str) -> str:
    return re.search(rf'<[a-z]+ id="{element_id}"[^>]*>', INDEX).group(0)


def test_the_pill_sits_in_the_mode_group_before_the_model_picker():
    group = INDEX[INDEX.index('class="chat-tool-group chat-tool-group-mode"'):]
    assert group.index('id="chat-voice-slot"') < group.index('id="chat-feature-model"')


def test_the_gear_no_longer_draws_the_two_selects():
    panel = INDEX[INDEX.index('id="chat-dock-more-panel"'):INDEX.index('id="persona-peek-panel"')]
    assert 'id="persona-select"' not in panel and 'id="response-mode-select"' not in panel
    #: They hold the state the rest of the app reads, out of sight in the dock.
    holder = INDEX[INDEX.index('id="chat-voice-state"'):]
    assert _tag("chat-voice-state").endswith("hidden>")
    assert holder.index('id="persona-select"') < holder.index("</div>")
    assert 'id="persona-select-mark"' not in INDEX


def test_the_persona_is_live_with_no_model():
    """A persona changes a composed answer's opening and closing with no model,
    so the old gate (it "changes nothing until one is connected") is gone."""
    assert "data-needs-model" not in _tag("persona-select")


def test_the_pill_is_a_kebab_menu_of_radio_rows_that_write_the_selects():
    body = PANEL[PANEL.index("personaOptions.pill = function chatVoicePill("):]
    body = body[: body.index("\n}\n")]
    assert "kebabMenu(" in body
    assert "radio: true" in body and "heading:" in body
    assert "fillPersonaMark(" in body, "each persona row wears its mark"
    #: Written through the selects' own change handlers, never a second PUT.
    assert 'dispatchEvent(new Event("change", { bubbles: true }))' in body
    assert "apiJson" not in body


def test_the_pill_follows_every_change():
    assert PANEL.count("personaOptions.pill()") >= 3, "personaOptions, the persona change and the length paint redraw it"


def test_the_no_model_heading_says_what_a_persona_still_changes():
    assert "Persona: its voice only, with no model" in PANEL


def test_kebab_menu_draws_headings_and_radio_rows():
    rows = frontend_text("sheets-selects.js")
    rows = rows[rows.index("kebabMenu.rows = "):]
    rows = rows[: rows.index("\n};\n")]
    assert '"menuitemradio"' in rows and "aria-checked" in rows
    assert "menu-heading" in rows


def test_on_a_phone_the_pill_rides_in_the_gear_sheet():
    assert '$("chat-voice-slot")' in frontend_text("phone-shell.js")
