"""Source text: the page's halves are asserted as shapes (the runs are browser drives).

Second review of the private-copy guards (2026-12-22): a purge gives a reminder its own words back, a private
contact's name leaves the database file, words read out of a private note's file start private, a restored folder
keeps the words, and the writing desk keeps no private words in the browser."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from tests._app_js import all_js_text
from tessellate.core import deps, vault
from tessellate.core.database import Entry, Reminder

NOTE = "Call the vet Friday about Quillfeather"

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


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
    answer = client.delete(f"/entries/{note_id}")
    assert answer.status_code in (200, 204)
    done = client.delete(f"/entries/{note_id}/purge")
    assert done.status_code == 200, done.text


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


@pytest.mark.parametrize(
    "shape",
    [
        "if (peek > 0) return detail;",
        "fields[\"@desk-from\"]",
        "if (entry.is_private) draftFromNote = entry.id;",
        "from_note_id: rec.entry_id",
        "defer_filing: true, from_file }",
    ],
)
def test_the_browser_keeps_no_private_desk_words_and_says_the_source(shape):
    """What each desk and capture path sends; the server's half is tests/test_desk_private_words.py."""
    assert shape in all_js_text()


@pytest.mark.parametrize(
    "shape",
    [
        "Not kept: this draft is only on this screen. Save it to keep it.",
        'window.addEventListener("beforeunload"',
        '"writingRoomDraft"',
        "new CustomEvent(\"mm-desk\", { detail })",
        "This draft was also changed in another window. Both are kept.",
    ],
)
def test_the_desk_says_when_it_is_not_kept_and_stores_nothing_first(shape):
    """Source text: the page's half of the held desk; the run is the browser drive, the server's half is test_desk_private_words.py."""
    assert shape in all_js_text()


@pytest.mark.parametrize("private", [True, False])
def test_the_page_can_ask_whether_a_pictures_words_are_private(client, session, private):
    vault.create(session, "test-passphrase")
    session.commit()
    try:
        note = client.post("/entries", json={"content": "A scan", "private": private}).json()["id"]
        sent = client.post(f"/entries/{note}/files", files={"file": ("scan.txt", b"x", "text/plain")})
        url = f"/files/{sent.json()['attachments'][0]['id']}"
        said = client.get("/kept-words/private-source", params={"url": url})
        assert said.status_code == 200, said.text
        assert said.json() == {"is_private": private}
    finally:
        vault.close()


@pytest.mark.parametrize(
    ("file", "shape"),
    [
        ("library-ocr-actions.js", "appendSelectionToNote(content, {\n    from: from_file,"),
        ("selection-popup.js", 'const noteId = noteIdOf(at) ?? ((stage?.url || stage?._src || "").split("?")[0] || null);'),
        ("selection-popup.js", 'sourceFields[typeof from === "string" ? "from_file" : "from_note_id"] = from;'),
        ("selection-popup.js", "/kept-words/private-source?url="),
        ("notes-lazy.js", "from: [draftFromNote, draftNoteId, ...draftSources.map((s) => s.id)]"),
        ("whiteboard.js", "from: board.id"),
    ],
)
def test_every_way_of_adding_words_to_a_note_names_where_they_came_from(file, shape):
    assert shape in (JS / file).read_text(encoding="utf-8")


def test_the_browser_keeps_only_the_words_the_server_judged():
    """Source text: the page's half, driven in a browser; the server's half is test_desk_locked_words.py. The immediate write is gone (review): a change typed after the last answer was never judged, so it is not
    written. Driven in a browser by hand; these are the shapes that keep it so."""
    desk = (JS / "writing-desk.js").read_text(encoding="utf-8")
    listener = desk[desk.index('document.addEventListener("mm-desk"'):desk.index("function keepDeskIn")]
    assert "prefs.set" not in listener
    assert desk.count("prefs.set(DRAFT_STORE") == 1
    assert "if (said.plain && !blank) prefs.set(DRAFT_STORE, JSON.stringify(fitted(desk)));" in desk
    assert 'window.addEventListener("pagehide"' in desk
