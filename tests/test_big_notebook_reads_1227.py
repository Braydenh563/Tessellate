"""What a notebook of thousands is read with (L-general-10761): the shorter way to each answer gives the same answer."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import ask_claim, ask_finished, meetings_today, stats_book
from tessellate.ai.stats_period import Period
from tessellate.core.database import Entity, EntityMention, Entry, Reminder
from tessellate.entry import people
from tessellate.repo import entities as entities_repo
from tessellate.repo import references

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def write(session):
    def add(content: str, days_ago: float = 0, **fields) -> int:
        note = Entry(content=content, created_at=NOW - timedelta(days=days_ago), **fields)
        session.add(note)
        session.commit()
        return note.id

    return add


def _words(text: str) -> list[str]:
    return [w.strip(".,!?").lower() for w in text.split() if w.strip(".,!?").lower() not in ("the", "a", "is", "we", "was")]


def test_only_the_notes_that_hold_every_word_asked_about_are_read(session, write):
    both = write("# Lisbon\n\nThe trip is booked. Bring a hat.")
    write("The trip was long.")
    write("Lisbon has trams.")
    held = [i for i, *_ in ask_claim.notes(session, _words, ("lisbon", "trip"))]
    assert held == [both]
    assert len(ask_claim.notes(session, _words)) == 3


def test_the_newest_line_that_finishes_it_is_the_one_given(session, write):
    write("We finished the shed.", 9)
    write("We finished the shed roof.\nWe finished the shed. We finished the shed again.", 2)
    write("The shed is not finished.", 1)
    found = ask_finished._newest(session, ask_finished._FINISHES, ["shed"], _words, NOW)
    assert found is not None and found[3].startswith("We finished the shed.") and found[0].date() == (NOW - timedelta(days=2)).date()


@pytest.mark.parametrize("asked_at_once", [0, 500])
def test_a_long_list_of_notes_names_the_same_people_as_a_short_one(session, write, monkeypatch, asked_at_once):
    monkeypatch.setattr(references, "NAMED_IN_A_QUERY", asked_at_once)
    monkeypatch.setattr(entities_repo, "NAMED_IN_A_QUERY", asked_at_once)
    here, there = write("Coffee with Priya Shah."), write("Priya Shah rang.")
    linked = write("She came too.")
    who = Entity(name="Priya Shah", kind="person")
    session.add(who)
    session.flush()
    session.add_all([EntityMention(entity_id=who.id, entry_id=linked), EntityMention(entity_id=who.id, entry_id=there)])
    session.commit()
    assert people.note_sets(session, [who], {here, linked}) == {who.id: {here, linked}}


def test_the_names_are_counted_again_after_a_save_a_seal_and_the_bin(session, write):
    first = write("Coffee with Priya Shah.")
    who = Entity(name="Priya Shah", kind="person")
    session.add(who)
    session.commit()
    count = lambda: people.note_counts(session, [who])[who.id]  # noqa: E731
    assert (count(), count()) == (1, 1)
    second = write("Priya Shah rang.")
    assert count() == 2
    session.get(Entry, second).is_private = True
    session.commit()
    assert count() == 1
    session.query(Entry).filter(Entry.id == first).update({"is_deleted": True})
    session.commit()
    assert count() == 0


def test_a_days_meetings_are_read_from_their_words(session, write):
    write("---\ntype: Meeting\ndate: 2026-12-08 14:00\n---\n# Budget review\n", 1)
    write("---\ntype: Meeting\ndate: 2026-12-08 15:00\n---\n# A board\n", 1, is_board=True)
    write("The meeting ran on.", 1)
    assert [line["links"] for line in meetings_today.digest(session, NOW.date(), 5)] == [["Budget review"]]


def test_a_count_over_several_periods_is_each_periods_own(session, write):
    for days in (0, 1, 1, 40):
        write("A note.", days)
    book = stats_book.Book(session, NOW)
    assert len(stats_book.items(book, session, "notes")) == 4
    for days, held in ((0, 1), (1, 3), (60, 4)):
        assert len(stats_book.items(book, session, "notes", Period(NOW.date() - timedelta(days=days), NOW.date()))) == held
    all_of_them = stats_book.items(book, session, "notes")
    all_of_them.clear()
    assert len(stats_book.items(book, session, "notes")) == 4


def test_a_lazy_pattern_is_the_engines_own_after_its_first_use_l10761():
    """Every call used to go through `__getattr__`; it is asked once for each method, and compiles nothing before that."""
    from tessellate.core import lazyre

    pattern = lazyre.lazy_compile(r"\bbo(at)\b", 2)
    assert pattern._compiled is None and "search" not in vars(pattern)
    assert pattern.search("the Boat").group(1) == "at"
    assert vars(pattern)["search"] == pattern.compiled().search
    assert pattern.pattern == r"\bbo(at)\b" and pattern.groups == 1


def test_a_fact_is_read_once_however_many_it_is_held_against_l10761(monkeypatch):
    """Notes that move days, prices and plans were held against each other by reading both sides' words every time."""
    from datetime import datetime, timedelta

    from tessellate.ai import moved_on, study

    said = ["The garden party is on 4 March.", "The garden party moved to 9 March.", "The fence quote is £420.", "The fence quote is now £480."]
    notes = [moved_on.Note(n + 1, text, datetime(2026, 1, 1) + timedelta(hours=n)) for n, text in enumerate(said * 12)]
    calls = []
    real = study.content_stems
    monkeypatch.setattr(study, "content_stems", lambda text: calls.append(text) or real(text))
    changes = moved_on.changes(notes)
    assert any(c.kind == moved_on.AMOUNT for c in changes)
    assert len(calls) <= len(notes), len(calls)


def test_a_page_of_reminders_reads_what_they_are_about_once_l8553(session, write):
    """Each row asked for its note twice, 400 queries for a page of 200. The count is the same for three as for thirty."""
    from tessellate.api import routes_reminders
    from tests.test_scale_query_counts import _count_queries

    session.info[routes_reminders.PRIVATE_SPACES] = frozenset()  # as a request's own session has it (core/deps.py)

    def page(rows: int) -> tuple[int, list[dict]]:
        for i in range(rows):
            session.add(Reminder(text=f"Ring about it {i}", due_at=datetime(2026, 1, 1) + timedelta(days=i + 1), entry_id=write(f"The roof, part {rows} {i}.")))
        session.commit()
        session.expunge_all()
        out: list[dict] = []
        asked = _count_queries(session, lambda: out.extend(_listed(routes_reminders, session)))
        return asked, out

    few, _ = page(3)
    many, rows = page(30)
    assert many <= few, (few, many)
    assert len(rows) == 33 and all(row["target_kind"] == "note" and row["entry_preview"].startswith("The roof") for row in rows)


def _listed(routes, session) -> list[dict]:
    from fastapi import Response

    return routes.list_reminders(
        Response(), limit=200, offset=0, cursor=None, entry_id=None, document_id=None, include_done=False,
        only_done=False, due_within_days=None, q=None, newest=False, session=session,
    )
