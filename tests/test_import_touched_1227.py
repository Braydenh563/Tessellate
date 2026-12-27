"""Undo and Redo of an import never take back, or write over, what a person did after it: one check for every kind of
thing (`entry/touched.py`), and the report counts what stays (review of the free roam, 2026-12-27)."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from tessellate.core import deps
from tessellate.core.database import Base, Bookmark, Category, Conversation, Document, Entry, MediaUpload, Recording, Reminder, WhiteboardNode
from tessellate.entry import import_report, manager, touched
from tests.test_import_undo_1227 import _notebook as _exported
from tests.test_import_undo_1227 import _live, _redo, _send, _undo


def _ok(answer):
    assert answer.status_code < 300, answer.text
    return answer.json() if answer.content else None


def _folder(client) -> dict:
    with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _seen(client, report: str) -> dict:
    return _ok(client.get(f"/import/reports/{report}"))["undo"]


# --- a note ---------------------------------------------------------------------------


def _group(client, note):
    group = _ok(client.post("/groups", json={"name": "Mine"}))["id"]
    _ok(client.post(f"/groups/{group}/notes", json={"ids": [note]}))


def _shelf(client):
    _ok(client.post("/categories", json={"name": "My shelf"}))
    return next(row["id"] for row in _ok(client.get("/categories")) if row["name"] == "My shelf")


ON_A_NOTE = {
    "favourite": lambda c, n: _ok(c.post("/entries/mark-many", json={"ids": [n], "mark": "favourite", "on": True})),
    "reminder": lambda c, n: _ok(c.post("/reminders", json={"entry_id": n, "text": "Ring them", "due_at": "2030-01-01T09:00:00"})),
    "category": lambda c, n: _ok(c.put(f"/entries/{n}", json={"category": "My shelf"})),
    "moved with others": lambda c, n: _ok(c.post("/categories/move", json={"entry_ids": [n], "category": "My shelf"})),
    "archive": lambda c, n: _ok(c.post(f"/entries/{n}/archive")),
    "tag": lambda c, n: _ok(c.put(f"/entries/{n}", json={"tags": ["mine"]})),
    "private": lambda c, n: _ok(c.post(f"/entries/{n}/privacy", json={"private": True})),
    "link to it": lambda c, n: _ok(c.post("/entries", json={"content": "See [[One]] for the rest."})),
    "also in": lambda c, n: _ok(c.put(f"/entries/{n}/also-in", json={"categories": ["My shelf"]})),
    "group": _group,
    "file on it": lambda c, n: _ok(c.post(f"/entries/{n}/files", files={"file": ("mine.txt", b"mine", "text/plain")})),
}


@pytest.mark.parametrize("act", ON_A_NOTE)
def test_a_note_something_was_done_with_since_stays_and_is_counted(client, session, open_vault, act):
    done = _send(client)
    note = next(e.id for e in session.query(Entry) if e.content.startswith("# One"))
    ON_A_NOTE[act](client, note)
    mine = [e.id for e in session.query(Entry) if e.id not in done["ids"] and e.id not in done.get("boards", [])]
    seen = _seen(client, done["report"])
    assert (seen["kept"], seen["notes"]) == (1, 2), act
    gone = _undo(client, done["report"])
    assert gone["kept"] == 1 and _live(session) == sorted([note, *mine]), act


def test_nothing_done_since_leaves_nothing_behind(client, session):
    """What the app does to a note by itself (opening it, filing it, a second category, its search index) is not a change."""
    done = _send(client)
    note = done["ids"][0]
    for _ in range(3):
        client.get(f"/entries/{note}")
        client.post(f"/entries/{note}/opened")
    entry = session.get(Entry, note)
    manager.record_filing(session, entry, "Filed by the app")
    from tessellate.repo import memberships

    also = manager.get_or_create_category(session, "Filed there too")
    memberships.set_entry_also_ids(session, entry, [also.id])
    manager.log_action(session, "filed", "entry", note, "also filed", actor=manager.FILING_ACTOR,
                       payload={"before": {"also_in": []}, "after": {"also_in": [also.id]}})
    entry.filing_state, entry.ai_confidence, entry.suggested_tags = "auto", 71, '["x"]'
    session.commit()
    assert _seen(client, done["report"])["kept"] == 0
    _undo(client, done["report"])
    assert _live(session) == []


def test_undo_again_after_a_redo_still_knows_what_was_done(client, session):
    done = _send(client)
    note = done["ids"][0]
    _undo(client, done["report"])
    _redo(client, done["report"])
    assert _seen(client, done["report"])["kept"] == 0
    ON_A_NOTE["favourite"](client, note)
    _undo(client, done["report"])
    assert _live(session) == [note]
    _redo(client, done["report"])
    _undo(client, done["report"])
    assert _live(session) == [note], "a redo does not forget that the note was changed"


def test_a_note_changed_while_the_import_was_still_running_stays(client, session, monkeypatch):
    """The first notes are there to be opened while the rest come in."""
    from tessellate.entry import dir_import

    linked = dir_import.link_imported

    def and_a_person(own, made, source):
        linked(own, made, source)
        ON_A_NOTE["favourite"](client, made[0].id)

    monkeypatch.setattr(dir_import, "link_imported", and_a_person)
    done = _send(client)
    assert _seen(client, done["report"])["kept"] == 1
    _undo(client, done["report"])
    assert len(_live(session)) == 1


# --- a page the import updated -----------------------------------------------------------


def _garden(client) -> tuple[int, dict]:
    note = _ok(client.post("/entries", json={"content": "# Garden\n\nPlant the beans.", "tags": ["spring"]}))["id"]
    folder = _folder(client)
    page = next(name for name in folder if name.endswith("Garden.md"))
    done = _send(client, folder | {page: folder[page].replace(b"the beans", b"the peas")}, source="memorymap")
    assert done["updated"] == 1
    return note, done


def test_a_tag_added_to_an_updated_page_stays(client, session):
    note, done = _garden(client)
    _ok(client.put(f"/entries/{note}", json={"tags": ["spring", "mine"]}))
    assert _seen(client, done["report"]) == {"undone": False, "notes": 0, "kept": 1, "names": ["Garden"]}
    gone = _undo(client, done["report"])
    session.expire_all()
    assert gone["kept"] == 1 and json.loads(session.get(Entry, note).tags) == ["spring", "mine"]


def test_bring_back_never_writes_over_words_typed_after_the_undo(client, session):
    note, done = _garden(client)
    _undo(client, done["report"])
    session.expire_all()
    assert "the beans" in session.get(Entry, note).content
    _ok(client.put(f"/entries/{note}", json={"content": "# Garden\n\nMy own new words."}))
    seen = _seen(client, done["report"])
    assert (seen["undone"], seen["kept"], seen["names"]) == (True, 1, ["Garden"])
    back = _redo(client, done["report"])
    session.expire_all()
    assert "My own new words" in session.get(Entry, note).content
    assert (back["updated"], back["kept"]) == (0, 1)


def test_an_undo_cut_off_after_the_old_words_went_back_counts_them_once(client, session, monkeypatch):
    note, done = _garden(client)
    from tessellate.api import import_undo

    monkeypatch.setattr(import_undo, "_drop_categories", lambda *_: (_ for _ in ()).throw(RuntimeError("the power went")))
    with pytest.raises(RuntimeError):
        client.post(f"/import/reports/{done['report']}/undo")
    monkeypatch.undo()
    gone = _undo(client, done["report"])
    assert gone["kept"] == 0 and [pair[0] for pair in gone["updated"]] == [note]
    back = _redo(client, done["report"])
    session.expire_all()
    assert back["updated"] == 1 and "the peas" in session.get(Entry, note).content


# --- every other kind ---------------------------------------------------------------------


def _notebook(client, session) -> dict:
    """A notebook with one of each kind, exported and emptied, then brought in."""
    return _send(client, _exported(client, session), source="memorymap")


ON_A_KIND = {
    "documents": (Document, lambda c, s, r: _ok(c.put(f"/documents/{r.id}/archive"))),
    "bookmarks": (Bookmark, lambda c, s, r: _ok(c.put(f"/bookmarks/{r.id}", json={"note": "read this"}))),
    "reminders": (Reminder, lambda c, s, r: _ok(c.put(f"/reminders/{r.id}", json={"due_at": "2032-01-01T09:00:00"}))),
}


@pytest.mark.parametrize("kind", ON_A_KIND)
def test_a_thing_of_any_kind_changed_since_stays_and_is_counted(client, session, kind):
    done = _notebook(client, session)
    model, act = ON_A_KIND[kind]
    row = session.query(model).one()
    act(client, session, row)
    assert _seen(client, done["report"])["kept"] == 1
    gone = _undo(client, done["report"])
    session.expire_all()
    assert gone["kept"] == 1 and session.query(model).filter_by(id=row.id, deleted_at=None).count() == 1
    assert _live(session) == []


def test_a_file_marked_or_a_category_dressed_since_stays(client, session):
    done = _send(client)
    file = session.query(MediaUpload).filter_by(original_name="other.csv").one()
    _ok(client.put(f"/media/{file.id}/mark", json={"flagged": True}))
    category = session.query(Category).filter_by(name="Trips").one()
    _ok(client.put(f"/categories/{category.id}/colour", json={"colour": "#aa3355"}))
    gone = _undo(client, done["report"])
    session.expire_all()
    assert gone["kept"] == 2
    assert [m.original_name for m in session.query(MediaUpload)] == ["other.csv"]
    assert session.query(Category).filter_by(name="Trips").count() == 1


def test_a_page_written_in_keeps_the_page_it_is_under(client, session):
    """Binning a document takes its sub-pages with it."""
    top = _ok(client.post("/documents", json={"title": "Top", "content": "top"}))["id"]
    _ok(client.post("/documents", json={"title": "Under", "content": "under", "parent_id": top}))
    folder = _folder(client)
    session.query(Document).delete()
    session.commit()
    done = _send(client, folder, source="memorymap")
    under = session.query(Document).filter_by(title="Under").one()
    assert under.parent_id == session.query(Document).filter_by(title="Top").one().id != top, "by its new number"
    _ok(client.put(f"/documents/{under.id}", json={"content": "under, and mine"}))
    gone = _undo(client, done["report"])
    session.expire_all()
    live = {d.title for d in session.query(Document).filter(Document.deleted_at.is_(None))}
    assert gone["kept"] == 1 and live == {"Top", "Under"}


def test_a_category_a_person_made_after_the_import_stays(client, session):
    """The filing makes categories after the import too, and Undo takes those: not one the person made."""
    done = _send(client)
    mine = _shelf(client)
    entry = session.get(Entry, done["ids"][0])
    manager.record_filing(session, entry, "My shelf")
    entry.filing_state = "auto"
    session.commit()
    _undo(client, done["report"])
    session.expire_all()
    assert session.get(Category, mine) is not None


# --- the check itself ----------------------------------------------------------------------


def test_every_table_that_holds_a_thing_of_a_kind_is_read_or_named_as_the_apps_own():
    """A new table pointing at a note is a new way to do something with it: it is added to the check or said not to count."""
    tables = {model.__tablename__: kind for kind, model in (touched.KINDS | touched.OTHERS).items()}
    unread = []
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            for key in column.foreign_keys:
                kind = tables.get(key.column.table.name)
                if kind is None or table.name in touched.THE_APPS_OWN or (table.name, column.name) in touched.OF_ITSELF:
                    continue
                if (table.name, column.name) not in {(part.table, part.column) for part in touched.PARTS.get(kind, ())}:
                    unread.append(f"{kind}: {table.name}.{column.name}")
    assert unread == []


def test_what_is_left_out_of_the_check_is_still_a_column():
    for table, columns in touched.LEFT_OUT.items():
        assert columns <= set(Base.metadata.tables[table].columns.keys()), table
    for kind, model in (touched.KINDS | touched.OTHERS).items():
        assert model.__tablename__ in Base.metadata.tables, kind


def test_a_report_with_no_marks_offers_no_undo(client):
    """One from before the marks cannot tell what was changed since, so it takes nothing back."""
    done = _send(client)
    folder = deps.get_config().data_dir
    report = import_report.load(folder, done["report"])
    del report["made"]["marks"]
    import_report.keep(folder, report)
    assert _seen(client, done["report"]) is None
    nothing_left = client.post(f"/import/reports/{done['report']}/undo")
    assert nothing_left.status_code == 404


def test_a_chat_a_recording_and_a_card_on_another_board_count(client, session):
    """Read straight off the check: the rows no screen of the import makes in a test."""
    note = manager.create_entry(session, "a note")
    board = manager.create_entry(session, "a board")
    chat = Conversation(title="t", messages="[]")
    recording = Recording(title="r", mime="audio/webm", filename="r.webm")
    session.add_all([chat, recording])
    session.commit()
    ids = {"notes": [note.id], "chats": [chat.id], "recordings": [recording.id]}
    marks = touched.marks(session, ids)
    assert touched.since(session, ids, marks) == {"notes": set(), "chats": set(), "recordings": set()}
    session.add(WhiteboardNode(board_id=board.id, entry_id=note.id, x=1, y=1))
    chat.pinned, recording.title = True, "mine"
    session.commit()
    assert touched.since(session, ids, marks) == {"notes": {note.id}, "chats": {chat.id}, "recordings": {recording.id}}


