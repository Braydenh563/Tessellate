"""Source text: a touch tap and hit testing need a real browser, so the wiring and CSS are held.

L-timeline-3165: on a phone a press on a reminder's title did nothing, and a
fact nothing presses laid its 44px press over the words."""

from __future__ import annotations

from tests._app_js import app_js_text
from tests._css_paths import css_glob_text


def test_a_tap_on_the_words_opens_edit_and_nothing_lies_over_them():
    assert 'matchMedia("(pointer: coarse)").matches && edit()' in app_js_text()
    css = css_glob_text()
    assert "#reminder-groups .reminder-facts > .chip:not(.chip-interactive)::after {\n  content: none;" in css
