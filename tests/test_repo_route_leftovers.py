"""The single-row repository verbs the last route modules moved behind.

The routes stay held by their own tests (`test_night*.py`, `test_resurface*.py`,
`test_auth*.py`, `test_timeline*.py`); these hold each verb on a real session.
"""

from __future__ import annotations

from sqlalchemy import select

from tessellate.core.database import Entry, NightRun, NoteScore
from tessellate.repo import auth, night, resurface, timeline


def test_night_run_exists_only_for_a_recorded_run(session):
    run = NightRun()
    session.add(run)
    session.flush()
    assert night.run_exists(session, run.id) is True
    assert night.run_exists(session, run.id + 999) is False


def test_resurface_score_for_note_reads_by_entry_id_not_the_row_id(session):
    # Why changed: the verb read the row's primary key (L-world-class-917); the
    # first note has a score row whose id differs from its entry id.
    skipped, note, other = Entry(content="a"), Entry(content="b"), Entry(content="c")
    session.add_all([skipped, note, other])
    session.flush()
    session.add(NoteScore(id=note.id + 50, entry_id=note.id, score=0.5))
    session.add(NoteScore(id=skipped.id, entry_id=other.id, score=0.1))
    session.flush()
    row = resurface.score_for_note(session, note.id)
    assert row is not None and row.score == 0.5
    assert resurface.score_for_note(session, skipped.id) is None


def test_create_owner_adds_the_user_and_leaves_the_commit_to_the_caller(session):
    row = auth.create_owner(session, "hash")
    session.flush()
    assert row.username == "owner" and auth.user(session) is row
    session.rollback()
    assert auth.user(session) is None, "create_owner must not have committed"


def test_page_of_takes_one_more_than_the_limit_newest_first(session):
    for i in range(4):
        session.add(Entry(content=f"n{i}"))
    session.flush()
    rows = timeline.page_of(session, select(Entry), Entry.created_at, Entry.id, 2)
    assert len(rows) == 3
    assert [r.id for r in rows] == sorted((r.id for r in rows), reverse=True)
