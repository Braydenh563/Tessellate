"""The Statistics page's lists of things (`ai/stats_book.py`) and its stretches of days (`ai/stats_period.py`): each
count against the rows of `_stats_notebook.py` counted by plain Python, on the person's day and not the UTC one."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest

from tessellate.ai import stats_book, stats_period
from tessellate.ai.stats_book import Narrow
from tests import _stats_notebook as nb
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture()
def shelf(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    return stats_book.book(session, nb.NOW)


def _month(year: int, month: int) -> stats_period.Period:
    first = date(year, month, 1)
    return stats_period.of_days(first, stats_period.first_of_next(first) - timedelta(days=1), nb.TODAY, 0)


def _n(shelf, session, key: str, period=None, **narrow) -> int:  # noqa: ANN001
    return stats_book.value(stats_book.THINGS[key], stats_book.items(shelf, session, key, period, Narrow(**narrow)))


def test_a_count_of_everything_leaves_out_private_archived_binned_drafts_and_blanks(shelf, session):
    assert _n(shelf, session, "notes") == len(nb.NOTES)
    assert _n(shelf, session, "links") == len(nb.LINKS)
    assert _n(shelf, session, "reminders") == len(nb.REMINDERS)
    assert _n(shelf, session, "documents") == len(nb.DOCUMENTS)
    assert _n(shelf, session, "storage") == sum(size for *_, size in nb.PICTURES)
    assert shelf.archived == 1


@pytest.mark.parametrize("key", sorted(stats_book.THINGS))
def test_nothing_private_is_listed_or_named(shelf, session, key):
    listed = repr(stats_book.items(shelf, session, key))
    assert not [word for word in nb.SECRETS if word in listed]


def test_nothing_private_can_be_found_by_a_word_it_holds(shelf, session):
    assert _n(shelf, session, "notes", word="zinfandel") == 0
    assert _n(shelf, session, "notes", word="tomato") == len(nb.notes(says="tomato"))


@pytest.mark.parametrize(("year", "month"), [(2025, 6), (2026, 6), (2026, 7), (2026, 10)])
def test_a_month_is_the_persons_month(shelf, session, year, month):
    """23:00 on 30 June and midnight on 1 July in Sydney are both 30 June in UTC."""
    mine = nb.notes(keep=lambda n: (n.at.year, n.at.month) == (year, month))
    assert _n(shelf, session, "notes", _month(year, month)) == len(mine)
    assert _n(shelf, session, "words", _month(year, month)) == nb.words(mine)


def test_the_narrowings_keep_to_what_they_name(shelf, session):
    for narrow, mine in (
        ({"category": "Garden"}, nb.notes(category="Garden")),
        ({"tag": "idea"}, nb.notes(tag="idea")),
        ({"name": "Priya"}, nb.notes(keep=lambda n: "Priya" in n.names)),
        ({"weekdays": (5, 6)}, nb.notes(keep=lambda n: n.at.weekday() > 4)),
        ({"hours": tuple(range(12))}, nb.notes(keep=lambda n: n.at.hour < 12)),
        ({"category": "Garden", "tag": "idea"}, nb.notes(category="Garden", tag="idea")),
    ):
        assert _n(shelf, session, "notes", **narrow) == len(mine), narrow


def test_a_reminder_is_late_from_the_day_after_it_was_due(shelf, session):
    done = [r for r in nb.REMINDERS if r.done]
    assert _n(shelf, session, "reminders_late") == sum(r.done.date() > r.due.date() for r in done)
    assert _n(shelf, session, "reminders_on_time") == sum(r.done.date() <= r.due.date() for r in done)
    assert _n(shelf, session, "reminders_overdue") == sum(not r.done and r.due < nb.NOW for r in nb.REMINDERS)


def test_an_edit_adds_words_on_its_own_day_and_a_trim_adds_none(shelf, session):
    from tessellate.core.database import Entry, EntryRevision, utcnow

    note = session.get(Entry, stats_book.items(shelf, session, "notes")[0].id)
    before = note.content
    note.content = before + " five more words are here"
    session.add(EntryRevision(entry_id=note.id, content=before, created_at=utcnow() - timedelta(days=1)))
    session.commit()
    again = stats_book.book(session, nb.NOW)
    yesterday = stats_period.of_days(nb.TODAY - timedelta(days=1), nb.TODAY - timedelta(days=1), nb.TODAY, 0)
    assert again is not shelf
    assert (_n(again, session, "edited", yesterday), _n(again, session, "words_added", yesterday)) == (1, 5)
    assert _n(again, session, "words_added", _month(2026, 9)) == 0


def test_the_lists_are_read_once_until_something_is_written(shelf, session):
    from tessellate.core.database import Entry

    assert stats_book.book(session, nb.NOW + timedelta(minutes=5)) is shelf
    session.add(Entry(content="a new thought"))
    session.commit()
    assert _n(stats_book.book(session, nb.NOW), session, "notes") == len(nb.NOTES) + 1


def test_a_reminder_falls_due_without_a_write(shelf, session):
    later = nb.NOW.replace(day=16, hour=10)
    then = stats_book.book(session, later)
    assert _n(then, session, "reminders_overdue") == _n(shelf, session, "reminders_overdue") + 1


# --- the stretches of days --------------------------------------------------------

TODAY = nb.TODAY


def test_this_week_is_set_against_the_same_days_of_last_week():
    week = stats_period.named("week", TODAY, 0)
    assert (week.first, week.last) == (date(2026, 10, 12), TODAY)
    before = week.before()
    assert (before.first, before.last) == (date(2026, 10, 5), date(2026, 10, 7))
    assert before.days == week.days


def test_a_whole_month_is_set_against_a_whole_month_and_part_of_one_against_the_same_days():
    june = _month(2026, 6)
    assert (june.before().first, june.before().last) == (date(2026, 5, 1), date(2026, 5, 31))
    now = stats_period.named("month", TODAY, 0)
    assert (now.before().first, now.before().last) == (date(2026, 9, 1), date(2026, 9, 14))


def test_the_same_days_of_a_shorter_month_stop_at_its_end():
    march = stats_period.named("month", date(2026, 3, 30), 0)
    assert march.before().last == date(2026, 2, 28)


def test_the_whole_notebook_has_nothing_before_it_and_holds_a_day_to_come():
    everything = stats_period.named("all", TODAY, 0)
    assert everything.before() is None
    assert everything.holds(TODAY + timedelta(days=40)) and everything.holds(None)
    assert not replace(everything, grain="").holds(TODAY + timedelta(days=40))


@pytest.mark.parametrize("first_day", [0, 6])
def test_a_week_starts_on_the_persons_first_day(first_day):
    assert stats_period.named("week", TODAY, first_day).first.weekday() == first_day


def test_a_range_the_wrong_way_round_is_read_the_right_way():
    a, b = date(2026, 6, 9), date(2026, 3, 2)
    period = stats_period.named("range", TODAY, 0, a, b)
    assert (period.first, period.last) == (b, a)


def test_a_person_is_mentioned_where_the_page_counts_them(shelf, session):
    """A note can mention a person by another name; the page counted it and the ask box said none did (blind test)."""
    from tessellate.core.database import EntityMention, Entry

    lena = session.query(EntityMention).filter(EntityMention.entry_id.in_(shelf.saying("Lena", session))).first()
    other = session.query(Entry).filter(Entry.content.contains("Page 1\n")).one()
    assert other.id not in shelf.saying("Lena", session)
    before = len(shelf.saying("Lena", session))
    session.add(EntityMention(entity_id=lena.entity_id, entry_id=other.id))
    session.commit()
    now = stats_book.book(session, nb.NOW)
    assert len(now.saying("lena", session)) == before + 1 and now.called("Lena", session) and now.written("lena", session) == "Lena"


def test_a_sealed_note_leaves_no_title_in_the_kept_book(session):
    from tessellate.core.database import Entry

    note = Entry(content="A plain title\n\nand its words")
    session.add(note)
    session.commit()
    stats_book.book(session, SUITE_NOW)
    assert len(stats_book._BOOKS) == 1
    note.is_private = True
    session.commit()
    assert len(stats_book._BOOKS) == 0
