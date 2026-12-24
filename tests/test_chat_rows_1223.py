"""Hub 13 chat rows of 2026-12-23: each test names its ledger row."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai import commands
from tests import _seed_r9_1109 as sd

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("said", ["Phone question", "phone charger", "Phone bill", "call recording"])
def test_two_words_naming_a_topic_are_no_reminder(said):
    """L-chat-3241."""
    found = commands.read(said, NOW)
    assert not found or found["intent"] != "reminder", found


@pytest.mark.parametrize("said", ["call anna", "call mum", "phone landlord", "Call Anna", "ring jack"])
def test_a_person_to_phone_still_is_one(said):
    found = commands.read(said, NOW)
    assert found and found["intent"] == "reminder", found


@pytest.mark.parametrize(
    ("typed", "address"),
    [("Zanzibar Quokka", "#/library/contacts/"), ("zanzibar quokka?", "#/library/contacts/"), ("marmalade ledger", "#/library/links/"), ("gutter clearing", "#/notes/goals/")],
)
def test_a_bare_item_name_is_offered_as_the_item(client, session, monkeypatch, typed, address):
    """L-chat-2881."""
    from tessellate.core.database import Bookmark, Goal
    from tessellate.repo import contacts

    sd.fix_clock(monkeypatch)
    contacts.create(session, name="Zanzibar Quokka", description="")
    session.add(Bookmark(url="https://example.com/m", title="Marmalade ledger"))
    session.add(Goal(title="Gutter clearing", kind="goal"))
    session.commit()
    result = sd.ask(client, typed, notes_only=True)
    said = "".join([result.get("text", "")] + [e.get("delta") or e.get("text") or "" for e in result["events"]])
    assert address in said and "Not sure" not in said, said
