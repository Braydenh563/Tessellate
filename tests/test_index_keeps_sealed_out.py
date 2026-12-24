"""A job that read a note before it was made private cannot put its words back in the index.

The write path indexes the object it has in memory. A filing job, a sync or a second window that loaded a note, then
saved a change to it after somebody pressed Private, wrote its title to `search_docs` in the clear (2026-12-23)."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select, text

from tessellate.core import deps, vault
from tessellate.core.database import AskTurn, Attachment, Bookmark, Conversation, Document, Entry, MediaUpload, Recording, Reminder


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _rows() -> list[tuple]:
    with deps.get_db().session() as fresh:
        return [tuple(row) for row in fresh.execute(text("SELECT source, title FROM search_docs"))]


def _found(word: str) -> int:
    with deps.get_db().session() as fresh:
        return fresh.execute(text("SELECT count(*) FROM search_index WHERE search_index MATCH :word"), {"word": word}).scalar()


def test_a_note_sealed_since_it_was_read_stays_out(client):
    made = client.post("/entries", json={"content": "Quillwort plan\n\nThe spare key is under the pot."}).json()["id"]
    with deps.get_db().session() as early:
        early.expire_on_commit = False
        note = early.get(Entry, made)
        assert note.content.startswith("Quillwort")
        early.commit()  # nothing held open: the next change is a transaction of its own
        sealed = client.post(f"/entries/{made}/privacy", json={"private": True})
        assert sealed.status_code == 200
        note.filing_state = "failed"
        assert note.is_private is False, "the test needs the older copy"
        early.commit()
    assert _rows() == [] and _found("quillwort") == 0


def test_a_note_made_ordinary_again_comes_back(client):
    made = client.post("/entries", json={"content": "Quillwort plan"}).json()["id"]
    client.post(f"/entries/{made}/privacy", json={"private": True})
    assert _rows() == []
    client.post(f"/entries/{made}/privacy", json={"private": False})
    assert _rows() == [("notes", "Quillwort plan")] and _found("quillwort") == 1


def _seal(sql: str, **values: object) -> None:
    """Another connection sealing the row, as its own request would, unseen by the session that has it loaded."""
    with deps.get_db().session() as other:
        other.connection().execute(text(sql), values)
        other.connection().execute(text("DELETE FROM search_docs"))
        other.commit()


@pytest.mark.parametrize(
    ("make", "change", "seal"),
    [
        (lambda note: Reminder(text="Quillwort", entry_id=note, due_at=datetime(2026, 12, 23, 9)), {"priority": "high"}, "UPDATE entries SET is_private = 1"),
        (lambda note: Attachment(entry_id=note, filename="quillwort.txt", stored_name="a", mime="text/plain", size=1), {"filename": "quillwort2.txt"}, "UPDATE entries SET is_private = 1"),
        (lambda _note: MediaUpload(filename="a.txt", original_name="quillwort.txt"), {"original_name": "quillwort2.txt"}, "UPDATE media_uploads SET in_private_note = 1"),
        (lambda _note: Document(title="Quillwort", content="x"), {"title": "Quillwort two"}, "UPDATE documents SET is_private = 1"),
    ],
    ids=["reminder", "attachment", "upload", "document"],
)
def test_the_things_on_a_sealed_note_stay_out(client, make, change, seal):
    note = client.post("/entries", json={"content": "Boiler"}).json()["id"]
    with deps.get_db().session() as early:
        early.expire_on_commit = False
        thing = make(note)
        early.add(thing)
        early.commit()
        owner = early.get(Entry, note)  # kept: the session answers from it
        early.commit()
        assert any("uillwort" in title for _source, title in _rows())
        _seal(seal)
        for name, value in change.items():
            setattr(thing, name, value)
        assert owner.is_private is False, "the test needs the older copy"
        early.commit()
    assert _rows() == []


@pytest.mark.parametrize(
    ("thing", "change"),
    [
        (Conversation(title="Quillwort", messages="[]"), {"title": "Quillwort two"}),
        (AskTurn(question="Quillwort?", answer="Yes"), {"answer": "Quillwort, yes"}),
        (Bookmark(url="https://example.com/a", title="Quillwort"), {"title": "Quillwort two"}),
        (Reminder(text="Quillwort", due_at=datetime(2026, 12, 23, 9)), {"text": "Quillwort two"}),
        (Recording(title="Quillwort", state="saved", filename="a.webm"), {"title": "Quillwort two"}),
    ],
    ids=["chat", "ask", "bookmark", "reminder", "recording"],
)
def test_a_thing_moved_into_a_private_space_since_it_was_read_stays_out(client, thing, change):
    space = client.post("/spaces", json={"name": "Vault"}).json()["id"]
    with deps.get_db().session() as early:
        early.expire_on_commit = False
        early.add(thing)
        early.commit()
        assert any("uillwort" in title for _source, title in _rows())
        with deps.get_db().session() as other:
            other.connection().execute(text("UPDATE spaces SET is_private = 1 WHERE id = :id"), {"id": space})
            other.commit()
        _seal(f"UPDATE {thing.__tablename__} SET workspace_id = :space", space=space)  # noqa: S608  # the app's own names
        for name, value in change.items():
            setattr(thing, name, value)
        assert thing.workspace_id != space, "the test needs the older copy"
        early.commit()
    assert _rows() == []


def test_a_recording_on_a_private_note_is_still_found(client, session):
    """Only its space seals a recording, so a new name on it must not take it out of search for good."""
    note = client.post("/entries", json={"content": "Boiler"}).json()["id"]
    take = Recording(title="Site visit", entry_id=note, state="saved", filename="a.webm")
    session.add(take)
    session.commit()
    client.post(f"/entries/{note}/privacy", json={"private": True})
    take.title = "Second site visit"
    session.commit()
    assert _rows() == [("recordings", "Second site visit")]


def test_nothing_ordinary_is_kept_out(client, session):
    client.post("/entries", json={"content": "Boiler"})
    session.add_all([Document(title="Heating", content="x"), MediaUpload(filename="a.txt", original_name="pump.txt")])
    session.commit()
    assert {title for _source, title in _rows()} == {"Boiler", "Heating", "pump.txt"}
    assert session.scalars(select(Entry)).one().is_private is False
