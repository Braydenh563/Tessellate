"""L-general-467: Show more on a very long note grew its card to the note's full height (95,981 px for a
424,000 character note) with Show less far below. The opened text stops at a token height and scrolls in its card.

Only a long note's text is a scroller: the cap once named every unclamped `.entry-content`, so each short card's
text was an `overflow: auto; overscroll-behavior: contain` box, and a wheel over it latched there and never reached
the list (companionsmooth.js flick: 0 of 50 frames moved; four wheels at one point scrolled 40px, not 160)."""

from __future__ import annotations

from tests._css_paths import css_text
from tests._app_js import frontend_text

CAP = "#entry-list .entry-content.entry-long:not(.entry-clamped) {"


def test_an_opened_note_is_capped_by_a_viewport_height_and_scrolls_inside_its_card():
    css = css_text()
    rule = css[css.index(CAP) :]
    rule = rule[: rule.index("}")]
    assert "max-height: 70dvh" in rule
    assert "overflow-y: auto" in rule


def test_a_short_note_text_is_not_a_scroller():
    css = css_text()
    assert "#entry-list .entry-content:not(.entry-clamped) {" not in css
    js = frontend_text("entry-card.js")
    #: Marked long where the clamp is first set, and unmarked where a measured fit takes the clamp off.
    assert 'if (isLong) { content.classList.add("entry-long");' in js
    assert 'content.classList.remove("entry-clamped", "entry-long");' in js


def test_the_opened_card_can_be_scrolled_from_the_keyboard():
    js = frontend_text("entry-card.js")
    assert js.count('content.tabIndex = content.classList.toggle("entry-clamped", !expandedNotes.has(entry.id)) ? -1 : 0') == 2
