"""A bulk update or delete counts as a write (`core/database.writes`), so nothing answers from the rows it removed:
`delete(Entry)` flushes no object, and the readers keyed on the count kept the notes after Delete everything."""

from __future__ import annotations

from sqlalchemy import delete, update

from tessellate.ai import personal
from tessellate.api import chat_loaders
from tessellate.core import deps, read_counts, text_memo
from tessellate.core.database import Entry, writes
from tests.test_erase_everything_991 import PASSWORD, here  # noqa: F401  # a fixture


def _said(session) -> list[list[str]]:
    return [[n["content"] for n in read(session)] for read in (personal.notes_of, chat_loaders._notes)]


def _two(session) -> tuple[int, int]:
    rows = [Entry(content="My birthday is 3 December"), Entry(content="Milk")]
    session.add_all(rows)
    session.commit()
    return rows[0].id, rows[1].id


def test_a_note_deleted_in_bulk_leaves_the_readers_at_once(session):
    birthday, _ = _two(session)
    assert all("My birthday is 3 December" in said for said in _said(session))
    session.execute(delete(Entry).where(Entry.id == birthday))
    session.commit()
    assert _said(session) == [["Milk"], ["Milk"]]


def test_a_note_changed_in_bulk_is_read_again(session):
    _, milk = _two(session)
    _said(session)
    session.query(Entry).filter(Entry.id == milk).update({"content": "Bread"})
    session.commit()
    assert all("Bread" in said and "Milk" not in said for said in _said(session))


def test_a_bulk_write_counts_again_at_its_commit(session):
    birthday, _ = _two(session)
    session.execute(update(Entry).where(Entry.id == birthday).values(content="Eggs"))
    before = writes(Entry)
    session.commit()
    assert writes(Entry) == before + 1


def test_a_count_of_reads_is_no_write(session, app_state):
    birthday, _ = _two(session)
    before = writes(Entry)
    read_counts.bump([birthday])
    read_counts.settle()
    assert writes(Entry) == before


def test_delete_everything_forgets_what_was_read(here, session):  # noqa: F811
    _two(session)
    _said(session)
    left = {"kept": "My birthday is 3 December"}
    text_memo.register(left.clear)
    assert here.post("/notebook/erase", json={"word": "DELETE", "password": PASSWORD}).json()["erased"]
    session.expire_all()
    assert left == {} and _said(session) == [[], []]


def test_a_restored_notebook_is_not_answered_from_the_one_it_replaced(session, app_state):
    _two(session)
    _said(session)
    left = {"kept": "My birthday is 3 December"}
    text_memo.register(left.clear)
    deps.reload_db()
    assert left == {}
