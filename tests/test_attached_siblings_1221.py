"""L-chat-1221: 'when's it', 'when's this', 'sum this up' and 'tldr' with one note attached read that note."""
from __future__ import annotations

import pytest

from tests.test_composer_attached_1461 import _clean, _seed
from tests.test_composer_route_688 import _ask


@pytest.mark.parametrize("question", ["when's it?", "when's this", "when's this note"])
def test_whens_it_answers_the_attachment_alone(client, session, question):
    bus = _seed(session)
    text = _ask(client, question, use_tools=False, note_ids=[bus])["text"]
    _clean(text)
    assert "8 October" in text, text


@pytest.mark.parametrize("question", ["sum this up", "tldr", "tl;dr"])
def test_sum_up_reads_the_attachment(client, session, question):
    bus = _seed(session)
    text = _ask(client, question, use_tools=False, note_ids=[bus])["text"]
    _clean(text)
    assert "bus" in text.lower() and "did not catch" not in text, text


def test_sum_up_with_a_history_is_still_the_attachment(client, session):
    bus = _seed(session)
    _ask(client, "what is this note about?", use_tools=False, note_ids=[bus])
    text = _ask(client, "tldr", use_tools=False, note_ids=[bus])["text"]
    assert "bus" in text.lower(), text
