"""The search index keeps no second copy of note text (L-general-1564).

`search/index_store.py`: a contentless FTS5 table, the `search_docs` side table
and the `search_rows` view. Pinned here: a fresh notebook has no content shadow,
a plain note's text lives only in `entries`, an old single-table index converts
row for row (at startup and through the Alembic migration, which also goes back
down), and the same queries find the same things, in the same order, before and
after.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from tessellate.search import index_store

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ("allotment", "beans", "kind:document beans", "tag:garden planting", "allot*", "is:pinned", "kind:board", "quokka", "the")


def _tables(session) -> set[str]:
    return {r[0] for r in session.execute(text("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"))}


def _fill(session) -> None:
    from tessellate.core.database import Attachment, Bookmark, Document, Entry, Reminder
    from tessellate.entry import manager

    manager.create_entry(session, "allotment planting plan\nbeans by the fence", tags=["garden"])
    manager.create_entry(session, "beans and rice for the week", tags=["cooking"])
    pinned = manager.create_entry(session, "a pinned list of allotment jobs")
    pinned.pinned = True
    photo = manager.create_entry(session, "")
    session.flush()
    session.add(Attachment(entry_id=photo.id, filename="p.jpg", stored_name="p.jpg", mime="image/jpeg", size=1, caption="a quokka on a wall"))
    session.add(Entry(content="allotment board", is_board=True))
    session.add(Document(title="Allotment", content="the allotment beds and the beans"))
    session.add(Bookmark(url="https://example.com", title="allotment guide"))
    session.add(Reminder(text="water the allotment beans", due_at=datetime(2026, 1, 1)))
    session.commit()


def _rows(session) -> list[tuple]:
    return [tuple(r) for r in session.execute(text("SELECT rowid, title, body, tags, kind, ref_id, source, space, flags, written FROM search_rows ORDER BY rowid"))]


def _old_rows(session) -> list[tuple]:
    return [tuple(r) for r in session.execute(text("SELECT rowid, title, body, tags, kind, ref_id, source, space, flags, written FROM search_index ORDER BY rowid"))]


def _results(session) -> dict[str, list]:
    from tessellate.search import engine

    return {q: [(h.kind, h.ref_id, h.title, h.snippet, round(h.score, 9)) for h in engine.search(session, q, ctx=None, hybrid=False)] for q in QUERIES}


def test_a_fresh_notebook_keeps_no_content_shadow_and_no_second_copy_of_a_note(session):
    assert {"search_index", "search_docs", "search_rows"} <= _tables(session)
    assert "search_index_content" not in _tables(session)
    _fill(session)
    extra = dict(session.execute(text("SELECT ref_id, extra FROM search_docs WHERE kind = 'note' AND from_entry = 1")).all())
    assert len(extra) == 4
    # A note's own text is read from `entries`; only a file's words are kept beside it.
    assert sorted(extra.values()) == ["", "", "", "a quokka on a wall"]
    bodies = [b for (b,) in session.execute(text("SELECT body FROM search_rows WHERE kind = 'note'"))]
    assert "allotment planting plan\nbeans by the fence" in bodies and "a quokka on a wall" in bodies


def test_an_old_single_table_index_converts_row_for_row_and_finds_the_same(session):
    _fill(session)
    before_rows, before = _rows(session), _results(session)
    assert all(before.values()) or before
    connection = session.connection()
    assert index_store.revert(connection) is True
    assert index_store.is_old_shape(connection)
    assert _old_rows(session) == before_rows
    assert index_store.convert(connection) is True
    assert not index_store.is_old_shape(connection)
    assert _rows(session) == before_rows
    assert _results(session) == before
    assert sum(len(v) for v in before.values()) >= 15


def test_a_note_edited_behind_the_index_keeps_its_old_body_through_the_conversion(session):
    """A row whose body no longer starts with its note's text is kept whole, not mangled."""
    from tessellate.entry import manager

    note = manager.create_entry(session, "first words")
    session.commit()
    connection = session.connection()
    index_store.revert(connection)
    connection.exec_driver_sql("UPDATE entries SET content = 'rewritten by a bulk statement' WHERE id = ?", (note.id,))
    index_store.convert(connection)
    body, from_entry = connection.exec_driver_sql("SELECT r.body, d.from_entry FROM search_rows r JOIN search_docs d ON d.rowid = r.rowid WHERE r.ref_id = ? AND r.kind = 'note'", (note.id,)).one()
    assert (body, from_entry) == ("first words", 0)


def test_a_start_on_an_old_shape_database_converts_it(app_state, session):
    from tessellate.core.database_manager import DatabaseManager

    _fill(session)
    before = _results(session)
    index_store.revert(session.connection())
    session.commit()
    path = Path(str(session.get_bind().url.database))
    session.close()
    manager = DatabaseManager(path)
    with manager.session() as fresh:
        assert not index_store.is_old_shape(fresh.connection())
        assert _results(fresh) == before


def _config(db_path: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


def test_the_migration_converts_and_its_downgrade_restores_the_old_table(session):
    _fill(session)
    rows = _rows(session)
    index_store.revert(session.connection())
    session.commit()
    path = Path(str(session.get_bind().url.database))
    session.close()
    config = _config(path)
    command.stamp(config, "c1f3a5e7b9d2")
    command.upgrade(config, "d4e6f8a0b2c4")
    import sqlite3

    con = sqlite3.connect(path)
    try:
        assert not index_store.is_old_shape(con)
        assert [tuple(r) for r in con.execute("SELECT rowid, title, body, tags, kind, ref_id, source, space, flags, written FROM search_rows ORDER BY rowid")] == rows
    finally:
        con.close()
    command.downgrade(config, "c1f3a5e7b9d2")
    con = sqlite3.connect(path)
    try:
        assert index_store.is_old_shape(con)
        assert [tuple(r) for r in con.execute("SELECT rowid, title, body, tags, kind, ref_id, source, space, flags, written FROM search_index ORDER BY rowid")] == rows
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
        assert "search_docs" not in names and "search_rows" not in names
    finally:
        con.close()


def test_a_note_made_private_leaves_no_word_in_any_search_table(client, session):
    from tessellate.core import vault
    from tessellate.entry import manager

    vault.close()
    vault.create(session, "test-passphrase")

    note = manager.create_entry(session, "the zanzibarwort recipe")
    session.commit()
    sealed = client.post(f"/entries/{note.id}/privacy", json={"private": True})
    assert sealed.status_code in (200, 204)
    for table in ("search_docs", "search_rows"):
        hit = session.execute(text(f"SELECT count(*) FROM {table} WHERE title LIKE '%zanzibarwort%' OR {'extra' if table == 'search_docs' else 'body'} LIKE '%zanzibarwort%'")).scalar()  # noqa: S608  # fixed names
        assert hit == 0
    assert session.execute(text("SELECT count(*) FROM search_index WHERE search_index MATCH 'zanzibarwort'")).scalar() == 0
    vault.close()
