"""What hangs off a private note holds none of its words: its reminders (the table and a
locked folder export) and the activity log's lines about them (review 2026-12-22)."""

import io
import zipfile

import pytest
from sqlalchemy import text

from tessellate.core import vault
from tessellate.entry import private_log, private_tags

WORDS = "zqxreminder"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, private=False):
    made = client.post("/entries", json={"content": "A plain note"}).json()["id"]
    if private:
        response = client.post(f"/entries/{made}/privacy", json={"private": True})
        assert response.status_code == 200
    return made


def _remind(client, note):
    body = {"text": f"{WORDS} pay", "description": f"{WORDS} how", "location": f"{WORDS} where", "due_at": "2030-01-01T09:00:00", "entry_id": note}
    response = client.post("/reminders", json=body)
    assert response.status_code == 201


def _stored(session) -> str:
    session.commit()
    reminders = session.execute(text("SELECT text, description, location, people FROM reminders")).all()
    log = session.execute(text("SELECT detail, payload FROM audit_log")).all()
    return f"{reminders}{log}"


def _locked_export(client) -> bytes:
    vault.close()
    got = client.get("/export/folder")
    assert got.status_code == 200, got.text
    with zipfile.ZipFile(io.BytesIO(got.content)) as archive:
        return b"".join(archive.read(n) for n in archive.namelist())


@pytest.mark.parametrize("private_first", [True, False])
def test_a_private_notes_reminder_keeps_no_words(client, session, private_first):
    note = _note(client, private=private_first)
    _remind(client, note)
    if not private_first:
        client.post(f"/entries/{note}/privacy", json={"private": True})
    assert WORDS not in _stored(session)
    assert WORDS.encode() not in _locked_export(client)


def test_the_words_come_back_when_the_note_is_readable(client, session):
    note = _note(client, private=True)
    _remind(client, note)
    client.post(f"/entries/{note}/privacy", json={"private": False})
    assert client.get("/reminders").json()[0]["text"] == f"{WORDS} pay"
    assert f"{WORDS} where" in _stored(session)


def test_reminders_from_before_are_sealed_at_the_first_unlock(client, session):
    note = _note(client)
    _remind(client, note)
    session.execute(text("UPDATE entries SET is_private = 1 WHERE id = :i"), {"i": note})
    session.commit()
    private_tags.seal_legacy(session)
    private_log.hide_notes(session)  # both sweeps run after an unlock
    session.commit()
    assert WORDS not in _stored(session)


def test_a_reminder_can_be_set_while_locked_and_is_sealed_at_the_next_unlock(client, session):
    note = _note(client, private=True)
    vault.close()
    _remind(client, note)
    assert WORDS.encode() not in _locked_export(client)
    assert vault.open_with(session, "test-passphrase")
    private_tags.seal_legacy(session)
    private_log.hide_notes(session)
    session.commit()
    assert WORDS not in _stored(session)
