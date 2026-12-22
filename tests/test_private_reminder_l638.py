"""L-general-638: a reminder on a note turned private leaves no clear copy of its words in the search index or the audit log.

The reminder's own `text` column stays (it fires a notification while the vault is locked, and every lister already
words it as a private reminder); the copies made from it do not.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tessellate.core import vault
from tessellate.core.database import Reminder

SECRET = "Quillfeather canary reminder 55103"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


#: The index's tables: its text sits in the side table since L-general-1564.
_INDEX = ("search_index", "search_docs")


def _where(session, word):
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


def _remind(client, note_id):
    made = client.post("/reminders", json={"text": SECRET, "entry_id": note_id, "due_at": "2099-01-01T09:00:00Z"})
    assert made.status_code in (200, 201), made.text
    return made.json()


def test_a_reminders_words_leave_the_search_index_and_audit_log_when_its_note_turns_private(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    _remind(client, note["id"])
    before = _where(session, "Quillfeather")
    assert any(w.startswith(_INDEX) for w in before) and "audit_log.detail" in before
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200
    session.expire_all()
    left = [w for w in _where(session, "Quillfeather") if w != "reminders.text"]
    assert left == []


def test_the_reminder_is_searchable_again_when_the_note_is_made_ordinary(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    _remind(client, note["id"])
    client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    client.post(f"/entries/{note['id']}/privacy", json={"private": False})
    session.expire_all()
    assert session.query(Reminder).count() == 1
    assert any(w.startswith(_INDEX) for w in _where(session, "Quillfeather"))


#: Every table with a column that points at a note, and what sealing the note does to it. A new table fails the test
#: below until it has a row here, so nothing derived from a note's words is added without someone deciding (the class
#: the audit found: `set_private` sealed a hand-kept list and nothing else).
DISPOSITION = {
    "attachments": "private_files.seal: the file, its OCR text and caption",
    "binned_readings": "a binned file's reading; private_files.seal",
    "chunk_vectors": "deleted by set_private",
    "derived_facts": "set_private: untouched facts deleted, tombstones and edits lose the model's words (L-general-1010)",
    "document_links": "ids only",
    "embeddings": "deleted by set_private",
    "embeddings_staged": "vectors only",
    "entity_mentions": "deleted by set_private",
    "entry_bookmarks": "ids only",
    "entry_categories": "ids only",
    "entry_dates": "deleted by set_private",
    "entry_opens": "a day, no words",
    "entry_properties": "sealed by set_private",
    "entry_revisions": "sealed by _encrypt_history",
    "contact_notes": "ids only; a private or binned note is left out of every list (repo/contacts.py)",
    "goal_notes": "ids only",
    "note_group_members": "ids only",
    "note_scores": "numbers only",
    "page_reads": "private_files.seal",
    "promise_marks": "a sentence hash and a state only; the words are read from the note each time",
    "recordings": "private_files.seal",
    "review_cards": "a schedule and a question hash only; the words are read from the note at review time (L-chat-828)",
    "reminders": "the app's own copies of the note are replaced and kept sealed, the person's words stay (fires while locked); search row and audit words go (L-general-638)",
    "tensions": "set_private blanks the reason, keeps the status (L-general-1010)",
    "whiteboard_nodes": "a card's thread sealed in place with its note or its board (L-whiteboard-204)",
}


def test_every_table_that_points_at_a_note_has_a_sealing_decision() -> None:
    from tessellate.core.database import Base

    pointing = {
        table.name
        for table in Base.metadata.tables.values()
        if {"entry_id", "source_id"} & {column.name for column in table.columns}
    }
    assert pointing - set(DISPOSITION) == set(), "a new table points at a note: say what sealing the note does to it"
    assert set(DISPOSITION) - pointing == set(), "a table in DISPOSITION no longer exists"
