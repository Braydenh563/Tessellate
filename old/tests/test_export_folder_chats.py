"""The notebook folder export promises Import reads it back, so a reminder tied
to nothing and a saved chat travel too (audit 1222: 77 reminders in, 12 back;
4 chats in, none back)."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import timedelta

from tessellate.core import deps, spacelock
from tessellate.core.database import Conversation, Document, Entry, Reminder
from tests._clock import SUITE_NOW
from tests.test_private_spaces import _db_text

DUE = SUITE_NOW.replace(tzinfo=None) + timedelta(days=3)


def _notebook(session) -> int:  # noqa: ANN001
    note = Entry(content="The ferry leaves at nine.")
    document = Document(title="Trip", content="Plan")
    session.add(document)
    session.add(note)
    session.flush()
    session.add(Reminder(text="Ring the ferry office", due_at=DUE, done=True, recurring="weekly"))
    turn = {"question": "When?", "answer": "At nine.", "note_ids": [note.id], "connected_ids": [note.id],
            "document_ids": [document.id], "file_ids": [7],
            "raw_results": [{"id": note.id, "content": note.content}],
            "sentence_grounding": [{"note_id": note.id, "sentence": "At nine."}]}
    parent = Conversation(title="Ferry", messages=json.dumps([turn]), folder="Trips", pinned=True)
    session.add(parent)
    session.flush()
    session.add(Conversation(title="Ferry, again", messages="[]", forked_from_id=parent.id, forked_at_turn=0))
    session.commit()
    return note.id


def _export(client) -> bytes:
    response = client.get("/export/folder")
    assert response.status_code == 200
    return response.content


def _import(client, data: bytes):  # noqa: ANN202
    response = client.post("/import/app?source=memorymap",
                           files=[("files", ("tessellate-notebook.zip", data, "application/zip"))])
    assert response.status_code == 201, response.text
    return response.json()


def _empty(session) -> None:  # noqa: ANN001

    for model in (Reminder, Conversation, Document, Entry):
        for row in session.query(model):
            session.delete(row)
        session.commit()


def test_a_folder_brings_back_loose_reminders_and_chats(client):
    session = deps.get_db().session()
    old = _notebook(session)
    data = _export(client)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        counts = json.loads(archive.read("index.json"))["counts"]
        said = "\n".join(archive.read(n).decode() for n in archive.namelist() if n.startswith("chats/") and n.endswith(".md"))
    assert (counts["reminders"], counts["chats"]) == (1, 2)
    assert "At nine." in said, "a chat reads anywhere, like a note"

    _empty(session)
    report = _import(client, data)
    assert not report["skipped"], report["skipped"]
    session.expire_all()

    reminder = session.query(Reminder).one()
    assert (reminder.text, reminder.due_at.replace(tzinfo=None), reminder.done, reminder.recurring) == ("Ring the ferry office", DUE, True, "weekly")
    note = session.query(Entry).one()
    assert note.id != old, "the test needs new ids to mean anything"
    chat, fork = session.query(Conversation).order_by(Conversation.title).all()
    assert (chat.title, chat.folder, chat.pinned, fork.forked_from_id) == ("Ferry", "Trips", True, chat.id)
    turn = json.loads(chat.messages)[0]
    assert turn["note_ids"] == turn["connected_ids"] == [note.id]
    assert [r["id"] for r in turn["raw_results"]] == [note.id]
    assert turn["sentence_grounding"][0]["note_id"] == note.id

    assert turn["document_ids"] == [session.query(Document).one().id]
    assert turn["file_ids"] == [], "a file the folder does not hold is not another file's number"

    _import(client, data)
    session.expire_all()
    assert (session.query(Reminder).count(), session.query(Conversation).count()) == (1, 2)
    session.close()


SECRET = "the boathouse key is under the third plank"


def test_a_private_spaces_chat_is_never_written_readable(client):
    """Exported while the space is open, imported after it is locked."""
    spacelock.close_all()
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "a long pass phrase"}).json()["token"]
    space = client.post("/spaces", json={"name": "Boathouse", "is_private": True}).json()["id"]
    unlocked = client.post("/private-spaces/unlock", json={"secret": "a long pass phrase"})
    assert unlocked.status_code == 200
    h = {"X-Workspace-ID": space}
    saved = client.post("/conversations", json={"question": "Where is the key?", "answer": SECRET}, headers=h)
    assert saved.status_code == 201, saved.text
    data = client.get("/export/folder", params={"include_private_spaces": "1"}, headers=h).content
    removed = client.delete(f"/conversations/{saved.json()['id']}", headers=h)
    assert removed.status_code < 300
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert SECRET in "".join(archive.read(n).decode() for n in archive.namelist() if n.startswith("chats/"))

    locked = client.post("/private-spaces/lock")
    assert locked.status_code == 200
    _import(client, data)
    assert SECRET not in _db_text()
    again = client.post("/private-spaces/unlock", json={"secret": "a long pass phrase"})
    assert again.status_code == 200
    back = client.get("/conversations", headers=h).json()
    assert [c["title"] for c in back] == ["Where is the key?"], "back where it was"
    spacelock.close_all()
