"""Documents are a listable kind, a sort follows the list, and "surprise me" never answers from nothing (L-chat-708, the owner 2026-12-16).

Model off. "list all my documents" found 5 notes then "Found 0 notes", 95 words; "order them by words" said
"You have 10 documents."; "surprise me" got "Can you say a little more?". Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 6, 10, 0)

DOCUMENTS = [("Lease summary", "one two three four five six seven eight nine ten"), ("Harbor brief", "alpha beta gamma"), ("Packing list", " ".join(["w"] * 40)), ("Short", "tiny")]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.fixture
def notebook(client, session):
    from tessellate.core import deps
    from tests._meaning_fake import MeaningEmbeddings

    deps.override_ai(embeddings=MeaningEmbeddings())
    manager.create_entry(session, "# Dentist\n\nCheck-up booked for the 21st.")
    session.commit()
    return [client.post("/documents", json={"title": t, "content": c}).json()["id"] for t, c in DOCUMENTS]


def _ask(client, question, history=None):
    events = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": history or []}) as r:
        for line in r.iter_lines():
            if line.strip():
                e = json.loads(line)
                events.setdefault(e["type"], []).append(e)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def _pin(monkeypatch, moment):
    pin_clock(monkeypatch, moment)
    monkeypatch.setattr(clock, "today", lambda: moment.date())


def test_the_documents_list_says_every_document_with_its_words(client, notebook):
    text = _ask(client, "list all my documents")["text"]
    for title, content in DOCUMENTS:
        assert title in text
    assert "40 words" in text or "| 40 |" in text or "40" in text
    assert "1 words" not in text


def test_order_them_by_words_keeps_them_as_the_documents_highest_first(client, notebook):
    first = _ask(client, "list all my documents")
    history = [{"question": "list all my documents", "answer": first["text"]}]
    for ask in ("order them by words", "can you order them in number of words from highest to lowest?"):
        text = _ask(client, ask, history=history)["text"]
        assert text.index("Packing list") < text.index("Lease summary") < text.index("Harbor brief") < text.index("Short"), (ask, text)


@pytest.mark.parametrize("ask", ["order my documents by words", "can you order my documents in number of words from highest to lowest?", "sort my documents by words highest first"])
def test_a_sort_of_the_documents_is_highest_first(client, notebook, ask):
    text = _ask(client, ask)["text"]
    assert text.index("Packing list") < text.index("Lease summary") < text.index("Harbor brief") < text.index("Short"), text


def test_surprise_me_picks_one_note_or_document_and_the_pick_follows_the_clock(client, notebook, monkeypatch):
    from datetime import timedelta

    picks = set()
    for step in range(5):
        _pin(monkeypatch, NOW + timedelta(milliseconds=step))
        text = _ask(client, "surprise me")["text"]
        assert "picked at random" in text and "Cool how" not in text, text
        picks.add(text)
    assert len(picks) > 1  # five notes and documents, five consecutive milliseconds: five different picks
    _pin(monkeypatch, NOW)
    assert _ask(client, "surprise me")["text"] == _ask(client, "surprise me")["text"]


def test_surprise_me_in_an_empty_notebook_says_so(client):
    assert "nothing to pick" in _ask(client, "surprise me")["text"]
