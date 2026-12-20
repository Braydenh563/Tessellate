"""L-chat-683: "what do you do??" is the capability question, answered as "what can you do" is."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock
from tests.test_composer_route_688 import _ask


def test_what_do_you_do_gets_the_tour_not_a_social_line_or_a_note(ai_client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Uni\n\nyour uni days this week are tuesday and thursday")
    session.commit()
    for q in ("what do you do??", "What do you do?"):
        text = _ask(ai_client, q, use_tools=False, answer_from="notes", notes_only=True, persona="Analyst")["text"]
        assert "**Ask:**" in text and "**Act:**" in text, (q, text)
        assert "uni days" not in text


def test_a_persona_flourish_is_not_put_on_a_miss_684(ai_client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# Uni\n\nyour uni days this week are tuesday and thursday")
    session.commit()
    text = _ask(ai_client, "what is the boiling point of tungsten", use_tools=False, answer_from="notes", notes_only=True, persona="Analyst")["text"]
    for tic in ("Data logged", "Report complete", "Findings filed", "Analysis closed", "Interesting."):
        assert tic not in text, text
