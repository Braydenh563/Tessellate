"""L-general-2440: what a composed turn and the stats week read again for an unchanged note is kept."""

from __future__ import annotations

from sqlalchemy import event

from tessellate.ai import composer_money_records as records
from tessellate.ai import recognise_questions, stats_book, stats_period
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


def test_the_weeks_counts_are_read_once_until_a_write(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    manager.create_entry(session, "# One\n\nfirst note")
    session.commit()
    now = utcnow().astimezone(SUITE_NOW.astimezone().tzinfo)
    seen = []
    engine = deps.get_db().engine
    watch = lambda *a: seen.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", watch)
    try:
        week = stats_period.named("week", now.date())
        first = stats_book.book(session, now)
        cold = len(seen)
        assert stats_book.book(session, now) is first
        assert len(seen) == cold + 1 and len(stats_book.items(first, session, "notes", week)) == 1  # the one that says nothing moved
        manager.create_entry(session, "# Two\n\nsecond note")
        session.commit()
        assert len(stats_book.items(stats_book.book(session, now), session, "notes", week)) == 2
    finally:
        event.remove(engine, "before_cursor_execute", watch)
