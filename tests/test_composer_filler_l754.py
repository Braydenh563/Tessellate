"""Filler lines that add no fact are gone (L-chat-754, deep audit composer C-26): the closing tails and the
one-note line said nothing the answer had not."""

from __future__ import annotations

from tessellate.ai import composer_digest_sentences, persona_vary_parts


def test_no_tail_or_only_note_line_is_filler():
    tails = " ".join(persona_vary_parts.FOUND_TAILS)
    assert "exact words" not in tails and "noted that yourself" not in tails
    assert not any("just the one note" in line for line in composer_digest_sentences.only_note_lines())


def test_a_question_verb_is_not_named_as_a_missing_topic(client, session, monkeypatch):
    """L-chat-1657: "who teaches piano" was answered, then "I can't find anything about teaches"."""
    from datetime import datetime

    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests.test_composer_route_688 import _ask

    pin_clock(monkeypatch, datetime(2026, 12, 6, 10, 0))
    manager.create_entry(session, "Piano\n\nPiano lessons on Wednesday at 4pm with Mrs Chen.")
    manager.create_entry(session, "Spanish\n\nSpanish class on Tuesdays at 6pm with Ana.")
    session.commit()
    for q in ("who teaches piano", "what does Ana teach"):
        assert "can't find" not in _ask(client, q, history=[])["text"], q
    # a noun still missing is still named
    assert "hotel" in _ask(client, "what hotel did I book for piano", history=[])["text"]
