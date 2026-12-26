"""Characterisation of routes_entities.entity_page (complexity seed L-world-class-916): the mention rows (newest
first, marked or loosely named), the related names by shared notes, the resolved dates, the first and last seen,
and the 404 for a name no visible note says. Dates are set by hand."""

from __future__ import annotations

from datetime import datetime

from tessellate.core.database import Entity, EntityMention, Entry, EntryDate


def _note(session, text, when, *, private=False):
    entry = Entry(content=text, ai_confidence=0, is_private=private)
    session.add(entry)
    session.flush()
    entry.created_at = entry.updated_at = when
    return entry


def _entity(session, name, *entries, kind=None, aliases=None):
    entity = Entity(name=name, kind=kind, aliases=aliases)
    session.add(entity)
    session.flush()
    for entry in entries:
        session.add(EntityMention(entity_id=entity.id, entry_id=entry.id))
    session.commit()
    return entity.id


def test_mentions_are_newest_first_marked_at_the_longest_name_or_loose(client, session):
    old = _note(session, "Met Sam Lee at the studio. Good talk.", datetime(2026, 1, 5, 9))
    new = _note(session, "Sam is bringing clay", datetime(2026, 3, 5, 9))
    loose = _note(session, "Nothing here says the name", datetime(2026, 2, 5, 9))
    sam = _entity(session, "Sam Lee", old, new, loose, kind="person", aliases=["Sam"])
    page = client.get(f"/entities/{sam}").json()
    assert [m["id"] for m in page["mentions"]] == [new.id, loose.id, old.id]
    by_id = {m["id"]: m for m in page["mentions"]}
    old_row = by_id[old.id]
    assert old_row["context"][old_row["hit_start"] : old_row["hit_end"]] == "Sam Lee"
    new_row = by_id[new.id]
    assert new_row["context"][new_row["hit_start"] : new_row["hit_end"]] == "Sam"
    assert by_id[loose.id]["context"] == "Nothing here says the name" and (by_id[loose.id]["hit_start"], by_id[loose.id]["hit_end"]) == (0, 0)
    #: The app's one reader of a note's name (study.title_of), so a note is called the same here as in the notes list.
    assert old_row["kind"] == "note" and old_row["title"] == "Met Sam Lee at the studio"
    assert old_row["created_at"].startswith("2026-01-05")


def test_related_names_count_shared_notes_and_skip_the_entity_itself(client, session):
    one = _note(session, "Sam Lee and Kiln two", datetime(2026, 1, 5, 9))
    two = _note(session, "Sam Lee and Kiln two again", datetime(2026, 1, 6, 9))
    three = _note(session, "Sam Lee and Mara", datetime(2026, 1, 7, 9))
    sam = _entity(session, "Sam Lee", one, two, three, kind="person")
    kiln = _entity(session, "Kiln two", one, two, kind="thing")
    mara = _entity(session, "Mara", three, kind="person")
    page = client.get(f"/entities/{sam}").json()
    assert [(r["id"], r["notes"]) for r in page["related"]] == [(kiln, 2), (mara, 1)]
    assert page["notes"] == 3 and page["name"] == "Sam Lee"


def test_a_merged_name_is_not_related(client, session):
    one = _note(session, "Sam Lee and Kiln two", datetime(2026, 1, 5, 9))
    sam = _entity(session, "Sam Lee", one)
    kiln = _entity(session, "Kiln two", one)
    session.get(Entity, kiln).merged_into = sam
    session.commit()
    assert client.get(f"/entities/{sam}").json()["related"] == []


def test_dates_and_first_and_last_seen(client, session):
    one = _note(session, "Sam Lee on Friday", datetime(2026, 1, 5, 9))
    two = _note(session, "Sam Lee later", datetime(2026, 4, 6, 9))
    session.add(EntryDate(entry_id=one.id, phrase="Friday", at=datetime(2026, 1, 9), precision="day"))
    sam = _entity(session, "Sam Lee", one, two)
    page = client.get(f"/entities/{sam}").json()
    assert page["dates"] == [{"entry_id": one.id, "phrase": "Friday", "at": "2026-01-09T00:00:00+00:00", "precision": "day"}]
    assert page["first_seen"].startswith("2026-01-05") and page["last_seen"].startswith("2026-04-06")
    assert {"open_items", "timeline", "links", "claims", "changes", "found_by"} <= set(page)


def test_a_name_only_private_notes_say_is_not_found(client, session):
    secret = _note(session, "Sam Lee in private", datetime(2026, 1, 5, 9), private=True)
    sam = _entity(session, "Sam Lee", secret)
    response = client.get(f"/entities/{sam}")
    assert response.status_code == 404 and response.json()["detail"] == "That name could not be found."
