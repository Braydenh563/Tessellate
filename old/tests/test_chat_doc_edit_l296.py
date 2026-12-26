"""Edit a document's text from Chat with no model (L-chat-298): "add <text> to the <Title> document" and
"replace <old> with <new> in the <Title> document" draw a card over the agent's `edit_document`, nothing
changes before Confirm, and Undo is the tool's own (the old text). Clock: Tuesday 10 November 2026, 09:00."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.ai import doc_acts
from tessellate.core import crypto, vault
from tessellate.core.database import Document
from tests._clock import pin_clock
from tests.test_parity_acts_1110 import card_of, confirm, stream, undo

NOW = datetime(2026, 11, 10, 9, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture
def docs(session):
    session.add(Document(title="Harbor report", content="Findings for the harbor.\n\nBudget: 400 euros."))
    session.add(Document(title="Harbor plan", content="Plan the harbor visit."))
    vault.set_key(crypto.new_dek())
    session.add(Document(title="Diary", content="Secret.", is_private=True))
    session.commit()
    vault.close()
    return session


def _text(session, title: str) -> str:
    session.expire_all()
    return next(d.content for d in session.scalars(select(Document)) if d.title == title)


@pytest.mark.parametrize("text, expected", [
    ("add Check the tide tables to the Harbor report document",
     {"intent": "doc_append", "name": "Harbor report", "text": "Check the tide tables"}),
    ("please add “Call the port office” to my Harbor plan doc",
     {"intent": "doc_append", "name": "Harbor plan", "text": "Call the port office"}),
    ("replace 400 euros with 450 euros in the Harbor report document",
     {"intent": "doc_replace", "name": "Harbor report", "old": "400 euros", "new": "450 euros"}),
    ("change “harbor” to “port” in the Harbor plan document",
     {"intent": "doc_replace", "name": "Harbor plan", "old": "harbor", "new": "port"}),
])
def test_the_reader_finds_the_edit(text, expected):
    assert doc_acts.read(text) == expected


@pytest.mark.parametrize("text", [
    "add milk to my shopping list", "add Check the tide to the Harbor report note", "replace the engine",
    "delete the Harbor report document", "add a document called Notes",
])
def test_other_sentences_are_not_document_edits(text):
    assert doc_acts.read(text) is None


def test_an_added_line_waits_for_confirm_and_undo_restores(client, docs):
    out = stream(client, "add Check the tide tables to the Harbor report document")
    card = card_of(out)
    assert [s["name"] for s in card["steps"]] == ["edit_document"]
    assert "tide" not in _text(docs, "Harbor report"), "nothing changes before Confirm"
    done = confirm(client, card)
    assert _text(docs, "Harbor report").endswith("Budget: 400 euros.\n\nCheck the tide tables")
    undo(client, done)
    assert _text(docs, "Harbor report") == "Findings for the harbor.\n\nBudget: 400 euros."


def test_a_replacement_changes_every_match_and_undoes(client, docs):
    card = card_of(stream(client, "replace harbor with port in the Harbor plan document"))
    assert "Plan the harbor visit." == _text(docs, "Harbor plan")
    done = confirm(client, card)
    assert _text(docs, "Harbor plan") == "Plan the port visit."
    undo(client, done)
    assert _text(docs, "Harbor plan") == "Plan the harbor visit."


def test_words_the_document_lacks_are_said_not_guessed(client, docs):
    out = stream(client, "replace pelican with gull in the Harbor report document")
    assert not out.get("act")
    assert "no “pelican”" in out["text"]


def test_an_unknown_private_or_ambiguous_document_is_refused(client, docs):
    unknown = stream(client, "add one line to the Ledger document")
    private = stream(client, "add one line to the Diary document")
    ambiguous = stream(client, "add one line to the Harbor document")
    assert "found no document called “Ledger”" in unknown["text"]
    assert "found no document called “Diary”" in private["text"]
    assert "Which one" in ambiguous["text"] and not ambiguous.get("act")
    assert _text(docs, "Harbor plan") == "Plan the harbor visit."
