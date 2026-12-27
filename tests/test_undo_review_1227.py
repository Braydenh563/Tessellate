"""What a second review of the import's Undo and the Bin's Restore all found (2026-12-27): each of these took back, or lost
sight of, something a person had done, or stopped half way."""

from __future__ import annotations

import pytest

from tessellate.api import import_undo, routes_bin
from tessellate.core.database import Bookmark, Category, Contact, Document, Entry, Goal, MediaUpload, Reminder
from tessellate.entry import import_report, manager
from tessellate.entry.bin import including_binned
from tests.test_bin_restore_all_10606 import full  # noqa: F401  # a fixture
from tests.test_import_touched_1227 import _notebook, _ok, _seen
from tests.test_import_undo_1227 import _live, _redo, _send, _undo


def _one(session, model):
    session.expire_all()
    with including_binned(session):
        return session.query(model).one()


def test_what_was_restored_by_hand_and_written_in_is_the_persons_after_bring_back(client, session):
    """Bring back took a row that was here already for one it had brought back, and the next Undo binned the edits."""
    report = _notebook(client, session)["report"]
    _undo(client, report)
    page, reminder, link = _one(session, Document).id, _one(session, Reminder).id, _one(session, Bookmark).id
    for kind, row_id in (("document", page), ("reminder", reminder), ("bookmark", link)):
        _ok(client.post(f"/bin/{kind}/{row_id}/restore"))
    _ok(client.put(f"/documents/{page}", json={"content": "My new work"}))
    _ok(client.put(f"/reminders/{reminder}", json={"text": "My own words"}))
    _ok(client.put(f"/bookmarks/{link}", json={"note": "read this"}))
    _redo(client, report)
    assert _seen(client, report)["kept"] == 3
    _undo(client, report)
    assert [_one(session, model).deleted_at for model in (Document, Reminder, Bookmark)] == [None] * 3


def test_a_note_restored_written_in_and_binned_again_is_the_persons_after_bring_back(client, session):
    """Bring back brings all of the import back, this one with the words the person left in it."""
    done = _send(client)
    note = done["ids"][0]
    _undo(client, done["report"])
    _ok(client.post(f"/entries/{note}/restore"))
    _ok(client.put(f"/entries/{note}", json={"content": "# One\n\nMy new work"}))
    _ok(client.delete(f"/entries/{note}"))
    _redo(client, done["report"])
    assert note in _live(session) and _seen(client, done["report"])["kept"] == 1
    _undo(client, done["report"])
    assert _live(session) == [note]


def test_a_category_a_persons_note_is_also_in_stays(client, session):
    done = _send(client)
    mine = _ok(client.post("/entries", json={"content": "my own note", "category": "Mine"}))["id"]
    _ok(client.put(f"/entries/{mine}/also-in", json={"categories": ["Trips"]}))
    _undo(client, done["report"])
    session.expire_all()
    assert session.query(Category).filter_by(name="Trips").count() == 1
    assert _ok(client.get(f"/entries/{mine}"))["also_in"] == ["Trips"]


@pytest.mark.parametrize("step", ["_take_media", "_drop_categories", "the save"])
def test_an_undo_that_fails_part_way_leaves_everything_and_the_next_one_forgets_nothing(client, session, monkeypatch, step):
    """The pages were binned by the first press and named by neither: Bring back left them in the Bin."""
    report = _notebook(client, session)["report"]

    def full_disk(*_):
        raise RuntimeError("the disk is full")

    with monkeypatch.context() as broken:
        if step == "the save":
            broken.setattr(import_undo, "_keep", full_disk)
        else:
            broken.setattr(import_undo, step, full_disk)
        with pytest.raises(RuntimeError):
            client.post(f"/import/reports/{report}/undo")
    here = _live(session)
    assert here and [_one(session, model).deleted_at for model in (Document, Reminder, Bookmark)] == [None] * 3
    gone = _undo(client, report)
    assert _live(session) == [] and [len(gone[kind]) for kind in ("documents", "reminders", "bookmarks")] == [1] * 3
    _redo(client, report)
    assert _live(session) == here and [_one(session, model).deleted_at for model in (Document, Reminder, Bookmark)] == [None] * 3


def test_an_undo_written_down_and_then_not_saved_is_done_by_the_next_press(client, session, monkeypatch):
    """The report is written just before the change is saved: the app closed between the two left it saying so for nothing."""
    from tessellate.core import one_change

    report = _notebook(client, session)["report"]
    here = _live(session)
    real = import_undo.whole

    @one_change.contextmanager
    def cut_off(own):
        with real(own):
            yield
            raise RuntimeError("the power went")

    with monkeypatch.context() as broken:
        broken.setattr(import_undo, "whole", cut_off)
        with pytest.raises(RuntimeError):
            client.post(f"/import/reports/{report}/undo")
    assert _live(session) == here
    _undo(client, report)
    assert _live(session) == []
    _redo(client, report)
    assert _live(session) == here and _one(session, Document).deleted_at is None


def test_an_undo_of_more_than_one_lot_takes_the_same_things(client, session, monkeypatch):
    monkeypatch.setattr(manager, "MOVE_AT_ONCE", 1)
    done = _send(client)
    _ok(client.put(f"/entries/{done['ids'][1]}", json={"tags": ["mine"]}))
    here = _live(session)
    gone = _undo(client, done["report"])
    assert gone["kept"] == 1 and _live(session) == [done["ids"][1]]
    _redo(client, done["report"])
    assert _live(session) == here


# --- Restore all ----------------------------------------------------------------------


def test_the_undo_of_restore_all_leaves_what_was_written_in_since(client, session, full):  # noqa: F811
    answer = _ok(client.post("/bin/restore-all"))
    goal, contact = answer["moved"]["rows"]["goal"][0], answer["moved"]["rows"]["contact"][0]
    _ok(client.put(f"/entries/{full['note']}", json={"content": "Zinnia bed, and what I wrote since"}))
    _ok(client.post(f"/goals/{goal}/items", json={"text": "Edge the lawn"}))
    _ok(client.patch(f"/contacts/{contact}", json={"description": "Rang on Monday"}))
    back = _ok(client.post("/bin/fill", json=answer["moved"]))
    session.expire_all()
    assert (back["kept"], back["count"]) == (3, 5)
    assert not session.get(Entry, full["note"]).is_deleted
    assert session.get(Goal, goal).deleted_at is None and session.get(Contact, contact).deleted_at is None
    again = _ok(client.post("/bin/restore-all", json=back["moved"]))
    assert again["count"] == 5 and again["left"] == 0


def test_a_kept_note_keeps_its_file_and_its_picture(client, session, full):  # noqa: F811
    answer = _ok(client.post("/bin/restore-all"))
    media = next(kept for kind, kept in answer["moved"]["files"] if kind == "media")
    name = session.get(MediaUpload, media).filename
    _ok(client.put(f"/entries/{full['live']}", json={"content": f"Seed orders ![](/media/{name})"}))
    back = _ok(client.post("/bin/fill", json=answer["moved"]))
    assert "media" not in [kind for kind, _ in back["moved"]["files"]]
    assert [row["id"] for row in _ok(client.get("/media"))] == [media]


def test_an_undo_with_no_word_of_how_things_were_left_still_fills_the_bin(client, full):  # noqa: F811
    moved = _ok(client.post("/bin/restore-all"))["moved"]
    del moved["marks"]
    assert _ok(client.post("/bin/fill", json=moved))["count"] == 8
    assert routes_bin.Lot().marks == {}


def test_an_undone_import_whose_bin_was_emptied_is_still_undone_with_nothing_to_bring_back(client, session):
    """The report took "nothing left in the Bin" for "all of it restored", and said the import stood."""
    done = _send(client)
    _undo(client, done["report"])
    for note in done["ids"]:
        _ok(client.delete(f"/entries/{note}/purge"))
    report = import_report.load(import_undo.deps.get_config().data_dir, done["report"])
    assert import_undo.is_undone(session, report)
    assert _seen(client, done["report"]) is None
