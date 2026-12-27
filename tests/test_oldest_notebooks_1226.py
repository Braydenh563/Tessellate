"""A notebook an old release wrote opens here, whole, and keeps its private words private (L-general-6552).

`tests/fixtures/notebook_v0.1.0.db.gz` and `notebook_v0.3.2.db.gz` are the files those releases left on disk after
their own app made a few notes (one of them private), a document, a reminder, a chat and a board. No column list or
schema dump stands in for them: v0.1.0 lost a column on the way here that no newer notebook could show.
"""

from __future__ import annotations

import gzip
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessellate.api.app import create_app
from tessellate.core import backup_tidy, database_ids, deps, jobs
from tessellate.core.database import Base
from tessellate.core.database_manager import DatabaseManager, _ensure_alembic_baseline
from tests.fakes import FakeEmbeddingService, FakeOllama

FIXTURES = Path(__file__).parent / "fixtures"
PASSWORD = "testpassword123"
RELEASES = ("0.1.0", "0.3.2")


def _written_by(release: str, path: Path) -> Path:
    path.write_bytes(gzip.decompress((FIXTURES / f"notebook_v{release}.db.gz").read_bytes()))
    return path


def _started(path: Path) -> DatabaseManager:
    """A start as the app does it: the constructor leaves Alembic out under pytest."""
    manager = DatabaseManager(path)
    _ensure_alembic_baseline(path)
    return manager


def _missing(path: Path) -> dict[str, list[str]]:
    with closing(sqlite3.connect(path)) as conn:
        held = {t: {r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')} for t in Base.metadata.tables}
    return {
        name: gone
        for name, table in Base.metadata.tables.items()
        if (gone := sorted(c.name for c in table.columns if c.name not in held[name]))
    }


@pytest.mark.parametrize("release", RELEASES)
def test_the_first_start_leaves_every_column_the_app_reads(tmp_path, release):
    path = _written_by(release, tmp_path / "old.db")
    _started(path).engine.dispose()
    assert _missing(path) == {}


def test_a_notebook_an_earlier_upgrade_left_short_is_mended_by_the_next_start(tmp_path):
    """The rebuild that dropped the column was followed by the stamp that says nothing is missing,
    so those notebooks have to be looked at once more. Theirs is the stamp below, unversioned."""
    path = _written_by("0.1.0", tmp_path / "old.db")
    manager = _started(path)
    with manager.engine.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE categories DROP COLUMN auto_icon")
    manager._model_signature = lambda: _unversioned(DatabaseManager._model_signature())
    manager._stamp_schema()
    manager.engine.dispose()
    assert _missing(path) == {"categories": ["auto_icon"]}
    DatabaseManager(path).engine.dispose()
    assert _missing(path) == {}


def _unversioned(signature: str) -> str:
    return signature.split("|", 1)[1]


def test_names_are_unique_per_space_once_it_is_open(tmp_path):
    path = _written_by("0.1.0", tmp_path / "old.db")
    manager = _started(path)
    with manager.engine.begin() as conn:
        name = conn.exec_driver_sql("SELECT name FROM categories LIMIT 1").scalar()
        conn.exec_driver_sql(
            "INSERT INTO categories (name, created_at, workspace_id) VALUES (?, '2026-01-01 00:00:00', 'another')", (name,)
        )
        assert conn.exec_driver_sql("SELECT count(*) FROM categories WHERE name = ?", (name,)).scalar() == 2
        for table in database_ids.HISTORY:
            made = conn.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).scalar()
            assert "AUTOINCREMENT" in made.upper(), table
    manager.engine.dispose()


def test_a_notebook_from_before_alembic_runs_the_steps_that_mend_what_it_holds(tmp_path):
    """It was marked as up to date instead, so no step that changes data, rather than columns, ever ran on it."""
    path = _written_by("0.1.0", tmp_path / "old.db")
    with closing(sqlite3.connect(path)) as conn, conn:
        private = conn.execute("SELECT id FROM entries WHERE is_private = 1").fetchone()[0]
        conn.execute("ALTER TABLE audit_log ADD COLUMN payload TEXT")
        conn.execute(
            "INSERT INTO audit_log (action, entity_type, entity_id, payload, created_at) VALUES"
            " ('moved', 'entry', ?, '{\"excerpt\": \"soaksecret words\"}', '2026-01-01 00:00:00')", (private,))
    _started(path).engine.dispose()
    with closing(sqlite3.connect(path)) as conn:
        assert not conn.execute("SELECT count(*) FROM audit_log WHERE payload LIKE '%soaksecret%'").fetchone()[0]


def test_a_new_notebook_is_marked_up_to_date_without_running_them(tmp_path, monkeypatch):
    from alembic import command

    ran = []
    monkeypatch.setattr(command, "upgrade", lambda *a, **k: ran.append(a))
    _started(tmp_path / "new.db").engine.dispose()
    assert ran == []


@pytest.mark.parametrize("release", RELEASES)
def test_the_app_lists_what_it_held_and_no_private_word_is_left_in_the_file(app_state, release):
    data = Path(app_state.data_dir)
    deps.reset_app_state()
    for leftover in data.glob("tessellate.db*"):
        leftover.unlink()
    path = _written_by(release, data / "tessellate.db")
    _started(path).engine.dispose()
    deps.init_app_state(data_dir=data)
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    client = TestClient(create_app())
    token = client.post("/auth/unlock", json={"password": PASSWORD}).json()["token"]
    client.headers["X-Auth-Token"] = token
    notes = {e["content"] for e in client.get("/entries?limit=100").json()}
    assert {"soakword00 a line the owner wrote", "soakword01 a line the owner wrote", "soaksecret a private line"} <= notes
    assert [d["title"] for d in client.get("/documents").json()] == ["Paper"]
    assert [r["text"] for r in client.get("/reminders").json()] == ["soakremind"]
    assert client.get("/graph").status_code == 200
    jobs.join_threads()  # what a grant of the key starts
    backup_tidy.clear_copies(deps.get_db().engine)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        said = [row for row in conn.execute("SELECT id, action, payload FROM audit_log") if "soaksecret" in repr(row)]
    assert said == []
    assert b"soaksecret" not in path.read_bytes()


def _found(manager: DatabaseManager) -> int:
    with manager.engine.connect() as conn:
        return conn.exec_driver_sql("SELECT count(*) FROM search_docs WHERE kind = 'note'").scalar()


def test_a_start_that_ends_while_it_fills_the_search_index_leaves_nothing_out_for_good(tmp_path, monkeypatch):
    """The empty table was saved first, so the next start took it for a filled one and search never found an old note."""
    from tessellate.search import index

    path = _written_by("0.1.0", tmp_path / "old.db")
    whole = index.rebuild

    def cut_short(session):
        whole(session)
        raise KeyboardInterrupt

    monkeypatch.setattr(index, "rebuild", cut_short)
    with pytest.raises(KeyboardInterrupt):
        DatabaseManager(path)
    monkeypatch.setattr(index, "rebuild", whole)
    manager = DatabaseManager(path)
    assert _found(manager) == 4  # two notes, the one in the bin and the board; the private note is not in it
    manager.engine.dispose()


def test_an_index_an_earlier_version_left_empty_is_filled_by_the_next_start(tmp_path):
    path = _written_by("0.1.0", tmp_path / "old.db")
    manager = DatabaseManager(path)
    with manager.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM search_docs")
    manager.engine.dispose()
    manager = DatabaseManager(path)
    assert _found(manager) == 4  # two notes, the one in the bin and the board; the private note is not in it
    manager.engine.dispose()


def _word_index_is_sound(path: Path) -> bool:
    with closing(sqlite3.connect(path)) as conn:
        try:  # 1: compared with the notes themselves, not only with itself
            conn.execute("INSERT INTO entries_fts (entries_fts, rank) VALUES ('integrity-check', 1)")
        except sqlite3.DatabaseError:
            return False
        return True


@pytest.mark.parametrize("release", RELEASES)
def test_each_note_is_in_the_word_index_once(tmp_path, release):
    path = _written_by(release, tmp_path / "old.db")
    assert _word_index_is_sound(path)
    _started(path).engine.dispose()
    assert _word_index_is_sound(path)


def test_an_index_an_earlier_upgrade_filled_twice_is_mended_by_the_next_start(tmp_path):
    path = _written_by("0.3.2", tmp_path / "old.db")
    manager = _started(path)
    with manager.engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO entries_fts (rowid, content, tags) SELECT id, content, tags FROM entries")
    manager._model_signature = lambda: _unversioned(DatabaseManager._model_signature())
    manager._stamp_schema()
    manager.engine.dispose()
    assert not _word_index_is_sound(path)
    DatabaseManager(path).engine.dispose()
    assert _word_index_is_sound(path)


def test_a_start_cut_off_before_the_index_is_mended_mends_it_next_time(tmp_path, monkeypatch):
    path = _written_by("0.3.2", tmp_path / "old.db")

    def killed(self, refill=False):
        raise SystemExit

    with monkeypatch.context() as cut, pytest.raises(SystemExit):
        cut.setattr(DatabaseManager, "_ensure_fts5", killed)
        DatabaseManager(path)
    with closing(sqlite3.connect(path)) as conn, conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master WHERE name = 'entries_fts_ai'").fetchone()[0] == 0
        conn.execute("INSERT INTO entries_fts (rowid, content, tags) SELECT id, content, tags FROM entries")
        conn.execute("CREATE TRIGGER entries_fts_ai AFTER INSERT ON entries BEGIN"
                     " INSERT INTO entries_fts(rowid, content, tags) VALUES (new.id, new.content, new.tags); END")
    assert not _word_index_is_sound(path)
    DatabaseManager(path).engine.dispose()
    assert _word_index_is_sound(path)


@pytest.mark.parametrize("release", RELEASES)
def test_an_old_release_s_backup_is_restored_into_this_one(client, release):
    """The notebook file is what those releases' backups are: a copy of it, under the older name."""
    client.post("/entries", json={"content": "here before the restore"})
    folder = Path(deps.get_config().data_dir) / "backups"
    folder.mkdir(exist_ok=True)
    name = "memorymap-20260901-120000.db"  # brand: keep
    _written_by(release, folder / name)
    torn = (folder / name).read_bytes()
    (folder / "memorymap-20260902-120000.db").write_bytes(torn[: 4096 * 9] + b"\x5a" * 4096 * 6 + torn[4096 * 15 :])  # brand: keep

    refused = client.post("/backups/restore", json={"name": "memorymap-20260902-120000.db"})  # brand: keep
    assert refused.status_code == 422 and "have not been touched" in refused.json()["detail"]
    untouched = client.get("/entries").json()
    assert [e["content"] for e in untouched] == ["here before the restore"]

    restored = client.post("/backups/restore", json={"name": name})
    assert restored.status_code == 200, restored.text
    token = client.post("/auth/unlock", json={"password": PASSWORD}).json()["token"]
    client.headers["X-Auth-Token"] = token
    notes = {e["content"] for e in client.get("/entries?limit=100").json()}
    assert {"soakword00 a line the owner wrote", "soaksecret a private line"} <= notes
    graph, found = client.get("/graph"), client.get("/search?q=soakword01").json()
    assert graph.status_code == 200 and found["hits"]
