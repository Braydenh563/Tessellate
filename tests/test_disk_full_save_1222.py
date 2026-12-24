"""A save is never answered "saved" when the disk was full (w-soak-1222).

On a full disk SQLite ends the whole transaction by itself. The search index
swallows its own failures, so it swallowed that one too, and the commit that
followed closed a transaction with nothing in it: an edit was answered as
saved and the old text was still there.
"""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import event, select, text

from tessellate.core import deps, diskspace
from tessellate.core.database import Entry

WORDS = " ".join(f"longline{n}" for n in range(1500))


@pytest.fixture()
def room(client):
    """`room(n)` leaves the notebook `n` more pages of disk; `room(None)` all of it."""
    allowed = {"pages": None}
    client._transport.raise_server_exceptions = False
    engine = deps.get_db().engine

    def limit(raw, _record, _proxy) -> None:
        pages = allowed["pages"]
        now = raw.execute("PRAGMA page_count").fetchone()[0]
        raw.execute(f"PRAGMA max_page_count={now + pages if pages is not None else 1073741823}")

    event.listen(engine, "checkout", limit)
    yield lambda pages: allowed.update(pages=pages)
    allowed["pages"] = None
    event.remove(engine, "checkout", limit)


def test_an_edit_on_a_full_disk_is_refused_or_kept(client, room):
    ids = [client.post("/entries", json={"content": f"first words {n}"}).json()["id"] for n in range(14)]
    said = []
    for pages, entry_id in enumerate(ids):
        room(pages)
        reply = client.put(f"/entries/{entry_id}", json={"content": f"{pages} {WORDS}"})
        room(None)
        kept = client.get(f"/entries/{entry_id}").json()["content"]
        said.append(reply.status_code)
        assert (reply.status_code, kept) in ((200, f"{pages} {WORDS}"), (507, f"first words {pages}")), pages
    assert 507 in said


def test_a_new_note_on_a_full_disk_says_the_disk_is_full(client, room):
    said = set()
    for pages in range(12):
        room(pages)
        reply = client.post("/entries", json={"content": f"{pages} {WORDS}"})
        said.add(reply.status_code)
        room(None)
    assert said <= {201, 507}
    assert 507 in said


def test_a_transaction_sqlite_ended_itself_does_not_commit(session):
    """The guard on its own: whoever swallowed the error, the commit is refused."""
    engine = deps.get_db().engine
    with engine.connect() as connection:
        connection.execute(text("CREATE TABLE soak_rows (words TEXT)"))
        connection.commit()
        connection.execute(text("INSERT INTO soak_rows VALUES ('kept in the same save')"))
        raw = connection.connection.driver_connection
        now = raw.execute("PRAGMA page_count").fetchone()[0]
        raw.execute(f"PRAGMA max_page_count={now}")
        with pytest.raises(Exception, match="full"):
            connection.execute(text("INSERT INTO soak_rows VALUES (:w)"), {"w": "x" * 400_000})
        assert not raw.in_transaction, "this SQLite kept the transaction: the case is not the one under test"
        connection.execute(text("INSERT INTO soak_rows VALUES ('written after')"))
        with pytest.raises(Exception, match="full") as refused:
            connection.commit()
        assert diskspace.out_of_space(refused.value)
        connection.rollback()
        raw.execute("PRAGMA max_page_count=1073741823")
        connection.execute(text("INSERT INTO soak_rows VALUES ('the next save')"))
        connection.commit()
        assert connection.execute(text("SELECT words FROM soak_rows")).scalars().all() == ["the next save"]


def test_an_index_write_that_fails_half_way_leaves_the_other_notes_in(client):
    """Its removal ran, the row beside it did not: the retry must not remove it twice."""
    ids = [client.post("/entries", json={"content": f"soakword0{n} a line the owner wrote"}).json()["id"] for n in range(6)]
    engine = deps.get_db().engine
    left = {"fail": 1}

    def refuse(_conn, _cursor, statement, params, _context, _many) -> None:
        if left["fail"] and statement.startswith("DELETE FROM search_docs") and len(params) > 5:
            left["fail"] -= 1
            raise sqlite3.OperationalError("database or disk is full")

    event.listen(engine, "before_cursor_execute", refuse)
    try:
        with deps.get_db().session() as own:
            for entry in own.scalars(select(Entry)):
                entry.tags = '["plain"]'
            own.commit()
    finally:
        event.remove(engine, "before_cursor_execute", refuse)
    assert left["fail"] == 0
    for n, entry_id in enumerate(ids):
        hits = client.get("/search", params={"q": f"soakword0{n}"}).json()["hits"]
        assert [hit["id"] for hit in hits] == [entry_id]


@pytest.mark.parametrize("error", [sqlite3.OperationalError("attempt to write a readonly database"),
                                   sqlite3.OperationalError("disk I/O error"), OSError(30, "Read-only file system")])
def test_a_folder_that_turns_read_only_is_said_plainly(client, error):
    """A drive that dropped out, a folder locked by a sync tool: one sentence, not a bare error."""
    engine = deps.get_db().engine
    client._transport.raise_server_exceptions = False

    def refuse(_conn, _cursor, statement, *_rest) -> None:
        if statement.startswith("INSERT INTO entries"):
            raise error

    event.listen(engine, "before_cursor_execute", refuse)
    try:
        reply = client.post("/entries", json={"content": "a line"})
    finally:
        event.remove(engine, "before_cursor_execute", refuse)
    assert reply.status_code == 503
    assert reply.json()["code"] == "cannot_write"
    assert "could not write to its folder" in reply.json()["detail"]
    again = client.post("/entries", json={"content": "a line"})
    assert again.status_code == 201
