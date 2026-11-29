"""The audit and notes repositories' single-row verbs, against a real session."""

from __future__ import annotations

from tessellate.core.database import AuditLog, Entry
from tessellate.repo import audit, notes


def test_delete_event_removes_the_row_and_says_whether_it_was_there(session):
    row = AuditLog(action="correction", entity_type="tension", entity_id=1)
    session.add(row)
    session.flush()
    row_id = row.id
    assert audit.delete_event(session, row_id) is True
    session.flush()
    assert session.get(AuditLog, row_id) is None
    assert audit.delete_event(session, row_id) is False


def test_notes_find_is_the_row_or_none_binned_and_private_included(session):
    note = Entry(content="n", is_deleted=True, is_private=True)
    session.add(note)
    session.flush()
    assert notes.find(session, note.id) is note
    assert notes.find(session, note.id + 999) is None
