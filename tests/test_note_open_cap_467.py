"""L-general-467: Show more on a very long note grew its card to the note's full height (95,981 px for a
424,000 character note) with Show less far below. The opened text stops at a token height and scrolls in its card."""

from __future__ import annotations

from tests._css_paths import css_text
from tests._app_js import frontend_text


def test_an_opened_note_is_capped_by_a_viewport_height_and_scrolls_inside_its_card():
    css = css_text()
    rule = css[css.index("#entry-list .entry-content:not(.entry-clamped) {") :]
    rule = rule[: rule.index("}")]
    assert "max-height: 70dvh" in rule
    assert "overflow-y: auto" in rule


def test_the_opened_card_can_be_scrolled_from_the_keyboard():
    js = frontend_text("entry-card.js")
    assert js.count('content.tabIndex = content.classList.toggle("entry-clamped", !expandedNotes.has(entry.id)) ? -1 : 0') == 2
