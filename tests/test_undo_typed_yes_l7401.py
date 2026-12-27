""""Undo that" after a typed yes takes the act back, as the card's own Undo row does (L-chat-7401)."""

from __future__ import annotations

import pytest

from tessellate.core.database import Entry
from tests._chat_acts import ask, events, note, said


@pytest.mark.parametrize("back", ["undo that", "put it back", "undo", "put them back"])
@pytest.mark.parametrize("act", ["delete the boiler note", "delete my notes tagged house"])
def test_a_typed_yes_is_undone_by_words(client, session, act, back) -> None:
    kept = note(client, "Boiler manual\nPress reset twice.", "house")
    line, card = ask(client, act)
    assert card, line
    turn = {"question": act, "answer": card["label"], "pending_act": card["label"], "pending_id": card["consent_id"]}
    yes = said(events(client, "yes", [turn]))
    session.expire_all()
    binned = session.get(Entry, kept).is_deleted
    assert binned, yes
    text = said(events(client, back, [{"question": act, "answer": card["label"]}, {"question": "yes", "answer": yes}]))
    session.expire_all()
    binned = session.get(Entry, kept).is_deleted
    assert not binned, text
    assert text.startswith("Undone: "), text
