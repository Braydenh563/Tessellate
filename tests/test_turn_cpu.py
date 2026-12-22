"""L-general-2440: what a composed turn and the stats week read again for an unchanged note is kept."""

from __future__ import annotations

from sqlalchemy import event

from tessellate.ai import composer_money_records as records
from tessellate.ai import notebook_stats, recognise_questions
from tessellate.core import deps
from tessellate.core.database import utcnow
from tessellate.entry import manager
from tessellate.search import title_rank
from tests._clock import SUITE_NOW, pin_clock


def test_a_note_s_amounts_are_read_once_until_it_changes(monkeypatch):
    read = []
    real = records._priced
    monkeypatch.setattr(records, "_priced", lambda *a: (read.append(1), real(*a))[1])
    note = {"id": 9101, "content": "# Spend\n\nPaid $45 for groceries.", "created_at": "2026-03-01"}
    first = records.of_note(note)
    assert first and records.of_note(dict(note)) == first and len(read) == 1
    first.clear()
    assert records.of_note(note), "a caller's edit does not reach the kept rows"
    assert records.of_note({**note, "content": "# Spend\n\nPaid $50 for groceries."})[0].amount == 50
    assert records.of_note({**note, "tags": ["goals"]}) == []


def test_text_checks_are_kept_by_the_text():
    text = "Kept check: the dentist is on 3 March."
    for kept in (recognise_questions.dated_sentence, title_rank.flat):
        first = kept(text)
        hits = kept.cache_info().hits
        assert kept(text) == first and kept.cache_info().hits == hits + 1


def test_the_week_review_is_counted_once_until_a_write(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# One\n\nfirst note")
    session.commit()
    now = utcnow().astimezone(SUITE_NOW.astimezone().tzinfo)
    seen = []
    engine = deps.get_db().engine
    watch = lambda *a: seen.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", watch)
    try:
        first = notebook_stats.week_review(session, now)
        cold = len(seen)
        first["this"]["notes"] = 99
        again = notebook_stats.week_review(session, now)
        assert len(seen) == cold and again["this"]["notes"] == 1
        manager.create_entry(session, "# Two\n\nsecond note")
        session.commit()
        assert notebook_stats.week_review(session, utcnow().astimezone(now.tzinfo))["this"]["notes"] == 2
    finally:
        event.remove(engine, "before_cursor_execute", watch)
