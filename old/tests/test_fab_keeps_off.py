"""Audit 1222 (a3): the phone's floating button and the things it sat on."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests._css_paths import css_text


def test_the_floating_button_is_put_away_while_the_appearance_panel_is_open():
    """At 390 it covered the "Terminal" theme tile: the panel is one layer above the dock, the button two."""
    js = frontend_text("appearance-panel.js")
    opened = js[js.index("APPEARANCE_PANEL.open = true;") :]
    assert 'document.body.classList.add("appearance-open");' in opened[:400]
    closed = js[js.index("function closeAppearancePanel()") :]
    assert 'document.body.classList.remove("appearance-open");' in closed[:400]
    assert "body.appearance-open .tab-page > .dock-fab" in css_text()


def test_goals_and_tasks_do_not_float_a_new_note_button():
    """They said "New note" where the thing to add is a goal or a task, which their head already offers."""
    #: Asked as "is the list hidden" since L-ui-modernisation-3003: naming the sections missed Ask.
    rule = ":has(#browse.hidden, #empty-message:not(.hidden), #browse.selecting) > #notes-new-note.dock-fab"
    assert rule in css_text()
