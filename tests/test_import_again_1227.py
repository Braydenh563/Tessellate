"""A notebook folder brought in again after its Undo: what waits in the Bin comes back out of it. It counted as "already
here" and stayed there, so the import said it had nothing to do and the notebook stayed empty."""

from __future__ import annotations

import json

from tessellate.core.database import Entry, EntryLink, MediaUpload, Recording, Reminder
from tests.test_app_import_attachments import PNG
from tests.test_import_touched_1227 import _folder, _ok, _seen
from tests.test_import_undo_1227 import _here, _live, _notebook, _redo, _send, _undo


def _again(client, folder: dict) -> dict:
    return _send(client, folder, source="memorymap")


def test_a_folder_imported_again_after_its_undo_brings_everything_back(client, session):
    folder = _notebook(client, session)
    first = _again(client, folder)
    whole = _here(session)
    _undo(client, first["report"])
    second = _again(client, folder)
    assert (second["imported"], second["already"], second["documents"]) == (1, 0, 1), "written, not already here"
    assert _here(session) == whole
    assert second["ids"] == first["ids"], "the note itself, with its history, not a copy of it"
    _undo(client, second["report"])
    assert _here(session) == dict.fromkeys(whole, 0), "and this import's own Undo takes it out again"
    _redo(client, second["report"])
    assert _here(session) == whole
    assert session.query(Entry).count() == 1, "one note through all of it"


def test_the_preview_says_a_note_in_the_bin_will_come_in(client, session):
    folder = _notebook(client, session)
    _undo(client, _again(client, folder)["report"])
    parts = [("files", (name, data, "application/octet-stream")) for name, data in folder.items()]
    seen = _ok(client.post("/import/app?source=memorymap&dry_run=1", files=parts))
    assert [row["already"] for row in seen["notes"]] == [False]


def test_the_links_and_reminders_of_a_note_brought_back_are_there_once(client, session):
    one = _ok(client.post("/entries", json={"content": "Beans, see [[Leeks]]"}))["id"]
    two = _ok(client.post("/entries", json={"content": "Leeks"}))["id"]
    _ok(client.post(f"/entries/{one}/links", json={"target_id": two}) if not session.query(EntryLink).count() else client.get("/entries"))
    _ok(client.post("/reminders", json={"entry_id": one, "text": "Water", "due_at": "2031-01-01T09:00:00"}))
    folder = _folder(client)
    links = session.query(EntryLink).count()
    _ok(client.delete(f"/entries/{one}"))
    done = _again(client, folder)
    session.expire_all()
    assert (done["imported"], done["already"]) == (1, 1)
    assert session.query(EntryLink).count() == links and session.query(Reminder).count() == 1
    assert sorted(_live(session)) == [one, two]


def test_a_link_to_a_note_that_had_to_be_made_again_is_made_again(client, session):
    one = _ok(client.post("/entries", json={"content": "Beans"}))["id"]
    two = _ok(client.post("/entries", json={"content": "Leeks"}))["id"]
    _ok(client.post(f"/entries/{one}/links", json={"target_id": two}))
    folder = _folder(client)
    _ok(client.delete(f"/entries/{one}"))
    _ok(client.delete(f"/entries/{two}"))
    _ok(client.delete(f"/entries/{two}/purge"))
    _again(client, folder)
    session.expire_all()
    [link] = session.query(EntryLink).all()
    new = session.query(Entry).filter(Entry.content == "Leeks").one().id
    assert (link.source_entry_id, link.target_entry_id) == (one, new)


def test_a_note_the_folder_holds_as_binned_stays_in_the_bin(client, session):
    note = _ok(client.post("/entries", json={"content": "Thrown away"}))["id"]
    _ok(client.delete(f"/entries/{note}"))
    done = _again(client, _folder(client))
    assert done["imported"] == 0 and _live(session) == []


def test_of_two_alike_the_one_not_in_the_bin_is_the_one_here(client, session):
    note = _ok(client.post("/entries", json={"content": "Twice"}))["id"]
    folder = _folder(client)
    twin = session.get(Entry, note)
    session.add(Entry(content=twin.content, created_at=twin.created_at, category_id=twin.category_id, is_deleted=True, deleted_at=twin.created_at))
    session.commit()
    done = _again(client, folder)
    assert (done["imported"], done["already"]) == (0, 1) and _live(session) == [note]


def test_an_edited_page_whose_note_is_in_the_bin_comes_back_with_the_new_words(client, session):
    note = _ok(client.post("/entries", json={"content": "Plant the beans."}))["id"]
    folder = _folder(client)
    name = next(n for n in folder if n.endswith(".md") and b"Plant the beans." in folder[n])
    folder[name] = folder[name].replace(b"Plant the beans.", b"Plant the beans in May.")
    _ok(client.delete(f"/entries/{note}"))
    done = _again(client, folder)
    session.expire_all()
    assert _live(session) == [note] and session.get(Entry, note).content == "Plant the beans in May."
    _undo(client, done["report"])
    session.expire_all()
    assert _live(session) == [] and session.get(Entry, note).content == "Plant the beans."


def test_a_recording_and_a_picture_come_back_too(client, session):
    picture = _ok(client.post("/media/upload", files={"file": ("bed.png", PNG, "image/png")}))
    _ok(client.post("/entries", json={"content": f"The bed ![bed]({picture['url']})"}))
    folder = _folder(client)
    folder["recordings/talk-1.webm"] = b"\x1aE\xdf\xa3 sound"
    folder["recordings/talk-1.webm.json"] = json.dumps({"id": 5, "filename": "talk-1.webm", "title": "A talk"}).encode()
    for model in (Entry, MediaUpload):
        session.query(model).delete()
    session.commit()
    first = _again(client, folder)
    here = lambda: (len(_live(session)), session.query(MediaUpload).count(), session.query(Recording).filter(Recording.deleted_at.is_(None)).count())  # noqa: E731
    whole = here()
    assert whole[:2] == (1, 1), first
    _undo(client, first["report"])
    session.expire_all()
    assert here() == (0, 0, 0)
    second = _again(client, folder)
    session.expire_all()
    assert here() == whole
    _undo(client, second["report"])
    session.expire_all()
    assert here() == (0, 0, 0)
    assert client.get(picture["url"]).status_code == 404


def test_a_note_brought_back_and_then_worked_on_stays_at_the_next_undo(client, session):
    folder = _notebook(client, session)
    _undo(client, _again(client, folder)["report"])
    done = _again(client, folder)
    _ok(client.post("/entries/mark-many", json={"ids": done["ids"], "mark": "favourite", "on": True}))
    assert _seen(client, done["report"])["kept"] == 1
    _undo(client, done["report"])
    assert _live(session) == done["ids"]
