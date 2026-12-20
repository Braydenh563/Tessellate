"""Making a note private clears what the app derived from its words (L-general-1010)."""

from __future__ import annotations

import pytest

from tessellate.core import vault
from tessellate.core.database import DerivedFact, DerivedTension, stamp

SECRET = "Quillfeather"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _fact(session, note_id, **kw):
    row = DerivedFact(entry_id=note_id, kind="claim", text=f"{SECRET} claim", computed_at=stamp(), **kw)
    session.add(row)
    session.commit()
    return row.id


def test_derived_words_leave_when_the_note_turns_private(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    other = client.post("/entries", json={"content": "another"}).json()
    plain = _fact(session, note["id"])
    gone = _fact(session, note["id"], deleted_at=stamp(), original_text=SECRET, payload=SECRET)
    edited = _fact(session, note["id"], edited_by_user=True, original_text=SECRET, payload=SECRET)
    session.add(DerivedTension(pair=f"{note['id']}-{other['id']}", earlier_id=note["id"], later_id=other["id"], status="dismissed", reason=SECRET))
    session.commit()
    sealed = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert sealed.status_code == 200
    session.expire_all()
    assert session.get(DerivedFact, plain) is None
    tomb = session.get(DerivedFact, gone)
    assert (tomb.text, tomb.original_text, tomb.payload) == ("", None, None) and tomb.deleted_at is not None
    mine = session.get(DerivedFact, edited)
    assert (mine.original_text, mine.payload) == (None, None) and SECRET in mine.text
    tension = session.query(DerivedTension).one()
    assert tension.reason == "" and tension.status == "dismissed"
