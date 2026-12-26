"""A start waits on one search-index catch-up read, not six (L-general-7503): the rest run behind the lock screen,
once per release or after a crash."""

from __future__ import annotations

import pytest
from sqlalchemy import event

from tessellate.core import deps, jobs
from tessellate.core.database import Attachment, PageRead
from tessellate.core.database_manager import DatabaseManager
from tessellate.entry import manager
from tessellate.search import index

#: Where each catch-up lives, and whether the start itself waits for it.
RECONCILES = {
    (index, "reconcile_private_files"): True,
    (index, "reconcile_boards"): False,
    (index, "reconcile_split_kinds"): False,
    (index, "reconcile_sources"): False,
    (index, "reconcile_note_files"): False,
    (index, "reconcile_filed"): False,
}
LATER = [name for (_, name), at_start in RECONCILES.items() if not at_start]


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    names: list[str] = []
    for module, name in RECONCILES:
        real = getattr(module, name)
        monkeypatch.setattr(module, name, lambda session, real=real, name=name: names.append(name) or real(session))
    return names


def _unstamped(path) -> None:
    """A notebook an older version indexed: whole, with no word of which release last repaired it."""
    db = DatabaseManager(path)
    with db.engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE index_stamp")
    db.engine.dispose()


def test_a_start_waits_for_the_private_files_alone_and_the_rest_run_once(tmp_path, ran) -> None:
    _unstamped(tmp_path / "n.db")  # the start that makes the index fills it whole
    assert ran == []
    db = DatabaseManager(tmp_path / "n.db")
    assert ran == ["reconcile_private_files"]
    db.catch_up_search_index()
    assert ran[1:] == LATER
    db.catch_up_search_index()
    assert len(ran) == len(RECONCILES)
    db.engine.dispose()


def test_a_start_repairs_nothing_until_the_next_release(tmp_path, ran, monkeypatch: pytest.MonkeyPatch) -> None:
    def start() -> None:
        db = DatabaseManager(tmp_path / "n.db")
        db.catch_up_search_index()
        db.engine.dispose()

    start()
    start()
    assert ran == []
    monkeypatch.setattr(index, "__version__", "999.0.0")
    start()
    assert len(ran) == len(RECONCILES)
    start()
    assert len(ran) == len(RECONCILES)


def test_a_start_that_stopped_before_the_catch_up_does_it_next_time(tmp_path, ran) -> None:
    _unstamped(tmp_path / "n.db")
    DatabaseManager(tmp_path / "n.db").engine.dispose()
    db = DatabaseManager(tmp_path / "n.db")
    assert db.search_behind
    db.engine.dispose()


def test_a_start_after_a_crash_repairs_again(tmp_path, ran) -> None:
    db = DatabaseManager(tmp_path / "n.db")
    db._ensure_search_index()
    assert ran == []
    db._crashed = True
    db._ensure_search_index()
    db.catch_up_search_index()
    assert len(ran) == len(RECONCILES)
    db.engine.dispose()


def test_the_app_and_a_reload_both_catch_up(client, ran) -> None:
    with deps.get_db().engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE index_stamp")
    deps.reload_db()  # a restored backup from an older version: caught up before it is used
    assert sorted(ran) == sorted(name for _, name in RECONCILES)
    assert not deps.get_db().search_behind


def test_the_app_start_hands_the_catch_up_to_a_job(monkeypatch: pytest.MonkeyPatch) -> None:
    from tessellate.api import app

    seen: list[str] = []
    monkeypatch.setattr(jobs, "thread", lambda name, target, stop=None: seen.append(name))
    app.create_app()
    assert "search catch-up" in seen


def _asked(session, reconcile) -> int:
    """The statements one catch-up of an already mended index sends."""
    sent: list[str] = []
    engine = session.get_bind()
    note = lambda *args: sent.append(args[2])  # noqa: E731
    event.listen(engine, "before_cursor_execute", note)
    try:
        session.expire_all()
        session.expunge_all()
        assert reconcile(session) is False
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return len(sent)


def _filed_picture(session, number: int) -> None:
    entry = manager.create_entry(session, f"Holiday {number}", category_name=manager.UNCATEGORISED)
    session.add(Attachment(entry_id=entry.id, filename=f"{number}.png", stored_name=f"n{number}", size=1, mime="image/png", caption="A heron", tags='["x"]'))
    session.commit()


def test_a_mended_index_is_checked_without_reading_note_by_note(session) -> None:
    """Each note with a file, and each filed file's note, was loaded one by one at every start."""
    _filed_picture(session, 0)
    index.reconcile_note_files(session), index.reconcile_filed(session)
    session.commit()
    one = (_asked(session, index.reconcile_note_files), _asked(session, index.reconcile_filed))
    for number in range(1, 6):
        _filed_picture(session, number)
    six = (_asked(session, index.reconcile_note_files), _asked(session, index.reconcile_filed))
    assert six[0] == one[0], (one, six)  # not one statement more for five more notes
    #: A filed picture still asks for its own page reads and its held row, never for its note.
    assert six[1] - one[1] <= 5 * 3, (one, six)


def test_a_file_reading_the_row_lacks_is_still_put_in(session) -> None:
    entry = manager.create_entry(session, "Scans", category_name=manager.UNCATEGORISED)
    att = Attachment(entry_id=entry.id, filename="s.pdf", stored_name="s1", size=1)
    session.add(att)
    session.commit()
    session.add(PageRead(kind="attachment", source_id=att.id, page=1, reader="ocr", text="Quayside cafe menu"))
    session.commit()
    assert index.reconcile_note_files(session) is True
    assert index.reconcile_note_files(session) is False
