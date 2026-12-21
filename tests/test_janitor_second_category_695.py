"""The filer's second category (L-general-695, WORLD_CLASS_PLAN "Brief, L-general-695").

A note filed by meaning also goes into a second category when two centroids
nearly tie: both at least `CONFIDENT_MATCH` and within `SECOND_MARGIN`. One
at most; an excluded category has no vote; a category the person took off
the note by hand is never put back; undoing the filer takes both away.
"""

from __future__ import annotations

from sqlalchemy import func, select

from tessellate.ai import janitor, learning
from tessellate.core import events
from tessellate.core.database import Category, Entry
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import filing_background, manager
from tessellate.repo import memberships
from tests.test_janitor_knn import DirectedEmbeddings, _note


def _two_categories(session):
    _note(session, "standup meeting", "Work", [1.0, 0.0, 0.0, 0.0])
    _note(session, "gym session", "Health", [0.0, 1.0, 0.0, 0.0])


def _embedder(direction):
    #: The new note points between the two clusters; `direction` is its Health share.
    return DirectedEmbeddings({"between": [1.0, direction, 0.0, 0.0]})


def test_a_near_tie_gives_a_second_category(session):
    _two_categories(session)
    match = janitor._best_centroid_match(session, "between", _embedder(0.95))
    assert match.name == "Work" and match.similarity >= janitor.CONFIDENT_MATCH
    assert [m.name for m in match.also] == ["Health"]
    assert match.similarity - match.also[0].similarity <= janitor.SECOND_MARGIN


def test_a_runner_up_outside_the_margin_gives_one(session):
    _two_categories(session)
    match = janitor._best_centroid_match(session, "between", _embedder(0.85))
    assert match.name == "Work" and match.also == []


def test_an_excluded_category_has_no_vote_as_the_second(session):
    _two_categories(session)
    match = janitor._best_centroid_match(session, "between", _embedder(0.95), excluded={"Health"})
    assert match.name == "Work" and match.also == []


def _filed_note(session):
    work = session.scalar(select(Category).where(Category.name == "Work"))
    entry = Entry(content="between the two", category_id=work.id, ai_confidence=72, filing_state="auto")
    session.add(entry)
    session.flush()
    return entry


def test_the_filer_writes_it_as_an_undoable_event(session, monkeypatch):
    _two_categories(session)
    monkeypatch.setattr(filing_background.deps, "get_embeddings", lambda: _embedder(0.95))
    entry = _filed_note(session)
    mark = session.scalar(select(func.max(AuditLog.id))) or 0
    assert filing_background.file_second_category(session, entry, "between the two") == "Health"
    session.commit()
    assert memberships.for_one(session, entry)[0] == ["Health"]
    plan = events.undo(session, manager.FILING_ACTOR, mark, apply=True)
    session.commit()
    assert plan, "the undo ran"
    assert memberships.for_one(session, entry)[0] == [], "undoing the filer takes the second category away"


def test_a_category_taken_off_by_hand_is_never_put_back(client, session, monkeypatch):
    _two_categories(session)
    entry_id = _filed_note(session).id
    session.commit()
    added = client.put(f"/entries/{entry_id}/also-in", json={"categories": ["Health"]})
    taken = client.put(f"/entries/{entry_id}/also-in", json={"categories": []})
    assert (added.status_code, taken.status_code) == (200, 200)
    monkeypatch.setattr(filing_background.deps, "get_embeddings", lambda: _embedder(0.95))
    session.expire_all()
    assert learning.refused_also(session, entry_id) == {"Health"}
    entry = session.get(Entry, entry_id)
    assert janitor.second_category(session, entry, "between the two", _embedder(0.95)) is None
    assert filing_background.file_second_category(session, entry, "between the two") is None
