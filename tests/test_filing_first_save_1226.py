"""A save reads each note for filing once: before the first save (`lexical_filing.warm`), and never the ones past the cap."""

from __future__ import annotations

import pytest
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
