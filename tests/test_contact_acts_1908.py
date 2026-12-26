"""Contacts by chat (L-chat-1908, decision 75): add a contact and log a call, with Confirm and Undo, model on and off.

The composer's card and a model's call run the one `edit_contacts` tool, so there is one write; a private contact
and an ambiguous name are refused. Every provider runs against a fake transport (CLAUDE.md section 4)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands, contact_acts
from tessellate.ai.tools import tool_contacts
from tessellate.ai.tools._common import ToolError
from tessellate.core import deps
from tessellate.core.database import ContactInteraction
from tessellate.repo import contacts

NOW = datetime(2026, 12, 21, 10, 0)


@pytest.mark.parametrize(("text", "intent"), [
    ("add a contact called Sarah Lee, phone 0412 555 019", "contact_add"),
    ("new contact: Sam Ng", "contact_add"),
    ("log a call with Sarah Lee: asked about the lease", "contact_log"),
    ("please log a meeting with Sam Ng, agreed the date", "contact_log"),
])
def test_the_sentences_are_read(text, intent):
    assert contact_acts.read(text)["intent"] == intent
    assert commands.read(text, NOW)["intent"] == intent


@pytest.mark.parametrize("text", ["who is Sarah Lee", "add a note about the lease", "log a call", "show my contacts"])
def test_other_sentences_are_not_contact_acts(text):
    assert contact_acts.read(text) is None


def test_the_phone_is_read_off_the_add_sentence():
    parsed = contact_acts.read("add a contact called Sarah Lee, phone 0412 555 019")
    assert parsed["name"] == "Sarah Lee" and parsed["details"] == {"phone": "0412 555 019"}


def _lines(session) -> int:
    return session.query(ContactInteraction).count()


def _card(session, text):
    return commands.plan(session, commands.read(text, NOW))


def test_the_card_waits_and_its_steps_run_the_tool_with_undo(app_state):
    with deps.get_db().session() as session:
        planned = _card(session, "add a contact called Sarah Lee, phone 0412 555 019")
        step = planned["card"]["steps"][0] if "steps" in planned["card"] else None
        assert step and step["name"] == "edit_contacts"
        assert contacts.listing(session) == []
        made = tool_contacts._edit_contacts(session, step["arguments"])
        assert [r["name"] for r in contacts.listing(session)] == ["Sarah Lee"]
        logged = tool_contacts._edit_contacts(session, {"action": "log", "contact": "sarah", "text": "Call: asked about the lease"})
        assert _lines(session) == 1
        tool_contacts._edit_contacts(session, logged["undo"]["arguments"])
        assert _lines(session) == 0
        tool_contacts._edit_contacts(session, made["undo"]["arguments"])
        assert contacts.listing(session) == []


def test_the_log_card_names_the_contact_and_waits(app_state):
    with deps.get_db().session() as session:
        contacts.create(session, name="Sarah Lee", description="", details=[])
        session.commit()
        planned = _card(session, "log a call with Sarah: asked about the lease")
        assert "Sarah Lee" in planned["card"]["label"]
        assert planned["card"]["steps"][0]["arguments"]["action"] == "log"


def test_a_private_contact_is_left_alone_and_an_ambiguous_name_is_not_guessed(app_state):
    with deps.get_db().session() as session:
        secret = contacts.create(session, name="Quiet Quinn", description="", details=[])
        secret.is_private = True  # the vault is shut in tests; the column is what the tool reads
        contacts.create(session, name="Sam Ng", description="", details=[])
        contacts.create(session, name="Sam Ngata", description="", details=[])
        session.commit()
        assert secret.id
        #: As for a name nobody has: "is private" told whoever asked that there is one, and whose name it is.
        with pytest.raises(ToolError, match="^I found no contact called “Quiet Quinn”$"):
            tool_contacts.find(session, "Quiet Quinn")
        with pytest.raises(ToolError, match="match"):
            tool_contacts.find(session, "Sam")
        assert tool_contacts.find(session, "Sam Ng")["name"] == "Sam Ng"
        refused = _card(session, "log a call with Quiet Quinn: hello")
        assert "card" not in refused and "I found no contact called “Quiet Quinn”" in refused["line"]
