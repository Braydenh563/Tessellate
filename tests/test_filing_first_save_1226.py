"""A save reads each note for filing once: before the first save (`lexical_filing.warm`), and never the ones past the cap."""

from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from tests._clock import SUITE_NOW, pin_clock
from tessellate.ai import lexical_filing
from tessellate.core.database import Entry


@pytest.fixture
def read(session, monkeypatch):
    """The notes read, by id, over a notebook of 25 made in one instant with room for 20."""
    monkeypatch.setattr(lexical_filing, "MAX_EXAMPLES", 20)
    monkeypatch.setattr(lexical_filing, "WARM_NOTES", 8)
    pin_clock(monkeypatch, SUITE_NOW)
    session.execute(insert(Entry), [{"content": f"the lease of house {i}"} for i in range(25)])
    session.commit()
    texts, real = [], lexical_filing._make_doc
    monkeypatch.setattr(lexical_filing, "_make_doc", lambda stamp, content, *rest: texts.append(content) or real(stamp, content, *rest))
    lexical_filing.forget_corpus()
    yield texts
    lexical_filing.forget_corpus()


def _filed(session):
    with lexical_filing._corpus_lock:
        return sorted(lexical_filing._corpus_for(session).docs)


def test_a_note_past_the_cap_is_not_read_for_every_save(session, read):
    assert _filed(session) == list(range(6, 26))
    read.clear()
    assert _filed(session) == list(range(6, 26)) and read == []


def test_the_notes_are_read_before_the_first_save(session, read):
    lexical_filing.warm(session)
    assert len(read) == 20
    assert _filed(session) == list(range(6, 26)) and len(read) == 20


def test_a_stopped_reading_leaves_the_rest_to_the_save(session, read):
    lexical_filing.warm(session, lambda: len(read) > 0)
    assert len(read) == 8
    assert _filed(session) == list(range(6, 26)) and len(read) == 20


def test_start_up_reads_them(client, session, read, monkeypatch):
    from tessellate.api import app as application

    for step in ("_backup_if_due", "_install_pending_extras", "_choose_chat_model_if_missing"):
        monkeypatch.setattr(application, step, lambda: None)
    application._startup_maintenance()
    assert len(read) == 20


def test_after_an_unlock_they_are_read_before_the_tidy_warm_up(client, monkeypatch):
    """The real start of a notebook with a password: the warm-up's duplicate scan takes a minute in a big one, and
    a first save or an old contact queued behind it waited that long."""
    from tessellate.api import app as application
    from tessellate.core import afterunlock

    made = client.post("/auth/setup", json={"password": "first-pass"})
    assert made.status_code == 200
    ran, done = [], threading.Event()
    monkeypatch.setattr(afterunlock, "SETTLE_SECONDS", 0)
    monkeypatch.setattr(afterunlock, "QUIET_SECONDS", 0)
    monkeypatch.setattr(application, "_read_notes_for_filing", lambda: ran.append("filing"))
    monkeypatch.setattr(application, "_join_contacts_to_notes", lambda: ran.append("contacts"))
    monkeypatch.setattr(application, "_warm_tidy_at_launch", lambda: (ran.append("tidy"), done.set()))
    for quiet in ("_warm_search_at_launch", "_startup_maintenance"):
        monkeypatch.setattr(application, quiet, lambda: None)
    with TestClient(application.create_app()) as started:
        opened = started.post("/auth/unlock", json={"password": "first-pass"})
        assert opened.status_code == 200
        assert done.wait(10)
    assert ran == ["filing", "contacts", "tidy"]


def test_a_launch_without_a_password_waits_for_no_warm_up(client):
    """The launch does the held work at once then, and the tidy warm-up took its turn inside it: a start stood
    behind whichever warm-up was running (450 of 980 ms on an empty notebook)."""
    from tessellate.api import app as application
    from tessellate.core import afterunlock

    holding, let_go, built = threading.Event(), threading.Event(), threading.Event()

    def hold() -> None:
        with afterunlock.turn():
            holding.set()
            let_go.wait(20)

    threading.Thread(target=hold, daemon=True).start()
    assert holding.wait(15)
    threading.Thread(target=lambda: (application.create_app(), built.set()), daemon=True).start()
    try:
        assert built.wait(10), "the launch waits for a warm-up's turn"
    finally:
        let_go.set()
