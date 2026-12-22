"""A made-up notebook for the Statistics page's counting tests, and plain counters over it (owner, 2026-12-22).

The rows below are the truth: `add` writes them to a database, and `notes(...)` counts them with nothing of the app's,
so a test's expected number never comes from the code it is testing. The clock is `NOW`, a Wednesday in Sydney, eleven
hours ahead of UTC: a count made on the UTC day is wrong here.

Not named `test_*.py` on purpose, as `_app_js.py`."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import text

ZONE = ZoneInfo("Australia/Sydney")
NOW = datetime(2026, 10, 14, 15, 0, tzinfo=ZONE)
TODAY = NOW.date()


class Note(NamedTuple):
    at: datetime
    category: str
    tags: tuple[str, ...]
    words: int
    says: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    ticked: int = 0
    open: int = 0


def _at(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H").replace(tzinfo=ZONE)


#: when, category, tags, words, what it says, who it names, ticked and open boxes.
NOTES = [
    Note(_at(when), category, tuple(tags.split()), words, tuple(says.split()), tuple(names.split()), ticked, left)
    for when, category, tags, words, says, names, ticked, left in [
        ("2025-06-10 09", "Travel", "trip", 40, "lisbon", "", 0, 0),
        ("2025-06-21 20", "Travel", "trip idea", 25, "lisbon train", "Lena", 0, 0),
        ("2025-11-03 08", "Home", "", 12, "kettle", "", 1, 2),
        ("2026-01-05 07", "Work", "budget", 60, "budget", "Priya", 0, 0),
        ("2026-01-05 21", "Garden", "seeds", 18, "tomato", "", 0, 0),
        ("2026-02-14 10", "Reading", "idea", 33, "paint", "", 0, 1),
        ("2026-03-02 09", "Work", "budget", 71, "budget invoice", "Priya", 0, 0),
        ("2026-03-08 11", "Garden", "seeds", 22, "tomato soil", "", 2, 0),
        ("2026-03-19 22", "Reading", "book", 90, "chapter", "", 0, 0),
        ("2026-04-11 09", "Garden", "seeds idea", 15, "soil", "", 0, 0),
        ("2026-05-04 08", "Work", "meeting", 44, "invoice", "Tom", 0, 3),
        ("2026-05-23 16", "Reading", "book", 130, "chapter essay", "", 0, 0),
        ("2026-06-01 09", "Work", "meeting", 50, "budget", "Priya Tom", 0, 0),
        ("2026-06-02 09", "Work", "", 28, "letter", "", 0, 0),
        ("2026-06-03 21", "Garden", "seeds", 31, "tomato", "", 0, 0),
        ("2026-06-13 10", "Travel", "trip", 64, "train ticket", "Lena", 0, 1),
        ("2026-06-14 18", "Travel", "trip", 58, "lisbon", "Lena", 0, 0),
        ("2026-06-30 23", "Home", "", 9, "kettle", "", 0, 0),
        ("2026-07-01 00", "Home", "", 11, "paint", "", 0, 0),
        ("2026-07-07 09", "Work", "budget", 82, "budget", "Priya", 0, 0),
        ("2026-07-18 13", "Garden", "seeds", 20, "soil", "", 0, 0),
        ("2026-07-19 13", "Garden", "", 17, "river", "", 0, 0),
        ("2026-08-04 08", "Work", "meeting", 39, "letter", "Tom", 0, 0),
        ("2026-08-22 09", "Reading", "book", 210, "chapter", "", 0, 0),
        ("2026-09-03 09", "Work", "budget", 47, "invoice", "", 0, 0),
        ("2026-09-07 07", "Garden", "seeds", 26, "tomato", "", 0, 0),
        ("2026-09-08 07", "Garden", "seeds", 24, "tomato", "", 0, 0),
        ("2026-09-09 07", "Garden", "seeds idea", 21, "soil", "", 0, 0),
        ("2026-09-10 07", "Garden", "", 19, "river", "", 0, 0),
        ("2026-09-12 14", "Travel", "trip", 73, "ticket", "Lena", 0, 0),
        ("2026-09-29 20", "Reading", "book", 55, "essay", "", 0, 0),
        ("2026-10-02 09", "Work", "meeting", 36, "budget", "Tom", 0, 0),
        ("2026-10-05 09", "Work", "", 41, "letter", "", 0, 0),
        ("2026-10-06 08", "Work", "budget", 53, "invoice", "Priya", 1, 1),
        ("2026-10-07 19", "Home", "idea", 14, "paint", "", 0, 0),
        ("2026-10-09 09", "Garden", "seeds", 27, "tomato", "", 0, 0),
        ("2026-10-11 10", "Travel", "trip idea", 62, "train", "", 0, 0),
        ("2026-10-12 09", "Work", "meeting", 48, "budget", "Priya", 0, 0),
        ("2026-10-13 07", "Garden", "seeds", 16, "soil", "", 0, 0),
        ("2026-10-13 21", "Reading", "book", 77, "chapter", "", 0, 0),
        ("2026-10-14 08", "Work", "budget", 38, "invoice", "Tom", 0, 2),
    ]
]


class Task(NamedTuple):
    made: datetime
    due: datetime
    done: datetime | None


REMINDERS = [
    Task(_at(made), _at(due), _at(done) if done else None)
    for made, due, done in [
        ("2026-05-20 09", "2026-06-01 09", "2026-06-01 20"),
        ("2026-05-28 09", "2026-06-10 09", "2026-06-09 08"),
        ("2026-06-02 09", "2026-06-20 09", "2026-06-24 08"),
        ("2026-07-01 09", "2026-07-15 09", "2026-07-15 09"),
        ("2026-09-20 09", "2026-10-05 09", "2026-10-06 10"),
        ("2026-09-25 09", "2026-10-07 09", "2026-10-07 07"),
        ("2026-10-01 09", "2026-10-12 09", "2026-10-13 09"),
        ("2026-10-02 09", "2026-10-08 09", None),
        ("2026-10-10 09", "2026-10-13 09", None),
        ("2026-10-12 09", "2026-10-16 09", None),
        ("2026-10-13 09", "2026-11-02 09", None),
    ]
]
#: The links, as places in NOTES, and when each was made.
LINKS = [(0, 1, "2025-06-21 21"), (3, 6, "2026-03-02 10"), (12, 19, "2026-07-07 10"), (15, 16, "2026-06-14 19"), (16, 1, "2026-06-14 19"), (37, 40, "2026-10-14 09")]
DOCUMENTS = ["2026-02-01 09", "2026-06-05 09", "2026-10-03 09"]
CODE = ["2026-06-06 09", "2026-10-08 09"]
BOARDS = ["2026-04-01 09", "2026-10-10 09"]
MAPS = ["2026-07-02 09"]
PICTURES = [("2026-06-13 11", 15, 300_000), ("2026-09-12 15", 29, 500_000), ("2026-10-11 11", 36, 200_000)]
GOALS_DONE = ["2026-08-30 09"]


def notes(first: str | None = None, last: str | None = None, *, category: str = "", tag: str = "", says: str = "", keep=None) -> list[Note]:  # noqa: ANN001
    """The rows between two days, both in it, by plain comparison."""
    lo, hi = (date.fromisoformat(d) if d else None for d in (first, last or first))
    return [
        n for n in NOTES
        if (lo is None or lo <= n.at.date() <= hi) and (not category or n.category == category)
        and (not tag or tag in n.tags) and (not says or says in n.says) and (keep is None or keep(n))
    ]


def words(rows: list[Note]) -> int:
    return sum(n.words for n in rows)


def _utc(at: datetime) -> datetime:
    return at.astimezone(timezone.utc)


def add(session) -> None:  # noqa: ANN001
    """Write the notebook, with things beside it that no count may include: private, archived, binned, a draft."""
    from tessellate.core.database import Attachment, Category, Entity, EntityMention, Entry, EntryLink, Goal, Reminder
    from tessellate.core.database_models_more import Document

    categories = {name: Category(name=name) for name in dict.fromkeys(n.category for n in NOTES)}
    people = {name: Entity(name=name, kind="person") for n in NOTES for name in n.names}
    session.add_all([*categories.values(), *people.values()])
    session.flush()
    made = []
    for i, n in enumerate(NOTES):
        said = [*n.says, *n.names]
        body = " ".join([*said, *["word"] * (n.words - len(said) - 1 * (n.ticked + n.open))])
        boxes = "".join(["\n- [x] done"] * n.ticked + ["\n- [ ] left"] * n.open)
        made.append(Entry(
            content=f"# Page {i + 1}\n\n{body}{boxes}", tags=json.dumps(n.tags), category_id=categories[n.category].id,
            created_at=_utc(n.at), updated_at=_utc(n.at),
        ))
    session.add_all(made)
    session.flush()
    for n, entry in zip(NOTES, made, strict=True):
        session.add_all(EntityMention(entity_id=people[name].id, entry_id=entry.id) for name in n.names)
    session.add_all(EntryLink(source_entry_id=made[a].id, target_entry_id=made[b].id, created_at=_utc(_at(at))) for a, b, at in LINKS)
    session.add_all(
        Reminder(text=f"Call {i}", created_at=_utc(r.made), due_at=_utc(r.due), done=r.done is not None, done_at=_utc(r.done) if r.done else None)
        for i, r in enumerate(REMINDERS)
    )
    session.add_all(Document(title=f"Report {i}", content="a report", file_type="md", created_at=_utc(_at(at))) for i, at in enumerate(DOCUMENTS))
    session.add_all(Document(title=f"tool{i}.py", content="x = 1", file_type="py", created_at=_utc(_at(at))) for i, at in enumerate(CODE))
    session.add_all(Entry(content=f"Board {i}", is_board=True, created_at=_utc(_at(at))) for i, at in enumerate(BOARDS))
    session.add_all(Entry(content=f"Map {i}", is_board=True, board_settings='{"type": "map"}', created_at=_utc(_at(at))) for i, at in enumerate(MAPS))
    session.add_all(
        Attachment(entry_id=made[note].id, filename=f"p{i}.png", stored_name=f"p{i}.png", mime="image/png", size=size, created_at=_utc(_at(at)))
        for i, (at, note, size) in enumerate(PICTURES)
    )
    session.add_all(Goal(title="Paint the shed", done_at=_utc(_at(at)), created_at=_utc(_at(at) - timedelta(days=40))) for at in GOALS_DONE)
    session.add(Goal(title="Read twelve books", created_at=_utc(_at("2026-09-01 09"))))
    _hidden(session, categories["Work"].id, made[0].id)
    session.commit()


#: Every word of these is a leak: no figure, name or answer may hold one.
SECRETS = ("Zanzibar", "zinfandel", "Zelda")


def _hidden(session, category: int, linked: int) -> None:  # noqa: ANN001
    from tessellate.core.database import Attachment, Entity, EntityMention, Entry, EntryLink, Reminder
    from tessellate.core.database_models_more import Document

    at = _utc(_at("2026-10-13 10"))
    private = Entry(content="# Zanzibar\n\nzinfandel tomato budget", tags='["zinfandel"]', category_id=category, created_at=at)
    plan = Document(title="Zanzibar plan", content="zinfandel", file_type="md", created_at=at)
    session.add_all([
        private,
        Entry(content="# Old\n\ntomato", tags='["seeds"]', category_id=category, archived_at=at, created_at=at),
        Entry(content="# Gone\n\ntomato", tags="[]", category_id=category, is_deleted=True, deleted_at=at, created_at=at),
        Entry(content="half a thought", is_draft=True, created_at=at),
        Entry(content="   ", created_at=at),
        plan,
    ])
    who = Entity(name="Zelda", kind="person")
    session.add(who)
    session.flush()
    session.add_all([
        EntityMention(entity_id=who.id, entry_id=private.id),
        EntryLink(source_entry_id=private.id, target_entry_id=linked, created_at=at),
        Attachment(entry_id=private.id, filename="Zanzibar.png", stored_name="z.png", mime="image/png", size=9_000_000, created_at=at),
        Reminder(text="Zanzibar", entry_id=private.id, due_at=at, done=True, done_at=at, created_at=at),
    ])
    session.flush()
    #: Marked in SQL: the app's own write would seal the words, and a leak of sealed words is no test of a leak.
    session.execute(text("UPDATE entries SET is_private = 1 WHERE id = :id"), {"id": private.id})
    session.execute(text("UPDATE documents SET is_private = 1 WHERE id = :id"), {"id": plan.id})
