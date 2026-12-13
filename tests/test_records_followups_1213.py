"""The follow-ups of every item kind in Matching records and Chat sources (LEDGER L-chat-664 to 668,
L-general-551): saved chats, spaces, saved searches and templates listed, stored items found by meaning,
an empty board named, a document never grouped as a note, and a file or image opened by its own table.

The owner, 2026-12-13: "documents and graphs and all items should appear in the matching records in the
ask tab and also as sources in the chat if they are relevant or are a match, not just notes", and "make
sure the ai and composer can properly reference and see the new matching records". Fixed clock throughout."""

from __future__ import annotations

import datetime as dt
import json
import shutil

import pytest

from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_ask_owner_1213 import _ask

NOW = dt.datetime(2026, 12, 13, 10, 0)


def _rows(meta: dict) -> list[tuple]:
    return [(r.get("kind"), r["id"]) for r in meta["raw_results"]]


@pytest.fixture
def glacier(session, client, monkeypatch):
    """Two notes, two documents and an empty mind map on one subject."""
    pin_clock(monkeypatch, NOW)
    ids = {"notes": [client.post("/entries", json={"content": text}).json()["id"] for text in (
        "Glacier walk with the survey team was cold.", "The glacier survey needs new boots and a tent.")]}
    ids["docs"] = [client.post("/documents", json={"title": title, "content": body}).json()["id"] for title, body in (
        ("Glacier survey report", "The glacier survey measured the moraine retreat."),
        ("Glacier survey notes", "Survey of the glacier tongue in March."))]
    ids["map"] = client.post("/whiteboard/boards", json={"name": "Glacier survey plan", "type": "map"}).json()["id"]
    return ids


# --- L-chat-668: a document is no note of a category ----------------------------------------------


def test_a_composed_overview_never_groups_documents_as_notes_of_their_kind(glacier, client):
    """Before: "Mostly they are about Document and Uncategorised. Your Document notes go together:
    Glacier survey notes and Glacier survey report, all filed under Document." A document's
    category is its kind, not a theme the person filed notes under."""
    text = _ask(client, "glacier survey")["text"]
    assert "Document notes" not in text and "filed under Document" not in text, text
    assert "about Document" not in text, text
    #: The documents are still read and named.
    assert "Glacier survey report" in text and "Glacier survey notes" in text, text
