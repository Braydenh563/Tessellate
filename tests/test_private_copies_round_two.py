"""Second review of the private-copy guards (2026-12-22): a purge gives a reminder its own words back, a private
contact's name leaves the database file, words read out of a private note's file start private, a restored folder
keeps the words, and the writing desk keeps no private words in the browser."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import text as sql

from tests._app_js import all_js_text
from tessellate.core import deps, vault
from tessellate.core.database import Entry, Reminder

PLACEHOLDER = "Follow up on a private note"
NOTE = "Call the vet Friday about Quillfeather"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, content=NOTE, private=False):
    note = client.post("/entries", json={"content": content}).json()
    if private:
        _privacy(client, note["id"], True)
    return note


def _privacy(client, entry_id, private):
    done = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert done.status_code == 200, done.text


def _remind(client, note_id, words):
    made = client.post("/reminders", json={"text": words, "entry_id": note_id, "due_at": "2099-01-01T09:00:00Z"})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _row(session, reminder_id):
    session.expire_all()
    row = session.get(Reminder, reminder_id)
    return row.text, row.entry_id


def _purge(client, note_id):
    assert client.delete(f"/entries/{note_id}").status_code in (200, 204)
    done = client.delete(f"/entries/{note_id}/purge")
    assert done.status_code == 200, done.text


@pytest.mark.parametrize("words", [NOTE, "Follow up: Call the vet Friday"])
def test_deleting_the_private_note_for_good_gives_the_reminder_its_words_back(client, session, words):
    note = _note(client)
    made = _remind(client, note["id"], words)
    _privacy(client, note["id"], True)
    assert _row(session, made)[0] == PLACEHOLDER
    _purge(client, note["id"])
    assert _row(session, made) == (words, None)


def test_a_purge_while_locked_keeps_the_words_sealed_until_the_next_unlock(client, session):
    from tessellate.entry import manager_purge, private_once

    note = _note(client)
    made = _remind(client, note["id"], NOTE)
    _privacy(client, note["id"], True)
    assert client.delete(f"/entries/{note['id']}").status_code in (200, 204)
    vault.close()
    session.expire_all()
    manager_purge.purge_expired_deleted(session, days=-1, uploads_dir=deps.get_config().uploads_dir)
    assert _row(session, made) == (PLACEHOLDER, None)
    stored = session.execute(sql("SELECT kept_words FROM reminders WHERE id = :i"), {"i": made}).scalar()
    assert stored and "Quillfeather" not in stored
    assert vault.open_with(session, "test-passphrase")
    private_once.run(session)
    assert _row(session, made) == (NOTE, None)


def test_a_purge_while_locked_gives_back_a_description_on_a_reminder_with_its_own_words(client, session):
    from tessellate.entry import manager_purge, private_once

    note = _note(client)
    body = {"text": "ring the clinic", "description": NOTE, "entry_id": note["id"], "due_at": "2099-01-01T09:00:00Z"}
    made = client.post("/reminders", json=body).json()["id"]
    _privacy(client, note["id"], True)
    assert client.delete(f"/entries/{note['id']}").status_code in (200, 204)
    vault.close()
    session.expire_all()
    manager_purge.purge_expired_deleted(session, days=-1, uploads_dir=deps.get_config().uploads_dir)
    session.commit()
    vault.open_with(session, "test-passphrase")
    private_once.run(session)
    session.commit()
    session.expire_all()
    row = session.get(Reminder, made)
    assert (row.text, row.description, row.entry_id) == ("ring the clinic", NOTE, None)
    assert row.kept_words is None


def test_a_private_contacts_name_leaves_the_database_file(client, session):
    made = client.post("/contacts", json={"name": "Zephyrine Quillwort"})
    assert made.status_code in (200, 201), made.text
    done = client.post(f"/contacts/{made.json()['id']}/privacy", json={"private": True})
    assert done.status_code == 200, done.text
    data_dir = deps.get_config().data_dir
    holding = [p.name for p in data_dir.rglob("*") if p.is_file() and b"Zephyrine" in p.read_bytes() and p.suffix != ".log"]
    assert holding == []


def _attach(client, note_id):
    sent = client.post(f"/entries/{note_id}/files", files={"file": ("scan.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64), "image/png")})
    assert sent.status_code == 201, sent.text
    return sent.json()["attachments"][0]["id"]


@pytest.mark.parametrize("path", ["/files/{}", "/files/{}/pdf-page/0"])
def test_words_read_from_a_private_notes_file_start_private(client, session, path):
    note = _note(client)
    file_id = _attach(client, note["id"])
    _privacy(client, note["id"], True)
    made = client.post("/entries", json={"content": "Text read from it", "from_file": path.format(file_id)})
    assert made.status_code in (200, 201), made.text
    session.expire_all()
    assert session.get(Entry, made.json()["id"]).is_private is True


def test_words_read_from_a_readable_notes_file_stay_readable(client, session):
    note = _note(client)
    file_id = _attach(client, note["id"])
    made = client.post("/entries", json={"content": "Text read from it", "from_file": f"/files/{file_id}"})
    session.expire_all()
    assert not session.get(Entry, made.json()["id"]).is_private


def test_words_read_from_a_picture_a_private_note_shows_start_private(client, session):
    sent = client.post("/media/upload", files={"file": ("p.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64), "image/png")})
    assert sent.status_code in (200, 201), sent.text
    url = sent.json()["url"]
    _note(client, f"A scan\n\n![p]({url})", private=True)
    made = client.post("/entries", json={"content": "Text read from it", "from_file": url})
    session.expire_all()
    assert session.get(Entry, made.json()["id"]).is_private is True


@pytest.mark.parametrize("locked_at_export", [False, True])
def test_a_folder_export_brings_the_reminders_words_back(client, session, locked_at_export):
    note = _note(client)
    made = _remind(client, note["id"], NOTE)
    _privacy(client, note["id"], True)
    if locked_at_export:
        vault.close()
    archive = client.get("/export/folder").content
    if locked_at_export:
        assert vault.open_with(session, "test-passphrase")
    _purge(client, note["id"])
    assert client.delete(f"/reminders/{made}").status_code in (200, 204)
    done = client.post("/import/app?source=memorymap", files=[("files", ("tessellate-notebook.zip", archive, "application/zip"))])
    assert done.status_code == 201, done.text
    session.expire_all()
    new_id, words, entry_id, kept = session.execute(
        sql("SELECT id, text, entry_id, kept_words FROM reminders WHERE entry_id IS NOT NULL ORDER BY id DESC LIMIT 1")
    ).one()
    assert words == PLACEHOLDER
    assert kept and "Quillfeather" not in kept, "the kept words are stored sealed"
    _privacy(client, entry_id, False)
    assert _row(session, new_id)[0] == NOTE


@pytest.mark.parametrize(
    "shape",
    [
        "if (draftFromNote) return prefs.remove(DRAFT_STORE);",
        "fields[\"@desk-from\"]",
        "if (entry.is_private) draftFromNote = entry.id;",
        "from_note_id: rec.entry_id",
        "from_file: raw",
    ],
)
def test_the_browser_keeps_no_private_desk_words_and_says_the_source(shape):
    assert shape in all_js_text()


def test_the_desk_is_given_the_private_notes_words_and_no_others(client, session):
    _note(client)
    note = _note(client, "Kept to myself: " + NOTE, private=True)
    assert client.get("/drafts/private-words").json() == [{"id": note["id"], "content": "Kept to myself: " + NOTE}]
    assert client.delete(f"/entries/{note['id']}").status_code in (200, 204)
    assert [n["id"] for n in client.get("/drafts/private-words").json()] == [note["id"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize(
    ("text", "ids", "found"),
    [
        (NOTE, [], 2),
        (f"Draft in progress.\n{NOTE}\nAnd more.", [], 2),
        (f"Carried on: {NOTE} and then some", [], 2),
        ("Pin 4471\nsomething else", [], 3),
        ("I typed Pin 4471 in passing", [], None),
        ("an edited translation with none of the words", [], None),
        ("an edited translation with none of the words", [3], 3),
        ("Readable words only", [1], None),
    ],
)
def test_a_draft_from_an_earlier_build_is_traced_to_its_private_note(text, ids, found):
    source = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "writing-desk.js").read_text(encoding="utf-8")
    function = source[source.index("  function privateSourceOf") : source.index("  //: A draft stored by an earlier")]
    notes = [{"id": 2, "content": NOTE}, {"id": 3, "content": "Bank\nPin 4471"}]
    script = f"{function}\nconsole.log(JSON.stringify(privateSourceOf({json.dumps(notes)}, {json.dumps(text)}, {json.dumps(ids)})));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == found


def test_the_desk_asks_for_a_stored_drafts_source_before_it_can_be_saved():
    code = all_js_text()
    assert 'onSurface("notes", findDraftSource);' in code
    assert "await findDraftSource();" in code
