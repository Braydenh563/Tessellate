"""L-chat-323 (composer audit 2026-12-06, #7): a scheduled verb is "not yet", and
"my X" is read before another owner's X."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

D = dt.datetime


def _said(client, session, notes, question):
    for day, text in notes:
        entry = manager.create_entry(session, text, category_name="Home")
        entry.created_at = day
    session.commit()
    return _ask(client, question, use_tools=False, notes_only=True, answer_from="notes")["text"]


def test_a_scheduled_repair_is_not_yet(client, session):
    said = _said(client, session, [(D(2026, 11, 28, 9), "Landlord says the heater gets fixed on the 10th.")], "is the heater fixed")
    assert not said.lower().startswith("yes"), said


def test_an_age_gap_is_worded_for_what_it_is(client, session):
    said = _said(client, session, [(D(2026, 11, 1, 9), "Mossy is a moss monster in a terrarium.")], "how old is my mossy")
    assert "was started" not in said, said


def test_my_birthday_reads_my_note_before_another_owners(client, session):
    said = _said(client, session, [(D(2026, 10, 31, 9), "# Mossy\n\nMossy is a moss monster. He was a gift from Priya on my birthday, 3 May."), (D(2026, 11, 4, 9), "# Priya\n\nPriya's birthday is 14 February.")], "when is my birthday")
    assert "3 May" in said and "don't say" not in said.lower() and "do not say" not in said.lower(), said
