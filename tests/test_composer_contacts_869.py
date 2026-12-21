"""L-chat-869 slice 1: the composer reads a contact's number from the notes (no contacts store yet)."""

from __future__ import annotations

import pytest

from tests import _ask_set
from tests._clock import pin_clock

ASKS = [("what is sarah's number", "0412 555 019"), ("what is the property manager's phone number", "0412 555 019"), ("how do I contact sarah", "0412 555 019")]


@pytest.mark.parametrize(("ask", "span"), ASKS)
def test_reads_a_number(client, session, monkeypatch, ask, span):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    got = _ask_set._ask(client, ask, [])  # noqa: SLF001
    assert span in _ask_set.lead(got["text"]), got["text"][:200]
