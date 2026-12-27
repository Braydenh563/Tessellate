"""A reminder on a private document keeps its words as the document does (L-chat-7406): they were stored in the clear,
and its search row kept them, so "what reminders do I have on Zanzibar page" printed them."""

from __future__ import annotations


import pytest
from sqlalchemy import text

from tessellate.core import spacelock, vault
from tessellate.core.database import Document, Reminder
from tessellate.entry import private_once, private_space
from tests import _composer_book as nb
from tests._clock import pin_clock

PASSWORD = "first-pass"
WORDS = "Visa for Ouagadougou"
ASKED = ["what reminders do i have on Kilimanjaro page", "do i have anything about Kilimanjaro", "when is my Visa reminder", "reminders about Visa", "my reminders", "what is on 21 October"]


@pytest.fixture()
def on_a_page(client, session, unlocked_vault, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    document = client.post("/documents", json={"title": "Kilimanjaro page", "content": "Kilimanjaro body"}).json()["id"]
    reminder = client.post("/reminders", json={"text": WORDS, "document_id": document, "due_at": "2026-10-21T09:00:00"}).json()["id"]
    return document, reminder


def _stored(session, reminder: int) -> str:
    return session.execute(text("SELECT text FROM reminders WHERE id = :id"), {"id": reminder}).scalar()


def _indexed(session) -> str:
    return repr(session.execute(text("SELECT title, body FROM search_index")).all())


def _switch(session, document: int, private: bool) -> None:
    session.expire_all()
    private_space.switch(session, session.get(Document, document), private)
    session.commit()


def _said(client, question: str, box: dict) -> str:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True, **box}) as response:
        return response.read().decode()


def test_the_words_are_sealed_with_their_document_and_back(session, on_a_page):
    document, reminder = on_a_page
    _switch(session, document, True)
    assert _stored(session, reminder) != WORDS and "Ouagadougou" not in _indexed(session)
    session.expire_all()
    assert session.get(Reminder, reminder).text == WORDS, "unlocked, the person still reads it"
    _switch(session, document, False)
    assert _stored(session, reminder) == WORDS


@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
def test_no_answer_says_them(client, session, on_a_page, box):
    _switch(session, on_a_page[0], True)
    for question in ASKED:
        said = _said(client, question, box)
        assert "Ouagadougou" not in said and "Kilimanjaro body" not in said, question


def test_one_set_on_a_private_document_is_sealed_from_the_start(client, session, on_a_page):
    document, _ = on_a_page
    _switch(session, document, True)
    later = client.post("/reminders", json={"text": WORDS, "document_id": document, "due_at": "2026-10-22T09:00:00"}).json()["id"]
    assert _stored(session, later) != WORDS and "Ouagadougou" not in _indexed(session)


def test_one_left_readable_by_an_earlier_version_is_sealed_at_the_next_unlock(session, on_a_page):
    document, reminder = on_a_page
    _switch(session, document, True)
    session.execute(text("UPDATE reminders SET text = :words WHERE id = :id"), {"words": WORDS, "id": reminder})
    session.execute(text("DELETE FROM audit_log WHERE action IN ('backfilled', 'names_sealed', 'papers_sealed')"))
    session.commit()
    assert vault.key() is not None
    private_once.run(session)
    assert _stored(session, reminder) != WORDS


@pytest.mark.parametrize("keep", [True, False])
def test_a_document_moved_into_a_private_space_takes_its_reminder(client, session, monkeypatch, keep):
    """The reminder stays in the space it was set in: only its words follow the document."""
    pin_clock(monkeypatch, nb.NOW)
    spacelock.close_all()
    client.headers.update({"X-Auth-Token": client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]})
    space = client.post("/spaces", json={"name": "Hidden", "is_private": True}).json()["id"]
    unlocked = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert unlocked.status_code == 200
    document = client.post("/documents", json={"title": "Kilimanjaro page", "content": "body"}).json()["id"]
    reminder = client.post("/reminders", json={"text": WORDS, "document_id": document, "due_at": "2026-10-21T09:00:00"})
    assert reminder.status_code == 201, reminder.text
    reminder = reminder.json()["id"]
    moved = client.post(f"/spaces/{space}/move", json={"kind": "document", "ids": [document]})
    assert moved.status_code == 200
    session.expire_all()
    assert _stored(session, reminder) != WORDS
    home = client.post("/spaces/default/move", json={"kind": "document", "ids": [document], "keep_private": keep}, headers={"X-Workspace-ID": space})
    assert home.status_code == 200, home.text
    session.expire_all()
    assert (_stored(session, reminder) != WORDS) is keep
    spacelock.close_all()


def test_the_row_says_it_is_private_so_the_lock_screen_leaves_it_out(client, session, on_a_page):
    document, reminder = on_a_page
    before = client.get("/reminders").json()
    assert before[0]["private"] is False
    _switch(session, document, True)
    after = client.get("/reminders").json()
    assert after[0]["private"] is True
