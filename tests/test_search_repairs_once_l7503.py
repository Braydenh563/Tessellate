"""L-general-7503: the search index's start repairs run once per release, not at every start."""

from tessellate.core.database_manager import DatabaseManager
from tessellate.search import index


def _starts(tmp_path, monkeypatch) -> list[str]:
    ran: list[str] = []
    real = index.reconcile
    monkeypatch.setattr(index, "reconcile", lambda session: (ran.append("repairs"), real(session)))
    return ran


def test_a_second_start_runs_no_repairs_and_a_new_release_runs_them_once(tmp_path, monkeypatch):
    DatabaseManager(tmp_path / "n.db").engine.dispose()
    ran = _starts(tmp_path, monkeypatch)
    DatabaseManager(tmp_path / "n.db").engine.dispose()
    assert ran == []
    monkeypatch.setattr(index, "__version__", "999.0.0")
    for _ in range(2):
        DatabaseManager(tmp_path / "n.db").engine.dispose()
    assert ran == ["repairs"]


def test_a_notebook_with_no_stamp_is_repaired(tmp_path, monkeypatch):
    db = DatabaseManager(tmp_path / "n.db")
    with db.engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE index_stamp")
    db.engine.dispose()
    ran = _starts(tmp_path, monkeypatch)
    DatabaseManager(tmp_path / "n.db").engine.dispose()
    assert ran == ["repairs"]


def test_a_start_after_a_crash_runs_them_again(tmp_path, monkeypatch):
    db = DatabaseManager(tmp_path / "n.db")
    ran = _starts(tmp_path, monkeypatch)
    db._ensure_search_index()
    assert ran == []
    db._crashed = True
    db._ensure_search_index()
    assert ran == ["repairs"]
