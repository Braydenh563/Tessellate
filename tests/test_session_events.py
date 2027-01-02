"""Source text: the last two tests read the code, since which modules load late differs by run and a wrong registration
fails only when two threads meet. The rest run it: a module that loads after the app began to serve may not break a save
going on beside it."""

import re
import threading
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from tessellate.core import database, session_events

SRC = Path(__file__).resolve().parent.parent / "src" / "tessellate"
#: The schema's own hooks, there before any session is.
WITH_THE_SCHEMA = {"core/database.py", "core/database_base.py", "core/write_counts.py", "core/session_events.py"}


@pytest.fixture(autouse=True)
def _as_before(monkeypatch):
    monkeypatch.setattr(session_events, "_handlers", dict(session_events._handlers))


@pytest.fixture
def engine(tmp_path):
    made = create_engine(f"sqlite:///{tmp_path / 'late.db'}")
    database.Base.metadata.create_all(made)
    yield made
    made.dispose()


def _save(engine, words="a note"):
    with Session(engine) as session:
        session.add(database.Entry(content=words))
        session.commit()


def test_a_hook_added_during_a_save_leaves_that_save_alone(engine):
    """The packaged app's failure, made certain: the list grows while it is being walked."""
    heard = []

    @session_events.on_session("before_flush")
    def _loads_a_module(*_args):
        session_events.on_session("before_flush")(lambda *_a: heard.append("late"))

    _save(engine)
    assert heard == []
    _save(engine)
    assert heard == ["late"]


def test_saves_go_on_while_another_thread_adds_hooks(engine):
    failed, done = [], threading.Event()

    def add():
        while not done.is_set():
            session_events.on_session("after_flush")(lambda *_a: None)
            if len(session_events._handlers["after_flush"]) > 400:
                return

    adder = threading.Thread(target=add)
    adder.start()
    try:
        for number in range(40):
            try:
                _save(engine, f"note {number}")
            except RuntimeError as err:
                failed.append(str(err))
    finally:
        done.set()
        adder.join()
    assert failed == []


def test_hooks_run_in_the_order_they_were_given_with_the_events_own_arguments(engine):
    heard = []
    session_events.on_session("after_flush")(lambda session, context: heard.append(("one", type(session))))
    session_events.on_session("after_flush")(lambda session, context: heard.append(("two", type(session))))
    _save(engine)
    session_events.on_session("do_orm_execute")(lambda state: heard.append(("read", state.is_select)))
    with Session(engine) as session:
        assert len(session.scalars(database.select(database.Entry)).all()) == 1
    assert heard == [("one", Session), ("two", Session), ("read", True)]


def test_an_event_nobody_calls_is_refused():
    with pytest.raises(ValueError, match="after_flsh"):
        session_events.on_session("after_flsh")


def test_only_the_schema_registers_on_the_session_itself():
    direct = re.compile(r"listens_for\(\s*Session\b|event\.listen\(\s*Session\b")
    found = {str(path.relative_to(SRC)).replace("\\", "/") for path in SRC.rglob("*.py") if direct.search(path.read_text(encoding="utf-8"))}
    assert found == WITH_THE_SCHEMA


def test_a_hook_here_never_runs_the_statement_itself():
    """`invoke_statement` goes on from SQLAlchemy's own list, so the hooks after it in this tuple would be passed over."""
    users = [path for path in SRC.rglob("*.py") if "on_session(" in (text := path.read_text(encoding="utf-8")) and "invoke_statement" in text]
    assert users == []
