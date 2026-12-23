"""L-general-126: a purged row's id is never handed to a later row.

Without AUTOINCREMENT SQLite gives the next insert `max(id) + 1`, so purging the
newest note let the next note take its id, and the events log (keyed by
`entity_id` alone) showed the purged text as the new note's history, restorable
into it. Every table whose id is kept in events, links, nav history or the
client keeps its id for good, and a purge empties what the log said about it.
"""

from __future__ import annotations

import sqlite3

from sqlalchemy import select

from tessellate.core import database_ids, deps
from tessellate.core.database import Entry
from tessellate.core.database_manager import DatabaseManager
from tessellate.core.database_models_more import AuditLog, Document

GROWING = (
    "entries",
    "documents",
    "whiteboard_nodes",
    "whiteboard_objects",
    "whiteboard_sketches",
    "board_library_items",
    "categories",
    "media_uploads",
    "attachments",
    "conversations",
    "reminders",
    "goals",
    "bookmarks",
    "recordings",
)


def _purge_note(client, entry_id: int) -> None:
    response = client.delete(f"/entries/{entry_id}")
    assert response.status_code == 200
    response = client.delete(f"/entries/{entry_id}/purge")
    assert response.status_code == 200


def test_a_purged_note_id_is_not_reused_and_its_history_is_gone(client):
    client.post("/entries", json={"content": "keeper"})
    doomed = client.post("/entries", json={"content": "the purged secret wording"}).json()["id"]
    client.put(f"/entries/{doomed}", json={"content": "the purged secret wording, edited"})
    old_events = [e["id"] for e in client.get(f"/entries/{doomed}/history").json()["items"]]
    assert old_events
    _purge_note(client, doomed)

    fresh = client.post("/entries", json={"content": "an unrelated new note"}).json()["id"]
    assert fresh != doomed
    history = client.get(f"/entries/{fresh}/history").json()
    assert history["items"] == [] or all("purged" not in i["content"] for i in history["items"])
    assert history["revisions"] == []
    for event_id in old_events:
        response = client.post(f"/entries/{fresh}/restore/{event_id}")
        assert response.status_code == 404
    response = client.get(f"/entries/{fresh}")
    assert response.json()["content"] == "an unrelated new note"


def test_a_purge_empties_the_events_of_a_plain_note_too(client, session):
    doomed = client.post("/entries", json={"content": "plain note body text"}).json()["id"]
    client.put(f"/entries/{doomed}", json={"content": "plain note body text, edited"})
    _purge_note(client, doomed)
    rows = session.scalars(
        select(AuditLog).where(AuditLog.entity_type == "entry", AuditLog.entity_id == doomed, AuditLog.action != "purged")
    ).all()
    assert rows
    for row in rows:
        assert row.detail is None
        assert "plain note body" not in str(row.payload)


def test_a_purged_document_id_is_not_reused(client):
    client.post("/documents", json={"title": "keeper", "content": "x"})
    doomed = client.post("/documents", json={"title": "doomed", "content": "y"}).json()["id"]
    response = client.delete(f"/documents/{doomed}")
    assert response.status_code == 200
    response = client.delete(f"/documents/{doomed}/purge")
    assert response.status_code == 200
    fresh = client.post("/documents", json={"title": "new", "content": "z"}).json()["id"]
    assert fresh != doomed


def test_every_growing_table_is_autoincrement(app_state):
    db = deps.get_db()
    with db.engine.connect() as c:
        for table in GROWING:
            sql = c.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name=?", (table,)).scalar()
            assert "AUTOINCREMENT" in sql.upper(), table


def _old_database(path) -> None:  # noqa: ANN001
    """A database as an older build made it: three notes and two documents,
    no AUTOINCREMENT anywhere, and events naming a note 9 and a document 7 that
    were purged."""
    db = DatabaseManager(path)
    with db.session() as s:
        s.add_all([Entry(content=f"note {i}") for i in (1, 2, 3)])
        s.add_all([Document(title=f"doc {i}", content="c") for i in (1, 2)])
        s.add(AuditLog(action="purged", entity_type="entry", entity_id=9, actor="user"))
        s.add(AuditLog(action="purged", entity_type="document", entity_id=7, actor="user"))
        s.commit()
    db.engine.dispose()
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys=OFF")
    con.execute("PRAGMA legacy_alter_table=ON")
    for table in GROWING:
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
        plain = sql.replace(" AUTOINCREMENT", "").replace(" autoincrement", "")
        assert plain != sql
        con.execute(plain.replace(f'CREATE TABLE {table} ', f'CREATE TABLE {table}__x ', 1).replace(f'CREATE TABLE "{table}" ', f'CREATE TABLE "{table}__x" ', 1))
        con.execute(f"INSERT INTO {table}__x SELECT * FROM {table}")
        con.execute(f"DROP TABLE {table}")
        con.execute(f"ALTER TABLE {table}__x RENAME TO {table}")
    con.execute("DELETE FROM sqlite_sequence")
    con.commit()
    con.close()


def test_an_old_database_is_rebuilt_with_ids_seeded_above_its_history(tmp_path):
    path = tmp_path / "old.db"
    _old_database(path)
    con = sqlite3.connect(path)
    assert "AUTOINCREMENT" not in con.execute("SELECT sql FROM sqlite_master WHERE name='entries'").fetchone()[0]
    con.close()

    db = DatabaseManager(path)
    with db.engine.connect() as c:
        for table in GROWING:
            assert "AUTOINCREMENT" in c.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name=?", (table,)).scalar().upper()
        assert c.exec_driver_sql("SELECT COUNT(*) FROM entries").scalar() == 3
        assert c.exec_driver_sql("SELECT content FROM entries WHERE id=2").scalar() == "note 2"
        assert c.exec_driver_sql("SELECT COUNT(*) FROM documents").scalar() == 2
    with db.session() as s:
        e = Entry(content="after migration")
        d = Document(title="after", content="c")
        s.add_all([e, d])
        s.commit()
        assert e.id > 9
        assert d.id > 7
    # a second start changes nothing
    again = DatabaseManager(path)
    with again.engine.connect() as c:
        assert c.exec_driver_sql("SELECT COUNT(*) FROM entries").scalar() == 4
        assert c.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


def _made(path, notes: int) -> None:  # noqa: ANN001
    db = DatabaseManager(path)
    with db.session() as s:
        s.add_all([Entry(content=f"note {i}") for i in range(notes)])
        s.add_all([Document(title=f"doc {i}", content="c") for i in range(notes)])
        s.commit()
    db.engine.dispose()


def _next_ids(path) -> tuple[int, int]:  # noqa: ANN001
    db = DatabaseManager(path)
    with db.session() as s:
        e, d = Entry(content="made after the restore"), Document(title="after", content="c")
        s.add_all([e, d])
        s.commit()
        found = e.id, d.id
    db.engine.dispose()
    return found


def test_a_backup_from_before_ids_were_permanent_reuses_none_given_out_since(tmp_path):
    """2026-12-22 review: `sqlite_sequence` does nothing for a table without AUTOINCREMENT, and the rebuild on the
    next start wrote over it, so a paired computer took a new note for the one that had its id."""
    now, old = tmp_path / "now.db", tmp_path / "old.db"
    _made(now, 30)
    _old_database(old)
    database_ids.keep_ahead(now, old)
    assert min(_next_ids(old)) > 30


def test_a_backup_with_no_list_of_ids_at_all_is_given_one(tmp_path):
    """SQLite makes `sqlite_sequence` with the first AUTOINCREMENT table, so the oldest notebooks have none."""
    now, old = tmp_path / "now.db", tmp_path / "old.db"
    _made(now, 30)
    with sqlite3.connect(old) as con:
        con.execute("CREATE TABLE entries (id INTEGER NOT NULL PRIMARY KEY, content TEXT)")
    database_ids.keep_ahead(now, old)
    with sqlite3.connect(old) as con:
        assert dict(con.execute("SELECT name, seq FROM sqlite_sequence")) == {"entries": 30}
        assert {n for (n,) in con.execute("SELECT name FROM sqlite_master")} == {"entries", "sqlite_sequence"}


def test_a_notebook_whose_own_ids_were_never_made_permanent_still_tells_them(tmp_path):
    now, backup = tmp_path / "now.db", tmp_path / "backup.db"
    _old_database(now)  # its rebuild failed: no numbers but the rows' own
    _made(backup, 1)
    database_ids.keep_ahead(now, backup)
    entry, doc = _next_ids(backup)
    assert entry > 3 and doc > 2
