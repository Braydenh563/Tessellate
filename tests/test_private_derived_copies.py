"""A private note's words never reach a new readable row: a copy, a child, a document, a reminder, the entity table or
the graph's tags."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tessellate.core import vault
from tessellate.core.database import Entity, Entry, Reminder

SECRET = "Quillfeather diagnosis 55103"
PRIVATE_WORDS = "Follow up on a private note"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _clear(session, word="Quillfeather"):
    """Every table and column that holds `word` as plain text."""
    found = []
    tables = [r[0] for r in session.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))]
    for table in tables:
        for col in [r[1] for r in session.execute(text(f'PRAGMA table_info("{table}")'))]:
            try:
                hit = session.execute(text(f'SELECT 1 FROM "{table}" WHERE CAST("{col}" AS TEXT) LIKE :w LIMIT 1'), {"w": f"%{word}%"}).first()
            except Exception:  # noqa: BLE001  # a virtual table the scan cannot read
                continue
            if hit:
                found.append(f"{table}.{col}")
    return found


def _note(client, content=SECRET, private=True, **more):
    note = client.post("/entries", json={"content": content, **more}).json()
    if private:
        _seal(client, note["id"])
    return note


def _seal(client, entry_id):
    sealed = client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert sealed.status_code == 200, sealed.text


def _private(session, entry_id):
    session.expire_all()
    return session.get(Entry, entry_id).is_private


def test_a_duplicate_of_a_private_note_starts_private(client, session):
    source = _note(client)
    copy = client.post("/entries", json={"content": f"{SECRET} (copy)", "from_note_id": source["id"]})
    assert copy.status_code == 201, copy.text
    assert _private(session, copy.json()["id"])
    assert _clear(session) == []


def test_a_copy_of_an_ordinary_note_stays_ordinary(client, session):
    source = _note(client, private=False)
    copy = client.post("/entries", json={"content": "a copy", "from_note_id": source["id"]}).json()
    assert not _private(session, copy["id"])


def test_a_child_of_a_private_note_starts_private(client, session):
    parent = _note(client)
    child = client.post("/entries", json={"content": "Wrenfield follow on", "parent_id": parent["id"], "defer_filing": True})
    assert child.status_code == 201, child.text
    assert _private(session, child.json()["id"])
    assert _clear(session, "Wrenfield") == []


def test_a_private_note_is_not_expanded_into_a_document(client, session):
    source = _note(client)
    made = client.post("/documents", json={"title": SECRET, "content": SECRET, "from_note_id": source["id"]})
    assert made.status_code == 422
    assert "private note's words stay in the note" in made.json()["detail"]
    assert _clear(session) == []


def test_extracting_from_a_private_note_is_refused(client, session):
    source = _note(client)
    made = client.post("/entries/extract/preview", json={"text": SECRET, "source_entry_ids": [source["id"]]})
    assert made.status_code == 422, made.text


def _remind(client, note_id, words, **more):
    made = client.post("/reminders", json={"text": words, "entry_id": note_id, "due_at": "2099-01-01T09:00:00Z", **more})
    assert made.status_code in (200, 201), made.text
    return made.json()


#: Only the app's own shapes: its "Follow up:" line and an exact copy. A bare two-word opening was replaced
#: before and is now left, because a person may have typed it (review, 2026-12-22).
@pytest.mark.parametrize("words", ["Follow up: Quillfeather diagnosis", f"Follow up: {SECRET}", SECRET])
def test_a_reminder_made_from_a_private_note_takes_none_of_its_words(client, session, words):
    note = _note(client)
    assert _remind(client, note["id"], words)["text"] == PRIVATE_WORDS
    assert _clear(session) == []


def test_a_reminder_on_a_private_note_keeps_words_of_the_persons_own(client, session):
    note = _note(client)
    assert _remind(client, note["id"], "Ring the clinic")["text"] == "Ring the clinic"


def test_a_reminder_read_from_a_selection_in_a_private_note_takes_none_of_its_words(client, session):
    note = _note(client)
    body = {"text": f"{SECRET} tomorrow at 9am", "entry_id": note["id"], "from_note": True}
    made = client.post("/reminders/parse", json=body)
    assert made.status_code == 201, made.text
    assert made.json()["text"] == PRIVATE_WORDS


def test_making_a_note_private_rewords_the_reminders_that_quote_it(client, session):
    note = _note(client, private=False)
    made = _remind(client, note["id"], "Follow up: Quillfeather diagnosis", recurring="weekly", description=SECRET)
    own = _remind(client, note["id"], "Ring the clinic")
    _seal(client, note["id"])
    session.expire_all()
    row = session.get(Reminder, made["id"])
    assert (row.text, row.recurring, row.description or "") == (PRIVATE_WORDS, "weekly", "")
    assert row.due_at.isoformat().startswith("2099-01-01T09:00")
    assert session.get(Reminder, own["id"]).text == "Ring the clinic"
    assert _clear(session) == []


def test_the_graph_gives_no_tags_for_a_private_note_while_unlocked(client, session):
    note = _note(client, content="plain", private=False, tags=["quillfeather"])
    _seal(client, note["id"])
    nodes = client.get("/graph").json()["nodes"]
    assert [n["tags"] for n in nodes if n["id"] == note["id"]] == [[]]


def _contact(client, **more):
    made = client.post("/contacts", json={"name": "Quillfeather Vale", **more})
    assert made.status_code in (200, 201), made.text
    return made.json()


def test_a_contact_made_private_takes_back_the_person_it_made(client, session):
    made = _contact(client)
    assert session.get(Entity, made["entity_id"]) is not None
    sealed = client.post(f"/contacts/{made['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200, sealed.text
    assert _clear(session) == []


def test_a_locked_private_contact_does_not_give_the_persons_name(client, session):
    entity = Entity(name="Quillfeather Vale", kind="person")
    session.add(entity)
    session.commit()
    made = _contact(client, is_private=True)
    assert made["entity_id"] == entity.id
    vault.close()
    page = client.get(f"/contacts/{made['id']}").json()
    assert page["locked"] and page["entity_name"] is None
