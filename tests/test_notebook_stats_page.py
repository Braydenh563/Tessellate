"""`GET /statistics` in one call: the counts of a small notebook made row by row (UI_MODERNISATION statistics rows 1 and
2; the page over a stretch of days, 2026-12-22, is `test_stats_page_1222.py`).

Exact, like the chat's statistics: every figure is a count of rows, so a test that accepted "about right" would test
nothing."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from tessellate.ai import stats_page, stats_period
from tessellate.core import deps
from tessellate.core.database import Category, Entry, EntryLink, EntryRevision, Reminder

#: A Wednesday, so this week has two days before it and last week is whole.
NOW = datetime(2026, 10, 14, 15, 0, tzinfo=timezone.utc)
MONDAY = datetime(2026, 10, 12, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def session(client):  # noqa: ARG001 - the client makes the database
    with deps.get_db().session() as session:
        yield session


def _note(session, content, tags=(), created=NOW, private=False, **fields):
    entry = Entry(content=content, tags=json.dumps(list(tags)), created_at=created, **fields)
    session.add(entry)
    session.flush()
    entry.is_private = private
    return entry


def _page(session, key="all", **days) -> dict:
    session.commit()
    return stats_page.page(session, NOW, stats_period.named(key, NOW.date(), 0, **days), 0)


def _figures(page: dict) -> dict[str, tuple[int, int | None]]:
    """Every figure on the page by its key: (now, before)."""
    listed = page["headline"] + [one for section in page["sections"] for one in section["figures"]]
    return {one["key"]: (one["value"], one["before"]) for one in listed}


def _chart(page: dict, key: str) -> dict[str, int]:
    return next({row["label"]: row["value"] for row in c["rows"]} for s in page["sections"] for c in s["charts"] if c["key"] == key)


def test_the_page_counts_the_notebook(session):
    a = _note(session, "one two three", ["work", "idea"])
    b = _note(session, "four five", ["work"])
    _note(session, "six")
    session.add(EntryLink(source_entry_id=a.id, target_entry_id=b.id))
    session.add(Category(name="Projects"))
    now = {key: value for key, (value, _) in _figures(_page(session)).items()}
    assert {key: now[key] for key in ("notes", "words", "tags", "links", "linked", "unlinked")} == {"notes": 3, "words": 6, "tags": 2, "links": 1, "linked": 2, "unlinked": 1}
    assert now["categories"] == 1  # the ones notes are in: an empty "Projects" is not written in


def test_a_year_is_drawn_by_month_with_the_empty_ones(session):
    _note(session, "march", created=datetime(2026, 3, 9, tzinfo=timezone.utc))
    _note(session, "october", created=datetime(2026, 10, 2, tzinfo=timezone.utc))
    _note(session, "last year", created=datetime(2025, 9, 2, tzinfo=timezone.utc))
    months = _chart(_page(session, "year"), "notes-month")
    assert list(months) == [f"2026-{month:02}" for month in range(1, 11)]
    assert months["2026-03"] == months["2026-10"] == 1 and sum(months.values()) == 2


def test_all_of_it_is_drawn_from_the_first_note(session):
    for at in (datetime(2024, 5, 9), datetime(2026, 3, 9), datetime(2026, 10, 2)):
        _note(session, "one", created=at.replace(tzinfo=timezone.utc))
    months = _chart(_page(session), "notes-month")
    assert next(iter(months)) == "2024-05" and list(months)[-1] == "2026-10"
    assert len(months) == 30 and sum(months.values()) == 3


def test_reminders_made_done_late_and_open(session):
    session.add_all([
        Reminder(text="late", due_at=NOW - timedelta(days=1), created_at=NOW),
        Reminder(text="soon", due_at=NOW + timedelta(days=1), created_at=NOW),
        Reminder(text="done", due_at=NOW - timedelta(days=2), created_at=NOW, done=True),
    ])
    now = {key: value for key, (value, _) in _figures(_page(session)).items()}
    assert (now["reminders"], now["reminders_done"], now["reminders_overdue"], now["reminders_open"]) == (3, 1, 1, 2)


def test_ticking_a_reminder_stamps_when_and_unticking_clears_it(session):
    reminder = Reminder(text="x", due_at=NOW)
    session.add(reminder)
    session.commit()
    assert reminder.done_at is None
    reminder.done = True
    assert reminder.done_at is not None
    reminder.done = False
    assert reminder.done_at is None


def test_this_week_is_set_against_the_same_days_of_last(session):
    """Two days of a week against seven was the owner's report (2026-12-22): Monday to Wednesday is set against Monday
    to Wednesday, and the page says those are the days."""
    _note(session, "a b c", created=MONDAY)
    _note(session, "d e", created=MONDAY - timedelta(days=3))  # last Friday: not one of the same days
    _note(session, "f", created=MONDAY - timedelta(days=6))
    _note(session, "too old", created=MONDAY - timedelta(days=9))
    ticked = Reminder(text="t", due_at=NOW)
    session.add(ticked)
    session.flush()
    ticked.done = True
    ticked.done_at = MONDAY - timedelta(days=7)
    page = _page(session, "week")
    found = _figures(page)
    assert (page["period"]["from"], page["period"]["to"], page["period"]["against"]) == ("2026-10-12", "2026-10-14", "the same days last week")
    assert (found["notes"], found["words"], found["reminders_done"]) == ((1, 1), (3, 1), (0, 1))


def test_binned_private_and_archived_notes_are_not_counted(session):
    """What was counted here before: every note, private and archived too (INBOX 1439), as the lists are counted. The page
    is what is counted *in* them, and a private note's existence is not said (owner, 2026-12-22)."""
    _note(session, "seen")
    _note(session, "private words here", private=True)
    _note(session, "binned", deleted_at=NOW)
    _note(session, "put away", archived_at=NOW)
    page = _page(session)
    found = _figures(page)
    assert (found["notes"][0], found["words"][0], page["archived"]) == (1, 1, 1)
    assert "private" not in json.dumps(page)


def test_a_link_to_a_note_that_is_not_counted_is_not_a_link_on_the_page(session):
    """INBOX 1280: the count of links is the links between notes that are counted, so it cannot say a hidden note is
    joined to anything."""
    a, b, c = (_note(session, f"seen {n}") for n in range(3))
    hidden = _note(session, "private words", private=True)
    gone = _note(session, "binned", deleted_at=NOW)
    pairs = ((a, b), (a, hidden), (gone, b), (hidden, c))
    session.add_all([EntryLink(source_entry_id=x.id, target_entry_id=y.id) for x, y in pairs])
    found = _figures(_page(session))
    assert (found["notes"][0], found["links"][0], found["unlinked"][0]) == (3, 1, 1)


def test_the_route_answers_in_one_call_with_the_usage_rows(client):
    client.post("/usage", json={"features": ["tab:chat", "tab:chat", "palette:undo"]})
    client.post("/entries", json={"content": "hello there"})
    body = client.get("/statistics").json()
    assert set(body) == {"as_of", "period", "say", "headline", "sections", "archived", "ask", "usage"}
    assert body["headline"][0]["value"] == 1
    assert {f["name"]: f["count"] for f in body["usage"]["features"]}["tab:chat"] == 2
    assert (body["usage"]["uses"], body["usage"]["unused_days"]) == (3, 90)
    assert body["usage"]["since"]


def test_the_first_day_follows_the_choice_then_the_locale_then_monday(client):
    def starts() -> int:
        return date.fromisoformat(client.get("/statistics?period=week").json()["period"]["from"]).weekday()

    assert starts() == 0
    client.put("/preferences", json={"week_start_locale": 6})
    assert starts() == 6
    client.put("/preferences", json={"week_start": "saturday"})
    assert starts() == 5
    saved = client.put("/preferences", json={"week_start": "friday"})
    assert saved.status_code == 422


def test_words_added_to_older_notes_by_edits_are_counted_apart(session):
    """Ledger 1525: the week's edits to notes made before it, read from the revisions."""
    old = _note(session, "one two three", created=MONDAY - timedelta(days=30))
    old.content = "one two three four five six seven"
    session.add(EntryRevision(entry_id=old.id, content="one two three", created_at=MONDAY - timedelta(days=6)))
    session.add(EntryRevision(entry_id=old.id, content="one two three four five", created_at=MONDAY))
    # The edit made in the week (five words to seven) added two; the one made last week is last week's.
    assert _figures(_page(session, "week"))["words_added"] == (2, 2)
