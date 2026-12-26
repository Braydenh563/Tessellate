"""A room: everything about one name on one page (L-general-8505), gathered by the words, with no model.

The page of a person, place, project, organisation or thing (`api/routes_entities.py`) said only what the mentions a
model had made led to, so a project's documents, boards and recordings were not on it, and with no model nothing was.
Here its notes are the mentioned ones and every other that says the name, and beside them stand the promises,
questions, reminders, documents, boards, recordings, goals and saved links that say it or hang on those notes. Everything is read under
the same rule as the notes: nothing private, binned or half written lends a word."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import promises, questions
from tessellate.ai.study import note_title
from tessellate.core import clock
from tessellate.core.config import ConfigManager
from tessellate.core.database import Entity
from tessellate.entry import name_matching, name_sources, names_let_go, people, people_names
from tessellate.entry.manager import log_action
from tessellate.repo import entities as entities_repo
from tessellate.repo import recordings as recordings_repo
from tessellate.repo import references as references_repo

Reads = Callable[[str | None], bool]

#: Rows of each part; a part says how many there are when it holds more.
MOST = 30
#: Opened again inside this long it is the same look, so what was new stays marked while the page is worked in.
ONE_LOOK = timedelta(minutes=30)
#: When each room was last looked at, `{entity id: [new since, last looked]}`; the oldest looks go first.
LOOKED = "rooms_looked"
MOST_LOOKED = 400


def reader(session: Session, entity: Entity) -> tuple[people.Holds, Reads]:
    """How this name is looked for: what a database can search by, and whether a text says it (`people.readers`)."""
    return people.readers(session)(entity)


def saying(session: Session, holds: people.Holds, says: Reads) -> set[int]:
    """The notes that say the name, whether or not anything has read them for names."""
    return {i for i, text in references_repo.notes_saying(session, holds.patterns()) if says(text)}


def note_ids(session: Session, entity: Entity, holds: people.Holds, says: Reads, visible: set[int]) -> list[int]:
    """The notes of a room: linked to the name or saying it. A name with no page yet has only the ones saying it."""
    linked = set(entities_repo.note_ids_naming(session, entity.id)) if entity.id else set()
    return sorted((linked | saying(session, holds, says)) & visible)


def _recordings(session: Session, holds: people.Holds, says: Reads, note_ids: set[int]) -> list[dict]:
    rows = recordings_repo.about(session, holds.names, note_ids)
    #: What was said is kept as JSON, and the names of its keys ("text", "speaker") are nobody's words.
    kept = [r for r in rows if r.entry_id in note_ids or says(r.title) or says(recordings_repo.spoken(r))]
    return [
        {
            "kind": "recording", "id": r.id, "title": r.title or "Untitled recording", "at": r.created_at.isoformat(),
            "duration_ms": r.duration_ms, "added": r.created_at, "changed": r.created_at,
        }
        for r in kept
    ]


def _promises(session: Session, says: Reads, person: str | None, states: tuple[str, ...] = ("open", "quiet")) -> list[dict]:
    """The open and the quiet ones made to or by this person, or whose own sentence says the name."""
    book = promises.ledger(session)
    key = book.people.key(person) if person else None
    return [
        {**book.as_json(p), "state": state}
        for state in states
        for p in book.of(state)
        if (key and key in p.owing) or any(says(said.line.quote) for said in p.said)
    ]


def promises_kept(session: Session, says: Reads, person: str | None, since: datetime) -> list[dict]:
    """The promises the person ticked off themselves since then, as rows of "Done lately"; one a note settled has its note."""
    return [
        {"kind": "promise", "id": p["id"], "entry_id": p["said"][-1]["entry_id"], "text": p["what"], "at": p["settled"]["at"]}
        for p in _promises(session, says, person, ("settled",))
        if (p["settled"] or {}).get("by") == "you" and clock.aware_utc(datetime.fromisoformat(p["settled"]["at"])) >= since
    ]


def _questions(session: Session, says: Reads, note_ids: set[int], every: bool) -> list[dict]:
    """The open questions its notes ask; about a person, only the ones naming them."""
    rows = questions.listing(session, state="open", limit=1000)["items"]
    return [q for q in rows if says(q["text"]) or (every and q["entry_id"] in note_ids)]


def gather(session: Session, entity: Entity, note_ids: set[int], holds: people.Holds, says: Reads) -> dict:
    """The parts of the room that are not its notes, each `{items, total}`, with the rows' own times left on."""
    person = entity.name if entity.kind == "person" else None
    places = people.elsewhere(session, holds, says)
    parts = {
        "promises": _promises(session, says, person),
        "questions": _questions(session, says, note_ids, person is None),
        "documents": [row for row in places if row["kind"] == "document"],
        "boards": [row for row in places if row["kind"] == "board"],
        "reminders": [row for row in places if row["kind"] == "reminder"],
        "recordings": _recordings(session, holds, says, note_ids),
        "goals": [row for row in places if row["kind"] == "goal"],
        "bookmarks": [row for row in places if row["kind"] == "bookmark"],
    }
    return {name: {"items": rows[:MOST], "total": len(rows)} for name, rows in parts.items()}


def for_name(session: Session, name: str, kind: str | None) -> tuple[Entity | None, set[int], bool]:
    """The room of a name typed by hand and the notes in it: the one that has the name already, or a new one, and whether it
    is new. None for a name nothing says, and nothing is kept of it."""
    entity = people_names.survivor(session, people_names.holder(session, name))
    made = entity is None
    if made:
        entity = entities_repo.make(session, name, kind)
    holds, says = reader(session, entity)
    note_ids = saying(session, holds, says)
    if not note_ids and not any(part["total"] for part in gather(session, entity, set(), holds, says).values()):
        session.rollback()
        return None, set(), False
    name_matching.mention(session, entity.id, dict.fromkeys(note_ids, name_sources.NAME))
    if made:
        log_action(session, names_let_go.EDITED, "entity", entity.id)  # theirs: it outlives the notes that say it
    return entity, note_ids, made


# ---- what is new since the last look ---------------------------------------------------------------------------


def _look(settings: ConfigManager, entity_id: int) -> tuple[datetime | None, datetime | None]:
    try:
        since, last = settings.get_preference(LOOKED, {})[str(entity_id)]
        return datetime.fromisoformat(since) if since else None, datetime.fromisoformat(last)
    except (KeyError, TypeError, ValueError):
        return None, None


def new_since(settings: ConfigManager, entity_id: int) -> datetime | None:
    """What a look now is compared with: the last look, or the one before it while this one goes on. None at first."""
    since, last = _look(settings, entity_id)
    return last if last is not None and clock.utc() - last > ONE_LOOK else since


def looked(settings: ConfigManager, entity_id: int) -> None:
    since = new_since(settings, entity_id)
    kept = {k: v for k, v in (settings.get_preference(LOOKED, {}) or {}).items() if k != str(entity_id)}
    kept[str(entity_id)] = [since.isoformat() if since else None, clock.utc().isoformat()]
    settings.set_preference(LOOKED, dict(list(kept.items())[-MOST_LOOKED:]))


def what_is_new(since: datetime | None, notes: list, parts: dict) -> list[dict]:
    """Everything added or changed after `since`, newest first: `{kind, id, title, at, what}`."""
    if since is None:
        return []
    rows = [
        {"kind": "note", "id": e.id, "title": note_title(e.content, size=80) or "Untitled note", "added": e.created_at, "changed": e.edited_at or e.created_at}
        for e in notes
    ]
    rows += [row for part in parts.values() for row in part["items"] if row.get("added")]
    found = [
        {"kind": r["kind"], "id": r["id"], "title": r["title"], "at": clock.aware_utc(r["changed"]), "what": "added" if clock.aware_utc(r["added"]) > since else "changed"}
        for r in rows
        if clock.aware_utc(r["changed"]) > since
    ]
    found.sort(key=lambda r: r["at"], reverse=True)
    return [{**r, "at": r["at"].isoformat()} for r in found[:MOST]]


def plain(parts: dict) -> dict:
    """The parts as they are sent: without the times `what_is_new` read."""
    return {
        name: {**part, "items": [{k: v for k, v in row.items() if k not in ("added", "changed")} for row in part["items"]]}
        for name, part in parts.items()
    }


def forget_looks(settings: ConfigManager, entity_id: int) -> None:
    """The page is gone, and the next one made may have its number."""
    looks = dict(settings.get_preference(LOOKED, {}))
    if looks.pop(str(entity_id), None) is not None:
        settings.set_preference(LOOKED, looks)
