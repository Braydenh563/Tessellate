"""What moves into a private space after it was shared (LEDGER L-general-3380), and a private document or board that a
later edit elsewhere must not open (L-general-3381).

Two notebooks with a key each, as `test_sync_carries_1222.py` sets them up, over the home network and through a folder.
"""

from __future__ import annotations

import re

import pytest
from sqlalchemy import text

from tests.test_folder_sync_q34 import settle, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document, note, space
from tessellate.core import crypto, vault
from tessellate.core.database import Document, DocumentRevision, Entry, EntryRevision, Space
from tessellate.entry import manager, manager_private, moving, moving_things, private_space, service

#: Letters no hex digest holds: a bare "4417" turned up by chance inside a card's digest (CI, 2026-12-26).
SECRET = "the locker code is 4417km"


def lay(book: Notebook) -> str:
    """Every row of every table a shared thing's words can be in, as the file holds it."""
    book.session.commit()
    tables = [n for (n,) in book.session.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND sql NOT LIKE '%VIRTUAL%'"))]
    said = "\n".join(str(tuple(row)) for name in tables for row in book.session.execute(text(f'SELECT * FROM "{name}"')))  # noqa: S608
    return re.sub(r"(:\d\d)\.\d+", r"\1", said)  # the parts of a second can be any digits, a test's own too


def shut_away(book: Notebook, *rows: object) -> str:
    """The rows moved into a private space made for them, as the space menu does."""
    where = "vault"
    if book.session.get(Space, where) is None:
        space(book, "Vault", is_private=True)
    for row in rows:
        if isinstance(row, Entry):
            moving.to_space(book.session, where, [row.id])
        else:
            moving_things.to_space(book.session, where, "document", [row.id])
    book.session.commit()
    manager_private.scrub_private_leftovers(book.session)  # as the route does
    return where


def board(book: Notebook, name: str, minute: int) -> Entry:
    row = manager.create_entry(book.session, name, "Ideas")
    row.is_board = True
    return book.stamp(row, minute)


@pytest.fixture()
def shared(keyed):  # noqa: F811
    """A note, a document and a board of A's, all three on B."""
    a, b, sync, keys = keyed
    rows = note(a, SECRET, 1), document(a, SECRET, 2), board(a, SECRET, 3)
    sync(b)
    keys.at(b)
    assert lay(b).count(SECRET) >= 3
    keys.at(a)
    return a, b, sync, keys, rows


def test_what_moves_into_a_private_space_leaves_the_other_computer(shared):
    a, b, sync, keys, rows = shared
    shut_away(a, *rows)
    done = sync(b)
    assert done["error"] == "" and done["waiting"] == 0
    assert "4417km" not in lay(b) and "Vault" not in lay(b)
    assert b.notes() == [] and b.session.query(Document).count() == 0
    assert sync(b)["applied"] == 0


def test_a_copy_changed_there_is_sealed_there_not_left_readable(shared):
    a, b, sync, keys, rows = shared
    keys.at(b)
    for entry in b.notes():
        manager.log_action(b.session, "edited", "entry", entry.id, "looked over")
    [doc] = b.session.query(Document)
    doc.content = f"{SECRET}, and B's line"
    manager.log_action(b.session, "edited", "document", doc.id, "typed")
    b.session.commit()
    keys.at(a)
    shut_away(a, *rows)
    sync(b)
    assert "4417km" not in lay(b) and len(b.notes()) == 2
    assert all(e.is_private for e in b.notes())
    b.session.expire_all()
    [doc] = b.session.query(Document)
    assert doc.is_private and doc.content.endswith("B's line")


def test_a_locked_notebook_takes_it_when_it_is_opened(shared):
    a, b, sync, keys, rows = shared
    keys.at(b)
    for entry in b.notes():
        manager.log_action(b.session, "edited", "entry", entry.id, "looked over")
    b.session.commit()
    keys.at(a)
    shut_away(a, *rows)
    keys.own[b.dir], held = None, keys.own[b.dir]
    done = sync(b)
    assert done["waiting"] == 2
    keys.own[b.dir] = held
    assert sync(b)["waiting"] == 0
    assert "4417km" not in lay(b)


def test_one_of_the_other_computers_own_is_sealed_where_it_was_written(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    keys.at(b)
    note(b, SECRET, 1), document(b, SECRET, 2), board(b, SECRET, 3)
    sync(a)
    sync(b)
    keys.at(a)
    shut_away(a, *a.notes(), *a.session.query(Document))
    sync(b)
    assert "4417km" not in lay(b) and len(b.notes()) == 2
    for _ in range(2):
        sync(a)
        sync(b)
    assert "4417km" not in lay(a) + lay(b)
    keys.at(b)
    assert {manager.readable_content(e) for e in b.notes()} == {SECRET}
    b.session.expire_all()
    assert [d.title for d in b.session.query(Document)] == [SECRET]


def test_a_note_opened_there_later_on_purpose_stays_open(shared):
    a, b, sync, keys, (first, *_) = shared
    keys.at(b)
    manager.log_action(b.session, "edited", "entry", next(e for e in b.notes() if not e.is_board).id, "looked over")
    b.session.commit()
    keys.at(a)
    shut_away(a, first)
    sync(b)
    # On purpose is after this computer heard of it: one opened before that, on a clock ahead, said nothing of it.
    keys.at(b)
    copy = next(e for e in b.notes() if not e.is_board)
    assert copy.is_private
    service.set_privacy(b.session, copy, False)
    sync(b)
    copy = next(e for e in b.notes() if not e.is_board)
    assert not copy.is_private
    sync(a)
    a.session.expire_all()
    assert first.is_private, "in a private space on this computer it stays shut whatever the other one did"


def test_what_is_in_a_private_space_here_is_never_opened_by_a_switch_there(shared):
    a, b, sync, keys, rows = shared
    keys.at(b)
    for entry in b.notes():
        service.set_privacy(b.session, entry, True)
    keys.at(a)
    shut_away(a, *rows)
    keys.at(b)
    for entry in b.notes():
        service.set_privacy(b.session, entry, False)
        manager.update_entry(b.session, entry, content=f"{SECRET} again")
        b.stamp(entry, 50)
    sync(a)
    assert "4417km" not in lay(a)


def test_moved_out_again_it_is_readable_on_both(shared):
    a, b, sync, keys, rows = shared
    keys.at(b)
    for entry in b.notes():
        manager.log_action(b.session, "edited", "entry", entry.id, "looked over")
    [doc] = b.session.query(Document)
    manager.log_action(b.session, "edited", "document", doc.id, "typed")
    b.session.commit()
    keys.at(a)
    where = shut_away(a, *rows)
    sync(b)
    keys.at(a)
    entries = [r for r in rows if isinstance(r, Entry)]
    moving.to_space(a.session, "default", [e.id for e in entries])
    private_space.after_leaving(a.session, [e.id for e in entries], keep_private=False)
    moving_things.to_space(a.session, "default", "document", [rows[1].id], keep_private=False)
    a.session.commit()
    assert not a.session.get(Document, rows[1].id).is_private and where
    sync(b)
    keys.at(b)
    b.session.expire_all()
    assert [e.content for e in b.notes()] == [SECRET, SECRET]
    assert [d.title for d in b.session.query(Document)] == [SECRET]
    assert sync(b)["applied"] == 0


def test_an_older_version_gets_the_note_sealed_with_none_of_its_words(shared, monkeypatch):
    a, b, sync, keys, (first, *_) = shared
    from tessellate.entry import sync_segments

    since = sync_segments.export_segment(a.session, a.device, 0, b.device)["upto"]
    shut_away(a, first)
    note(a, "never left this computer", 5, "default")
    shut_away(a, a.notes()[-1])
    vault.close()
    a.session.expire_all()
    [told] = sync_segments.export_segment(a.session, a.device, since, b.device, 1)["notes"]
    assert told["is_private"] and told["content"] == "" and told["privacy_at"] and "withheld" not in told
    assert told["updated_at"].startswith("1970") and told["space"] == "default" and told["tags"] == []
    keys.at(a)
    copy = next(e for e in b.notes() if not e.is_board)
    keys.at(b)
    sync_segments.apply_segment(b.session, b.device, {**(s := {"format": 1, "carries": 2, "device": a.device, "upto": 9, "notes": [told]}),
                                                      "digest": sync_segments.digest(s["notes"])})
    b.session.expire_all()
    assert copy.is_private and manager.readable_content(copy) == SECRET


def test_through_a_folder_the_copy_goes_too(two):  # noqa: F811
    a, b, folder = two
    rows = note(a, SECRET, 1), document(a, SECRET, 2), board(a, SECRET, 3)
    settle(a, b, folder)
    assert lay(b).count(SECRET) >= 3
    vault.set_key(crypto.new_dek())
    shut_away(a, *rows)
    vault.close()
    settle(a, b, folder)
    assert "4417km" not in lay(b)
    files = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())
    assert b"Vault" not in files


# --- a private document or board elsewhere (L-general-3381) --------------------


@pytest.mark.parametrize("later", ["there", "here"])
def test_an_edit_elsewhere_never_opens_a_private_document_or_board(shared, later):
    a, b, sync, keys, (_, doc, drawn) = shared
    sync(a)
    keys.at(b)
    [mine] = b.session.query(Document)
    mine_board = next(e for e in b.notes() if e.is_board)
    private_space.switch(b.session, mine, True)
    private_space.switch(b.session, mine_board, True)
    b.session.commit()
    keys.at(a)
    minute = 50 if later == "there" else 0
    doc.content = "A's later words, 4417km"
    drawn.content = "A's later board, 4417km"
    a.session.commit()
    a.stamp(drawn, minute)
    doc.updated_at = _at(minute)
    a.session.commit()
    sync(b)
    assert "A's later" not in lay(b)
    b.session.expire_all()
    assert mine.is_private and mine_board.is_private
    keys.at(b)
    words = [mine.content] + [r.content for r in b.session.query(DocumentRevision)]
    assert "A's later words, 4417km" in words and "words" in words
    sync(a)
    assert "A's later" not in lay(a), "made private later than it was readable: sealed on both"
    assert b.session.query(EntryRevision).filter(EntryRevision.content.contains("4417km")).count() == 0


def test_what_was_private_already_tells_nothing_more_once_in_a_private_space(keyed):  # noqa: F811
    """Private of its own, it is not the space that sealed it: from then on its words stay home like the others'."""
    a, b, sync, keys = keyed
    rows = note(a, SECRET, 1), document(a, SECRET, 2), board(a, SECRET, 3)
    for row in rows:
        private_space.switch(a.session, row, True)
    a.session.commit()
    sync(b)
    assert len(b.notes()) == 2 and b.session.query(Document).count() == 1
    shut_away(a, *rows)
    other = note(a, "made private, then moved in", 5)
    private_space.switch(a.session, other, True)
    a.session.commit()
    shut_away(a, other)
    for row in rows:
        row.content = crypto.encrypt(vault.key(), "written in the vault")
        manager.log_action(a.session, "edited", "document" if isinstance(row, Document) else "entry", row.id, "typed")
    a.session.commit()
    done = sync(b)
    assert done["error"] == "" and done["waiting"] == 0
    keys.at(b)
    b.session.expire_all()
    assert {manager.readable_content(e) for e in b.notes()} == {SECRET} and len(b.notes()) == 2
    [copy] = b.session.query(Document)
    assert copy.is_private and "vault" not in copy.content
