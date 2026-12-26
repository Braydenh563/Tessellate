"""What an independent review of the sync between two computers proved wrong (2026-12-22), each as it was found.

Two notebooks with a key each (`keyed`, `tests/test_sync_carries_1222.py`), over the fake home network link; the
folder's own are at the end. Times are stamped, never read off the clock.
"""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from tests.test_sync_bookmarks_1222 import edit as edit_link, save, titles
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_folder_sync_q34 import sync as by_folder, two  # noqa: F401
from tests.test_sync_private_moves_1222 import SECRET, board, lay, shut_away
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document, note, space
from tessellate.api import wb_items
from tessellate.core.board_model import WhiteboardNodeBase, WhiteboardSketchIn
from tessellate.core import crypto, vault
from tessellate.core.database import Attachment, Document, DocumentLink, Entry, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import (
    folder_sync, manager, manager_private, moving_things, private_space, service, sync_extras, sync_extras_apply, sync_here, sync_pull, sync_segments,
)

ITEMS = (WhiteboardNode, WhiteboardSketch, WhiteboardObject)


def draw(book: Notebook, on: Entry | None, words: str) -> None:
    """A stroke with words on it, as the whiteboard's own route makes and logs one."""
    data = json.dumps({"type": "text", "text": words, "x": 1, "y": 1, "points": [[0, 0], [9, 9]]})
    wb_items._add_sketch(book.session, WhiteboardSketchIn(board_id=on.id if on else None, data=data))  # noqa: SLF001
    book.session.commit()


def place(book: Notebook, on: Entry | None, entry: Entry) -> None:
    wb_items._add_node(book.session, WhiteboardNodeBase(board_id=on.id if on else None, entry_id=entry.id))  # noqa: SLF001
    book.session.commit()


def fill(book: Notebook, on: Entry, words: str) -> None:
    """A sketch, a text box and a card with a comment on it."""
    draw(book, on, words)
    card = note(book, f"card {words}", 1)
    book.session.add_all([
        WhiteboardObject(board_id=on.id, kind="text", data=json.dumps({"text": words})),
        WhiteboardNode(board_id=on.id, entry_id=card.id, comments=[{"id": "c1", "text": words, "replies": []}])])
    book.stamp(on, 3)


def there(book: Notebook) -> Entry:
    return next(e for e in book.notes() if e.is_board)


def loose(book: Notebook) -> int:
    """What lies on the default board."""
    return sum(len(list(book.session.scalars(select(m.id).where(m.board_id.is_(None))))) for m in ITEMS)


# --- 1: a board leaves with what is on it --------------------------------------------------------------------------


def test_a_board_shut_away_takes_its_drawings_cards_and_text_with_it(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    plan = board(a, "the plan", 2)
    fill(a, plan, "safe 4417km")
    sync(b)
    assert lay(b).count("4417km") >= 4
    keys.at(a)
    shut_away(a, plan, *(e for e in a.notes() if not e.is_board))
    assert sync(b)["error"] == ""
    assert loose(b) == 0 and "4417km" not in lay(b)
    assert not [e for e in b.notes() if e.is_board]
    keys.at(a)
    a.session.expire_all()
    assert a.session.scalars(select(WhiteboardSketch).where(WhiteboardSketch.board_id == plan.id)).one()


def test_a_board_picture_kept_here_of_a_note_that_left_goes_too(keyed):  # noqa: F811
    from tessellate.core import board_thumbs

    a, b, sync, keys = keyed
    secret = note(a, "safe 4417km", 1)
    place(a, board(a, "the plan", 2), secret)
    sync(b)
    folder = board_thumbs.thumb_dir(b.dir)
    folder.mkdir(parents=True, exist_ok=True)
    picture = folder / f"{there(b).id}-abc.png"
    picture.write_bytes(b"the note's words")
    keys.at(a)
    shut_away(a, secret)
    sync(b)
    assert "4417km" not in lay(b) and not picture.exists()


# --- 2: what this computer did to the item -------------------------------------------------------------------------


@pytest.mark.parametrize("logged", [True, False])
def test_a_drawing_made_here_on_their_board_is_sealed_with_it(keyed, logged):  # noqa: F811
    a, b, sync, keys = keyed
    plan = board(a, "the plan 4417km", 2)
    sync(b)
    keys.at(b)
    if logged:
        draw(b, there(b), "B's own 4417km")
    else:  # by a door that writes no line, or one whose line was thinned
        b.session.add(WhiteboardSketch(board_id=there(b).id, data=json.dumps({"text": "B's own 4417km"})))
        b.session.commit()
    keys.at(a)
    shut_away(a, plan)
    sync(b)
    keys.at(b)
    kept = there(b)
    assert kept.is_private and loose(b) == 0 and "4417km" not in lay(b)
    [stroke] = b.session.scalars(select(WhiteboardSketch).where(WhiteboardSketch.board_id == kept.id))
    assert "B's own 4417km" in stroke.data


def test_a_drawing_whose_line_was_thinned_still_counts(keyed):  # noqa: F811
    """The log's older lines lose their payload (`events.compact`) and keep their words: `drawing on board 3`."""
    a, b, sync, keys = keyed
    plan = board(a, "the plan", 2)
    sync(b)
    keys.at(b)
    draw(b, there(b), "B's own")
    for row in b.session.scalars(select(AuditLog).where(AuditLog.entity_type == "whiteboard_sketch")):
        row.payload = None
    b.session.commit()
    sync(a), sync(b)  # A has it too now, so the two copies are the same
    keys.at(a)
    shut_away(a, plan)
    sync(b)
    assert there(b).is_private


def test_a_note_placed_on_the_default_board_here_is_sealed_not_taken(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    secret = note(a, "safe 4417km", 1)
    sync(b)
    keys.at(b)
    place(b, None, b.notes()[0])
    keys.at(a)
    shut_away(a, secret)
    sync(b)
    [copy] = b.notes()
    assert copy.is_private and loose(b) == 1 and "4417km" not in lay(b)


def test_a_note_only_their_own_board_and_document_show_is_taken_back(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    secret = note(a, "safe 4417km", 1)
    place(a, board(a, "the plan", 2), secret)
    doc = document(a, "a paper", 3)
    a.session.add(DocumentLink(document_id=doc.id, entry_id=secret.id))
    a.session.commit()
    sync(b)
    keys.at(a)
    shut_away(a, secret)
    sync(b)
    assert [e.content for e in b.notes()] == ["the plan"] and "4417km" not in lay(b)


@pytest.mark.parametrize("done", ["comment", "words"])
def test_a_comment_or_an_edit_made_here_on_their_document_is_sealed_with_it(keyed, done):  # noqa: F811
    """The document's own save writes no line in the log for either, so the log alone never knew."""
    from tessellate.api.routes_documents import DocumentPatch, _save_document

    a, b, sync, keys = keyed
    doc = document(a, "a paper 4417km", 1)
    sync(b)
    keys.at(b)
    [mine] = b.session.scalars(select(Document))
    said = {"threads": [{"id": "c1", "quote": "", "text": "B's remark 4417km", "replies": []}]} if done == "comment" else {
        "content": "B's line 4417km"}
    _save_document(mine.id, DocumentPatch(**said), b.session)
    b.session.commit()
    keys.at(a)
    shut_away(a, doc)
    keys.own[b.dir], held = None, keys.own[b.dir]
    assert sync(b)["waiting"] == 1
    keys.own[b.dir] = held
    sync(b)
    keys.at(b)
    b.session.expire_all()
    [mine] = b.session.scalars(select(Document))
    assert mine.is_private and "4417km" not in lay(b)
    assert "4417km" in (mine.threads if done == "comment" else mine.content)


def test_a_reminder_or_a_saved_link_of_this_computers_own_keeps_the_note_sealed(keyed):  # noqa: F811
    from tests.test_sync_reminders_1222 import remind

    a, b, sync, keys = keyed
    one, other = note(a, "one 4417km", 1), note(a, "two 4417km", 2)
    remind(a, "came with it", entry_id=other.id)
    sync(b)
    keys.at(b)
    [first, _] = b.notes()
    mine = remind(b, "ring them", entry_id=first.id)
    keys.at(a)
    shut_away(a, one, other)
    sync(b)
    [kept] = b.notes()
    b.session.expire_all()
    assert kept.is_private and mine.entry_id == kept.id and "4417km" not in lay(b)


# --- 3: a later edit here that won a clash -------------------------------------------------------------------------


def test_an_edit_here_that_won_is_not_deleted_when_the_other_copy_goes(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    link = save(a, "https://example.org/x", title="One")
    sync(b)
    edit_link(a, "One", 5, title="A's title")
    edit_link(b, "One", 9, title="B's later title")
    assert sync(b)["conflicts"] == 1
    keys.at(a)
    space(a, "Vault", is_private=True)
    moving_things.to_space(a.session, "vault", "bookmark", [link.id])
    a.session.commit()
    assert sync(b)["conflicts"] == 1
    assert titles(b) == ["B's later title"]


# --- 4: which came last is what each computer knew, not what its clock said ----------------------------------------


def _toggled_ahead(book: Notebook, row: object) -> None:
    """Made private and back on a clock hours ahead."""
    for private in (True, False):
        private_space.switch(book.session, row, private)
    book.session.flush()
    for line in book.session.scalars(select(AuditLog).where(AuditLog.detail.startswith("private="))):
        line.created_at += timedelta(hours=9)
    book.session.commit()


@pytest.mark.parametrize("how", ["space", "switch"])
def test_a_clock_hours_ahead_never_keeps_a_copy_readable(keyed, how):  # noqa: F811
    a, b, sync, keys = keyed
    rows = note(a, "safe 4417km", 1), document(a, "paper 4417km", 2), board(a, "plan 4417km", 3)
    sync(b)
    keys.at(b)
    for row in [*b.notes(), *b.session.scalars(select(Document))]:
        _toggled_ahead(b, row)
    keys.at(a)
    if how == "space":
        shut_away(a, *rows)
    else:
        for row in rows:
            private_space.switch(a.session, row, True)
        a.session.commit()
        manager_private.scrub_private_leftovers(a.session)  # as the route does
    sync(b)
    assert "4417km" not in lay(b)
    for _ in range(2):
        sync(a), sync(b)
    assert "4417km" not in lay(a) + lay(b)


def test_opened_there_after_it_was_known_to_be_private_is_open_on_both(keyed):  # noqa: F811
    """On a clock hours behind: the times say it was opened before it was made private."""
    a, b, sync, keys = keyed
    first = note(a, "not so secret", 1)
    sync(b)
    keys.at(a)
    service.set_privacy(a.session, first, True)
    sync(b)
    keys.at(b)
    [copy] = b.notes()
    assert copy.is_private
    service.set_privacy(b.session, copy, False)
    last = b.session.scalars(select(AuditLog).where(AuditLog.detail == "private=False")).one()
    last.created_at -= timedelta(hours=9)
    b.session.commit()
    sync(b), sync(a)
    assert [e.content for e in a.notes()] == [e.content for e in b.notes()] == ["not so secret"]


def test_shut_away_again_it_is_sealed_again(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    from tessellate.entry import moving

    rows = note(a, "safe 4417km", 1), document(a, "paper 4417km", 2), board(a, "plan 4417km", 3)
    sync(b)
    keys.at(b)
    for entry in b.notes():
        manager.log_action(b.session, "edited", "entry", entry.id, "looked over")
    manager.log_action(b.session, "edited", "document", b.session.scalars(select(Document)).one().id, "typed")
    b.session.commit()
    keys.at(a)
    shut_away(a, *rows)
    sync(b)
    keys.at(b)
    b.session.expire_all()
    for row in [*b.notes(), *b.session.scalars(select(Document))]:
        private_space.switch(b.session, row, False)
    b.session.commit()
    sync(b)
    assert lay(b).count("4417km") >= 3, "opened here on purpose, knowing it was shut away there"
    keys.at(a)
    a.session.expire_all()
    ids = [r.id for r in rows if isinstance(r, Entry)]
    moving.to_space(a.session, "default", ids)
    private_space.after_leaving(a.session, ids, keep_private=False)
    moving_things.to_space(a.session, "default", "document", [rows[1].id], keep_private=False)
    a.session.commit()
    shut_away(a, *rows)
    sync(b)
    assert "4417km" not in lay(b)


# --- 5: the folder, where the computer that shut it away is not the one that wrote it --------------------------------


@pytest.fixture()
def shared_by_folder(two):  # noqa: F811
    """A's note, document and board, on both. Each computer has a vault of its own; `at` opens one, or neither."""
    a, b, folder = two
    keys = {book.dir: crypto.new_dek() for book in (a, b)}

    def at(book: Notebook | None) -> None:
        vault.close()
        if book is not None:
            vault.set_key(keys[book.dir])

    def run(book: Notebook, unlocked: bool = True) -> dict:
        at(book if unlocked else None)
        return by_folder(book, folder)

    note(a, SECRET, 1)
    document(a, SECRET, 2)
    board(a, SECRET, 3)
    for book in (a, b, a):
        run(book)
    return a, b, run, at


def _things(book: Notebook) -> list:
    book.session.expire_all()
    return [*book.notes(), *book.session.scalars(select(Document))]


@pytest.mark.parametrize("unlocked", [True, False])
def test_what_the_other_computer_shut_away_is_sealed_where_it_was_written(shared_by_folder, unlocked):
    a, b, run, at = shared_by_folder
    at(b)
    shut_away(b, *_things(b))
    run(b)
    done = run(a, unlocked)
    assert done["error"] == "" and len(_things(a)) == 3, "never deleted: it was written here"
    if not unlocked:
        assert not any(row.is_private for row in _things(a))
        assert done["waiting"] == 3
        run(a, unlocked)
        said = [r for r in a.session.scalars(select(AuditLog)) if r.detail == sync_here.WITHHELD_KEPT]
        assert len(said) == 3, "said of each one, once"
        done = run(a)
    assert done["error"] == "" and done["waiting"] == 0
    assert all(row.is_private for row in _things(a))
    assert SECRET not in lay(a)
    assert run(a)["waiting"] == run(b)["waiting"] == 0
    assert SECRET not in lay(b)


def test_what_was_written_on_a_computer_that_shut_it_away_leaves_the_others(shared_by_folder):
    a, b, run, at = shared_by_folder
    at(a)
    shut_away(a, *_things(a))
    run(a)
    assert run(b, unlocked=False)["error"] == ""
    assert _things(b) == [] and SECRET not in lay(b)


def test_a_private_note_moved_on_into_a_private_space_leaves_the_other_computer(keyed):  # noqa: F811
    """Private already, it was held on both under each one's own key; the move into the space switched nothing."""
    a, b, sync_now, keys = keyed
    held = note(a, SECRET, 1)
    service.set_privacy(a.session, held, True)
    sync_now(b)
    assert [e.is_private for e in b.notes()] == [True]
    keys.at(a)
    shut_away(a, held)
    done = sync_now(b)
    assert done["error"] == "" and all(e.is_private for e in b.notes())
    assert SECRET not in lay(b)
    assert sync_now(a)["error"] == "" and SECRET not in lay(a)


def test_opened_where_it_was_written_it_stays_open_there_and_is_not_sealed_again(shared_by_folder):
    a, b, run, at = shared_by_folder
    at(b)
    shut_away(b, *b.notes())
    run(b)
    run(a)
    row = next(e for e in a.notes() if not e.is_board)
    assert row.is_private
    service.set_privacy(a.session, row, False)
    run(a)
    a.session.expire_all()
    assert not row.is_private


# --- the second review (2026-12-23) ---------------------------------------------


def _full_once(book: Notebook, monkeypatch, when) -> None:  # noqa: ANN001
    """The disk is full for the one commit `when` picks."""
    real, state = book.session.commit, {"due": True}

    def commit() -> None:
        if state["due"] and when():
            state["due"] = False
            raise OperationalError("COMMIT", {}, Exception("database or disk is full"))
        real()

    monkeypatch.setattr(book.session, "commit", commit)


def test_what_a_full_disk_refused_comes_at_the_next_sync(keyed, monkeypatch):  # noqa: F811
    a, b, sync, keys = keyed
    doc = document(a, "first", 2)
    _full_once(b, monkeypatch, lambda: any(isinstance(o, Document) for o in b.session.identity_map.values()))
    assert sync(b)["error"]
    assert sync(b)["error"] == "" and [d.title for d in b.session.query(Document)] == ["first"]
    doc.content, doc.updated_at = "later words", _at(5)
    a.session.commit()
    b.session.expunge_all()
    _full_once(b, monkeypatch, lambda: any(isinstance(o, Document) and o.content == "later words" for o in b.session.identity_map.values()))
    assert sync(b)["error"]
    sync(b)
    b.session.expire_all()
    assert [d.content for d in b.session.query(Document)] == ["later words"]


def test_a_copy_that_could_not_be_taken_back_is_at_the_next_sync(keyed, monkeypatch):  # noqa: F811
    a, b, sync, keys = keyed
    doc = document(a, SECRET, 2)
    sync(b)
    shut_away(a, doc)
    _full_once(b, monkeypatch, lambda: not b.session.query(Document).count())
    assert sync(b)["error"]
    sync(b)
    assert "4417km" not in lay(b)


@pytest.mark.parametrize("closes", [False, True])
def test_a_notebook_that_locks_half_way_takes_the_note_after_the_unlock(keyed, monkeypatch, closes):  # noqa: F811
    a, b, sync, keys = keyed
    first = note(a, SECRET, 1)
    if not closes:
        service.set_privacy(a.session, first, True)
        a.stamp(first, 1)
    sync(b)
    keys.at(b)
    manager.log_action(b.session, "edited", "entry", b.notes()[0].id, "looked over")
    b.session.commit()
    keys.at(a)
    if closes:
        shut_away(a, first)
        name, module = "close", sync_here
    else:
        manager.update_entry(a.session, first, content=f"{SECRET}, later")
        a.stamp(first, 5)
        name, module = "fill", sync_segments._Match  # noqa: SLF001
    real = getattr(module, name)

    def locks(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        done = real(*args, **kwargs)
        vault.close()
        return done

    monkeypatch.setattr(module, name, locks)
    done = sync(b)
    assert done["error"] == "" and done["waiting"] == 1
    monkeypatch.setattr(module, name, real)
    assert sync(b)["waiting"] == 0
    keys.at(b)
    b.session.expire_all()
    [copy] = b.notes()
    assert copy.is_private and manager.readable_content(copy) == (SECRET if closes else f"{SECRET}, later")


def test_one_bad_line_in_the_list_of_documents_stops_only_itself(keyed, monkeypatch):  # noqa: F811
    a, b, sync, keys = keyed
    document(a, "words", 1)
    real = sync_extras.manifest

    def bad(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        out = real(*args, **kwargs)
        out["items"].append({"kind": "document", "sid": "bad sid:1", "hash": "x"})
        return {**out, "digest": sync_extras.digest(out["items"])}

    monkeypatch.setattr(sync_extras, "manifest", bad)
    assert sync(b)["error"] == sync_pull.LEFT_OUT
    assert [d.title for d in b.session.query(Document)] == ["words"]


# --- the third review (2026-12-23) ---------------------------------------------


def _by_kind(book: Notebook, kind: str, words: str) -> object:
    return {"document": document, "board": board, "note": note}[kind](book, words, 1)


def _copy(book: Notebook, kind: str) -> object:
    return book.session.scalars(select(Document)).one() if kind == "document" else book.notes()[0]


def _turn(book: Notebook, keys, row: object, private: bool) -> None:  # noqa: ANN001
    keys.at(book)
    book.session.expire_all()
    private_space.switch(book.session, row, private)
    book.session.commit()


@pytest.mark.parametrize("pinned", [False, True])
def test_a_lock_before_the_switch_seals_the_copy_at_the_next_sync(keyed, monkeypatch, pinned):  # noqa: F811
    a, b, sync, keys = keyed
    own = note(a, SECRET, 1)
    sync(b)
    keys.at(a)
    service.set_privacy(a.session, own, True)
    own.pinned = pinned
    a.stamp(own, 9)
    real = sync_segments._Match.fill  # noqa: SLF001

    def locks(self, session):  # noqa: ANN001, ANN202
        real(self, session)
        vault.close()

    monkeypatch.setattr(sync_segments._Match, "fill", locks)  # noqa: SLF001
    done = sync(b)
    assert (done["applied"], done["waiting"], done["error"]) == (0, 1, "")
    b.session.expire_all()
    assert not _copy(b, "note").is_private  # never marked private over words in the clear
    monkeypatch.setattr(sync_segments._Match, "fill", real)  # noqa: SLF001
    assert sync(b)["waiting"] == 0
    b.session.expire_all()
    assert _copy(b, "note").is_private and "4417km" not in lay(b)


@pytest.mark.parametrize("kind", ["document", "board", "note"])
@pytest.mark.parametrize("first", ["here", "there"])
def test_a_copy_closed_by_its_own_person_opens_only_for_one_who_saw_that(keyed, kind, first):  # noqa: F811
    """Whichever side pulls first: opened without having seen the other's closing, both are private again; opened after
    that closing sealed it, both are open."""
    a, b, sync, keys = keyed
    own = _by_kind(a, kind, SECRET)
    sync(b)
    copy = _copy(b, kind)
    _turn(a, keys, own, True)
    _turn(b, keys, copy, True)
    for book in (b, a) if first == "here" else (a, b):
        sync(book)
    _turn(a, keys, own, False)
    for _ in range(2):
        sync(b)
        sync(a)
    a.session.expire_all(), b.session.expire_all()
    assert (own.is_private, copy.is_private) == (True, True)
    _turn(a, keys, own, False)
    for _ in range(2):
        sync(b)
        sync(a)
    a.session.expire_all(), b.session.expire_all()
    assert (own.is_private, copy.is_private) == (False, False)


def test_the_folder_never_shows_a_comment_on_a_private_notes_card(two):  # noqa: F811
    a, _, _ = two
    vault.set_key(crypto.new_dek())
    try:
        shown, card = board(a, "plan", 1), note(a, "card", 1)
        a.session.add(WhiteboardNode(board_id=shown.id, entry_id=card.id, comments=[{"id": "c1", "text": SECRET, "replies": []}]))
        a.session.commit()
        service.set_privacy(a.session, card, True)
        a.session.commit()
        a.session.expire_all()
        listed, found = folder_sync.extras(a.session, a.dir, "a" * 12)
        assert found["board"] and "4417km" not in json.dumps([listed, found])
    finally:
        vault.close()


def test_a_private_note_says_where_it_came_from_only_sealed(keyed):  # noqa: F811
    """`export_segment` with the key held, as the folder run and a second window have it."""
    a, b, sync, keys = keyed
    own = note(a, SECRET, 1)
    own.source_url, own.source_title = "https://example.org/locker", "The locker page"
    a.session.commit()
    service.set_privacy(a.session, own, True)
    a.session.commit()
    a.session.expire_all()
    assert "ocker" not in json.dumps(sync_segments.export_segment(a.session, "a" * 12, 0, "b" * 12, 3))
    sync(b)
    keys.at(b)
    b.session.expire_all()
    copy = _copy(b, "note")
    assert (copy.source_url, copy.source_title) == ("https://example.org/locker", "The locker page")
    assert "ocker" not in lay(b)


@pytest.mark.parametrize("error", [OperationalError("DELETE", {}, Exception("disk is full")), private_space.VaultLocked("locked")])
def test_a_file_whose_removal_failed_is_removed_at_the_next_sync(keyed, monkeypatch, error):  # noqa: F811
    a, b, sync, keys = keyed
    own = note(a, "with a file", 1)
    (a.dir / "uploads").mkdir(exist_ok=True)
    (a.dir / "uploads" / "x.txt").write_text("words")
    a.session.add(Attachment(entry_id=own.id, filename="x.txt", stored_name="x.txt", mime="text/plain", size=5))
    a.session.commit()
    sync(b), sync(a)
    b.session.delete(b.session.scalars(select(Attachment)).one())
    b.session.commit()
    real = sync_extras_apply.Apply.remove_file

    def fails(self, sid):  # noqa: ANN001, ANN202
        real(self, sid)
        raise error

    monkeypatch.setattr(sync_extras_apply.Apply, "remove_file", fails)
    sync(a)
    a.session.expire_all()
    assert list(a.session.scalars(select(Attachment)))
    monkeypatch.setattr(sync_extras_apply.Apply, "remove_file", real)
    sync(a)
    a.session.expire_all()
    assert not list(a.session.scalars(select(Attachment)))
