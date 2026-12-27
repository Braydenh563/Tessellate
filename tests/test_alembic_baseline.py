"""Alembic adoption: stamped, never migrated into, on a database whose
schema already matches (create_all() built it). See `_ensure_alembic_baseline`
in `core/database.py` for the full reasoning.

Calls `_ensure_alembic_baseline` directly rather than relying on
`DatabaseManager.__init__` to trigger it: that call is skipped under
pytest (`PYTEST_CURRENT_TEST`) for suite speed, so exercising it here is the
only coverage this mechanism gets.
"""

import logging
import sqlite3

from tessellate.core.database import Base
from tessellate.core.database_manager import DatabaseManager, _ensure_alembic_baseline


def _alembic_version(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute("SELECT version_num FROM alembic_version").fetchall()
    finally:
        conn.close()
    return [r[0] for r in rows]


def test_fresh_database_gets_stamped(tmp_path):
    db_path = tmp_path / "fresh.db"
    db = DatabaseManager(db_path)  # create_all() + auto-migrator, no alembic (pytest)
    _ensure_alembic_baseline(db_path)

    versions = _alembic_version(db_path)
    assert len(versions) == 1
    assert versions[0]  # a real revision id, not empty

    # Stamping must never touch application data or tables, only add its
    # own bookkeeping table.
    with db.engine.connect() as connection:
        table_names = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    for table in Base.metadata.tables:
        assert table in table_names


def test_stamped_database_is_idempotent(tmp_path):
    db_path = tmp_path / "idempotent.db"
    DatabaseManager(db_path)
    _ensure_alembic_baseline(db_path)
    first = _alembic_version(db_path)

    # A second call on an already-stamped database takes the "upgrade" path
    # (see the function's own docstring): must be a no-op, not a re-stamp
    # or an error, since nothing newer than the baseline exists yet.
    _ensure_alembic_baseline(db_path)
    second = _alembic_version(db_path)
    assert first == second


def test_preexisting_database_without_alembic_version_gets_stamped(tmp_path):
    """The exact adoption scenario this exists for: a database created by a
    version of the app from before Alembic existed at all, schema already
    correct via create_all()/the additive auto-migrator, no alembic_version
    table. Must stamp cleanly, not attempt to run the baseline migration's
    CREATE TABLE statements against tables that already exist."""
    db_path = tmp_path / "preexisting.db"
    DatabaseManager(db_path)  # simulates "an older version already built this"

    with sqlite3.connect(str(db_path)) as conn:
        names = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert "alembic_version" not in names

    _ensure_alembic_baseline(db_path)

    versions = _alembic_version(db_path)
    assert len(versions) == 1


def test_ensure_alembic_baseline_never_raises_on_bad_path(tmp_path):
    """Never allowed to stop the app from starting, the function's own
    contract. A path whose parent doesn't exist is about as broken an input
    as this could plausibly see; it must swallow the failure, not raise."""
    bad_path = tmp_path / "does" / "not" / "exist" / "db.sqlite"
    _ensure_alembic_baseline(bad_path)  # must not raise


def test_a_failed_update_is_reported_by_health(tmp_path, client):
    """L-general-2203: swallowed at start, but the page is told."""
    from tessellate.core import database_manager

    database_manager.update_state["failed"] = False  # an earlier test's bad path set it
    assert client.get("/health").json()["update_failed"] is False
    _ensure_alembic_baseline(tmp_path / "does" / "not" / "exist" / "db.sqlite")
    try:
        assert client.get("/health").json()["update_failed"] is True
    finally:
        database_manager.update_state["failed"] = False


def test_ensure_alembic_baseline_does_not_evict_the_app_s_own_log_handler(tmp_path):
    """Reported directly: the Settings -> Logs viewer showed nothing but
    Alembic's own plugin-registration lines, forever, after startup.

    migrations/env.py calls logging.config.fileConfig() every time this
    runs command.stamp/upgrade, and that unconditionally replaces the
    handler list of every logger alembic.ini explicitly configures (root
    among them) with exactly what the ini says, alembic.ini's own
    [logger_root] sets handlers = console, which silently tore
    logbuffer.install()'s handler off the root logger and left Alembic's
    plain console handler as the only one there for the rest of the
    process's life. `disable_existing_loggers=False` (already set in
    env.py) does not protect against this, it only stops loggers *not*
    listed in alembic.ini from being disabled, not the handlers of ones
    that are. Simulates logbuffer.install() with a marker handler on root,
    the same shape a real BufferHandler is attached in, and confirms it
    survives both the stamp path (fresh db) and the upgrade path (already
    stamped)."""
    db_path = tmp_path / "logging.db"
    DatabaseManager(db_path)

    marker = logging.Handler()
    root = logging.getLogger()
    root.addHandler(marker)
    try:
        _ensure_alembic_baseline(db_path)  # stamp path
        assert marker in root.handlers

        _ensure_alembic_baseline(db_path)  # upgrade path (already stamped)
        assert marker in root.handlers
    finally:
        root.removeHandler(marker)


def _audit_columns(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        return [row[1] for row in conn.execute('PRAGMA table_info("audit_log")')]
    finally:
        conn.close()


def test_a_database_stamped_at_the_baseline_upgrades_over_the_auto_migrator(tmp_path):
    """The two mechanisms have to agree about a column both can add.

    `_add_missing_columns()` runs on every startup, before the Alembic step,
    so by the time a database stamped at the baseline is upgraded, `actor`
    and `payload` are already there. A migration that added them blindly
    would fail with "duplicate column name", leave `alembic_version` stuck
    at the baseline, and warn on every start from then on (the failure is
    swallowed, which is what would have made it invisible).
    """
    db_path = tmp_path / "stamped-at-baseline.db"
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "CREATE TABLE audit_log (id INTEGER PRIMARY KEY, action VARCHAR(50) NOT NULL, "
            "entity_type VARCHAR(50) NOT NULL, entity_id INTEGER, detail TEXT, "
            "created_at DATETIME NOT NULL)"
        )
        conn.execute(
            "INSERT INTO audit_log (action, entity_type, entity_id, detail, created_at) "
            "VALUES ('created', 'entry', 1, 'from before the event log', '2026-01-01 00:00:00')"
        )
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('8a8a14407cc0')")
        conn.commit()
    finally:
        conn.close()

    DatabaseManager(db_path)  # create_all() + the additive auto-migrator
    assert {"actor", "payload"} <= set(_audit_columns(db_path))
    _ensure_alembic_baseline(db_path)  # the upgrade path, over columns that exist

    assert _alembic_version(db_path) != ["8a8a14407cc0"], "the upgrade did not land"
    assert {"actor", "payload"} <= set(_audit_columns(db_path))

    conn = sqlite3.connect(str(db_path))
    try:
        # A row written before any of this existed reads back as the user's,
        # which is what it was.
        assert conn.execute("SELECT actor FROM audit_log").fetchall() == [("user",)]
    finally:
        conn.close()


def test_the_upgrade_creates_the_audit_log_history_index(tmp_path):
    """The migration, not `_ensure_indexes`, is what is being checked here.

    Both mechanisms create `ix_audit_log_entity` and both use IF NOT
    EXISTS, so on any ordinary startup the startup path gets there first and
    the migration is a no-op. Disabling `_INDEXES` for the build leaves the
    migration as the only thing that can have created it, which is the case
    that matters for a database upgraded through Alembic alone.
    """
    db_path = tmp_path / "index-upgrade.db"
    original = DatabaseManager._INDEXES
    DatabaseManager._INDEXES = ()
    try:
        DatabaseManager(db_path)
    finally:
        DatabaseManager._INDEXES = original

    conn = sqlite3.connect(str(db_path))
    try:
        before = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' "
                "AND name='ix_audit_log_entity'"
            )
        ]
    finally:
        conn.close()
    assert before == []

    # A fresh database is stamped at head, which would never run the
    # migration, so this stands it at the baseline first: the same position a
    # notebook from before the event log is in.
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('8a8a14407cc0')")
        conn.commit()
    finally:
        conn.close()

    _ensure_alembic_baseline(db_path)  # the upgrade path

    conn = sqlite3.connect(str(db_path))
    try:
        after = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' "
                "AND name='ix_audit_log_entity'"
            )
        ]
    finally:
        conn.close()
    assert after == ["ix_audit_log_entity"], "the migration did not create the index"


# The owner's launch, 2026-12-05: "Version table 'alembic_version' has more than
# one head present", so Alembic stayed off. A notebook opened by builds from
# different branches can hold extra rows; startup settles them itself.
def _script():
    from pathlib import Path

    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    return ScriptDirectory.from_config(cfg)


def _set_rows(db_path, rows, aside=()):
    conn = sqlite3.connect(str(db_path))
    with conn:
        conn.execute("DELETE FROM alembic_version")
        conn.executemany("INSERT INTO alembic_version (version_num) VALUES (?)", [(r,) for r in rows])
        if aside:
            conn.execute("CREATE TABLE IF NOT EXISTS alembic_version_set_aside (version_num VARCHAR(32) PRIMARY KEY)")
            conn.executemany("INSERT INTO alembic_version_set_aside VALUES (?)", [(r,) for r in aside])
    conn.close()


def _set_aside(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='alembic_version_set_aside'").fetchone():
            return None
        return [r[0] for r in conn.execute("SELECT version_num FROM alembic_version_set_aside")]
    finally:
        conn.close()


def _stamped(tmp_path, name):
    db_path = tmp_path / name
    DatabaseManager(db_path)
    _ensure_alembic_baseline(db_path)
    return db_path


def test_two_rows_one_already_below_the_other_settle_to_head_without_a_warning(tmp_path, caplog):
    script = _script()
    head = script.get_current_head()
    parent = script.get_revision(head).down_revision
    parent = parent[0] if isinstance(parent, tuple) else parent
    db_path = _stamped(tmp_path, "two.db")
    _set_rows(db_path, [parent, head])
    with caplog.at_level(logging.WARNING):
        _ensure_alembic_baseline(db_path)
    assert _alembic_version(db_path) == [head]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_a_row_from_another_build_is_set_aside_and_the_notebook_stays_on_head(tmp_path, caplog):
    head = _script().get_current_head()
    db_path = _stamped(tmp_path, "foreign.db")
    _set_rows(db_path, [head, "f0f0f0f0f0f0"])
    with caplog.at_level(logging.WARNING):
        _ensure_alembic_baseline(db_path)
    assert _alembic_version(db_path) == [head]
    assert _set_aside(db_path) == ["f0f0f0f0f0f0"]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    # A second launch changes nothing.
    _ensure_alembic_baseline(db_path)
    assert _alembic_version(db_path) == [head]
    assert _set_aside(db_path) == ["f0f0f0f0f0f0"]


def test_a_set_aside_row_this_build_now_knows_returns_as_applied_and_never_reruns(tmp_path):
    script = _script()
    head = script.get_current_head()
    parent = script.get_revision(head).down_revision
    parent = parent[0] if isinstance(parent, tuple) else parent
    db_path = _stamped(tmp_path, "back.db")
    _set_rows(db_path, [head], aside=[parent])
    _ensure_alembic_baseline(db_path)
    assert _alembic_version(db_path) == [head]
    assert _set_aside(db_path) == []


def test_only_rows_from_a_newer_build_are_left_alone(tmp_path):
    db_path = _stamped(tmp_path, "newer.db")
    _set_rows(db_path, ["f0f0f0f0f0f0", "e1e1e1e1e1e1"])
    _ensure_alembic_baseline(db_path)
    assert sorted(_alembic_version(db_path)) == ["e1e1e1e1e1e1", "f0f0f0f0f0f0"]
    assert _set_aside(db_path) is None


def test_an_ordinary_launch_adds_no_table(tmp_path):
    db_path = _stamped(tmp_path, "plain.db")
    _ensure_alembic_baseline(db_path)
    assert _set_aside(db_path) is None


def test_the_heads_read_from_the_script_headers_are_alembics_own():
    """The ordinary launch compares the stamp with `_script_heads` instead of
    loading Alembic (L-general-6366): a script header written another way, or a
    second head, must read the same as Alembic reads it."""
    from tessellate.core import database_manager, newer_notebook

    versions = newer_notebook.migrations_root() / "migrations" / "versions"
    assert database_manager._script_heads(versions) == set(_script().get_heads())


def test_a_start_at_head_does_not_run_alembic(tmp_path, monkeypatch):
    from alembic import command

    from tessellate.core import database_manager

    db_path = _stamped(tmp_path, "athead.db")
    assert database_manager._at_head(db_path)

    def ran(*_args, **_kwargs):
        raise AssertionError("alembic ran")

    monkeypatch.setattr(command, "upgrade", ran)
    monkeypatch.setattr(command, "stamp", ran)
    update_state = dict(database_manager.update_state, failed=False)
    monkeypatch.setattr(database_manager, "update_state", update_state)
    _ensure_alembic_baseline(db_path)
    assert not update_state["failed"]

    #: A row behind head, or one set aside, is Alembic's to settle.
    _set_rows(db_path, [_script().get_base()])
    assert not database_manager._at_head(db_path)
    _set_rows(db_path, [_script().get_current_head()], aside=["f0f0f0f0f0f0"])
    assert not database_manager._at_head(db_path)
