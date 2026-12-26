"""L-chat-8402: a document made out of the notes with no model, where the ask used to end at "needs a model". Fixed clock."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import commands, document_from_notes
from tessellate.core.database import Document
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _ask(client, text):
    with client.stream("POST", "/chat/stream", json={"question": text}) as r:
        events = [json.loads(line) for line in r.iter_lines() if line.strip()]
    return "".join(e.get("delta") or "" for e in events if e["type"] == "answer"), events


@pytest.mark.parametrize("said, about", [
    ("make a document from my notes about Porto", "Porto"),
    ("write me a document from my lisbon notes", "lisbon"),
    ("combine my bread notes into one document", "bread"),
    ("can you turn my half marathon notes into a document?", "half marathon"),
    ("put my portugal notes together in a document", "portugal"),
    ("turn a few of my notes into a document", ""),
    ("make me a document from a few of my notes", ""),
    ("make a report from the notes tagged #garden", "garden"),
])
def test_the_ask_is_read(said, about):
    assert document_from_notes.read(said)["about"] == about


@pytest.mark.parametrize("said", ["create a document called Trip pack", "make a note about my document", "merge my bread notes", "write a report on climate change", "turn my notes about bread into a poem"])
def test_other_asks_are_not(said):
    assert document_from_notes.read(said) is None


def test_the_notes_are_put_on_one_page_and_only_on_confirm(client, session):
    first = manager.create_entry(session, content="# Porto food\n\nTry the francesinha.\n\n## Bakeries\n\nManteigaria.")
    manager.create_entry(session, content="Porto trains\nThe line to Pinhao runs along the river.")
    manager.create_entry(session, content="Bread\nPorto is not in it, only rye.").is_private = True
    session.commit()
    text, events = _ask(client, "make a document from my notes about porto")
    assert "from two notes" in text or "from 2 notes" in text, text
    assert "Porto food" in text and "Bread" not in text and session.query(Document).count() == 0
    steps = next(e for e in events if e.get("steps") or (e.get("card") or {}).get("steps"))
    step = (steps.get("steps") or steps["card"]["steps"])[0]
    body = step["arguments"]["content"]
    assert body.count("Porto food") == 1 and "### Bakeries" in body and f"(#/notes/{first.id})" in body
    done = commands.run(session, [step])
    assert done["ok"] and session.query(Document).one().title == "Porto"


def test_with_no_subject_it_asks_which_and_with_no_note_it_says_so(client, session):
    manager.create_entry(session, content="Bread\nRye.")
    session.commit()
    assert "Which notes?" in _ask(client, "turn a few of my notes into a document")[0]
    assert "“sailing”" in _ask(client, "make a document from my sailing notes")[0]


def test_a_report_nothing_can_write_offers_the_notes_on_it(client, session):
    manager.create_entry(session, content="Bread\nRye with caraway.")
    session.commit()
    text = _ask(client, "write a document about bread")[0]
    assert "needs a model" in text and "make a document from my notes about bread" in text
