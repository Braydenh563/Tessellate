"""An entity room's Dates (L-general-10652): what is coming first, then the latest gone, and the vague last. The list was
the oldest twenty, so "before Monday" of years ago stood first and next week's visit might not be in it at all."""

from __future__ import annotations

from datetime import datetime, timedelta

from tests._app_js import frontend_text
from tessellate.core import clock
from tessellate.core.database import Entity, EntityMention, EntryDate


def _room(client, session, rows):
    note = client.post("/entries", json={"content": "# Visits\n\nMara Quill came by."}).json()
    entity = Entity(name="Mara Quill", kind="person")
    session.add(entity)
    session.flush()
    session.add(EntityMention(entity_id=entity.id, entry_id=note["id"]))
    today = datetime.combine(clock.today(), datetime.min.time())
    for phrase, days, precision, *until in rows:
        ends = today + timedelta(days=until[0]) if until else None
        session.add(EntryDate(entry_id=note["id"], phrase=phrase, at=today + timedelta(days=days), precision=precision, until=ends))
    session.commit()
    return client.get(f"/entities/{entity.id}").json()


def test_what_is_coming_is_first_and_the_vague_is_last(client, session):
    page = _room(
        client,
        session,
        [
            ("before Monday", -900, "week"), ("long ago", -800, "day"), ("last Friday", -4, "day"), ("next week", 5, "week"),
            ("in ten days", 10, "day"), ("today at 3", 0, "minute"), ("the trip", -2, "range", 3),
        ],
    )
    assert [d["phrase"] for d in page["dates"]] == [
        "the trip", "today at 3", "in ten days", "last Friday", "long ago", "next week", "before Monday",
    ]


def test_a_long_past_does_not_push_out_what_is_coming(client, session):
    page = _room(client, session, [(f"old {n}", -400 + n, "day") for n in range(40)] + [("the visit", 7, "day")])
    assert page["dates"][0]["phrase"] == "the visit" and page["dates"][1]["phrase"] == "old 39"
    assert page["dates_total"] == 41 and len(page["dates"]) == 20


def test_a_date_is_said_as_the_card_says_it_and_opens_its_note():
    js = frontend_text("entity-page.js")
    row = js[js.index("const entityDateRow =") :].split("\n  };\n", 1)[0]
    assert "clockOptions.named(" in row and "entityNoteButton(date.entry_id, said" in row
    assert "page.dates.map(entityDateRow), page.dates_total" in js
