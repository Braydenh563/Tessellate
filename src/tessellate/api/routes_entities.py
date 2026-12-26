"""The entity layer's own routes (GRAPH_PLAN KG5, INBOX 528).

An entity (a person, place, project, organisation or thing a model found
named in the notes) had a name and its mentions, and nowhere to be looked at:
it was a node on the graph that could not be opened. This is its page (where
it is said, in the sentence that says it; what it is named with; the dates
its notes resolve), its list, and the hand edits a model's guesses need:
a kind, a rename, other names, a merge.

A private note lends nothing here: not a mention, not a sentence, not a date,
not a co-mention.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import rooms
from tessellate.ai.study import note_title
from tessellate.core import clock, task_line
from tessellate.ai.entities import MergeUndoError, merge_with_undo, undo_merge
from tessellate.core.database import ENTITY_KINDS, Entity, Entry
from tessellate.api import bounds
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config, get_session
from tessellate.entry import names_let_go, people, people_names, task_lines
from tessellate.entry.manager import log_action
from tessellate.entry.manager_text import plain_label
from tessellate.entry.mentions import sentence_around
from tessellate.repo import contacts as contacts_repo
from tessellate.repo import entities as entities_repo
from tessellate.repo import other_names
from tessellate.repo import relations as relations_repo
from tessellate.repo import reminders as reminders_repo

router = APIRouter(prefix="/entities", tags=["entities"])

#: Rows on a page: a person named in four hundred notes has said enough in
#: the newest sixty, and the list under it is the notes, a click away.
PAGE_MENTIONS = 60
PAGE_RELATED = 12
PAGE_DATES = 20
LIST_MAX = 500


def _visible_ids(session: Session) -> set[int]:
    return entities_repo.visible_note_ids(session)


def _row(entity: Entity, notes: int) -> dict:
    return {
        "id": entity.id,
        "name": entity.name,
        "kind": entity.kind,
        "aliases": list(entity.aliases or []),
        "notes": notes,
    }


def _live(session: Session, entity_id: int) -> Entity:
    """The entity, or the one a merge folded it into; 404 if neither."""
    entity = entities_repo.find(session, entity_id)
    for _ in range(10):
        if entity is None or entity.merged_into is None:
            break
        entity = entities_repo.find(session, entity.merged_into)
    if entity is None or entity.merged_into is not None:
        raise HTTPException(status_code=404, detail="That name could not be found.")
    return entity


@router.get("")
def list_entities(
    response: Response,
    limit: int = Query(default=LIST_MAX, ge=1, le=LIST_MAX),
    session: Session = Depends(get_session),
) -> list[dict]:
    """Every entity some visible note names, most named first, each with the
    notes its page counts: linked to it, or saying it (`people.note_sets`)."""
    named = entities_repo.unmerged(session)
    counts = people.note_counts(session, named)
    rows = [_row(entity, counts[entity.id]) for entity in named if counts[entity.id]]
    rows.sort(key=lambda r: (-r["notes"], r["name"].casefold()))
    response.headers["X-Total-Count"] = str(len(rows))
    return rows[:limit]


class RoomIn(BaseModel):
    name: str = Field(max_length=people_names.NAME_MAX)
    kind: str | None = Field(default=None, max_length=16)


@router.post("")
def open_room(body: RoomIn, session: Session = Depends(get_session)) -> dict:
    """The page about a name typed by hand: the one that has it already, or a new one, so nothing has to have read
    the notes first. A name nothing says makes no page."""
    name = people_names.clean(body.name)
    if not name:
        raise HTTPException(status_code=422, detail="A name can't be empty.")
    kind = (body.kind or "").strip().lower() or None
    if kind and kind not in ENTITY_KINDS:
        raise HTTPException(status_code=422, detail="That isn't a kind this notebook knows.")
    entity, note_ids, made = rooms.for_name(session, name, kind)
    if entity is None:
        # The same answer whether or not a private note says it.
        raise HTTPException(status_code=404, detail=f"Nothing in your notebook says “{name}” yet.")
    session.commit()
    return {**_row(entity, len(note_ids)), "made": made}


def _title(content: str) -> str:
    """What a note is called beside a line of its own: cut at a word, never in one."""
    return note_title(content, size=60) or "Untitled note"


def _mention_rows(notes: dict, names: people_names.Names) -> list[dict]:
    """The newest notes saying the name, each with its sentence and the hit's offsets."""
    mentions = []
    for entry in sorted(notes.values(), key=lambda e: e.created_at, reverse=True)[:PAGE_MENTIONS]:
        content = entry.content or ""
        span = names.first(content)
        if span:
            context, start, end = sentence_around(content, *span)
        else:
            # The model named it loosely ("the kiln" for "Kiln two"): the
            # note's opening words, nothing marked, rather than no row.
            context, start, end = plain_label(content, 160) or "", 0, 0
        mentions.append(
            {
                "kind": "note",
                "id": entry.id,
                "title": _title(content),
                "context": context,
                "hit_start": start,
                "hit_end": end,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
        )
    return mentions


def related_rows(session: Session, entity: Entity, note_ids: list[int]) -> list[dict]:
    """The other names in these notes, most shared notes first."""
    others = {e.id: e for e in entities_repo.unmerged(session) if e.id != entity.id}
    shared = people.note_sets(session, others.values(), set(note_ids))
    related = {entity_id: len(ids) for entity_id, ids in shared.items() if ids}
    return [
        {**_row(others[i], n), "notes": n}
        for i, n in sorted(related.items(), key=lambda kv: (-kv[1], others[kv[0]].name.casefold()))
    ][:PAGE_RELATED]


@router.get("/{entity_id}")
def entity_page(
    entity_id: int, look: bool = False, session: Session = Depends(get_session), settings: ConfigManager = Depends(get_config)
) -> dict:
    """An entity's page: its mentions in context, the entities named with
    it, and the dates its notes resolve. `look` when it is opened to be read: what is added after this is new the
    next time."""
    entity = _live(session, entity_id)
    visible = _visible_ids(session)
    holds, says = rooms.reader(session, entity)
    note_ids = sorted((set(entities_repo.note_ids_naming(session, entity.id)) | rooms.saying(session, holds, says)) & visible)
    parts = rooms.gather(session, entity, set(note_ids), holds, says)
    if not note_ids and not any(part["total"] for part in parts.values()):
        # The list hides an entity no visible note names; so does its page. The
        # name was lifted from a note while it was readable, and by id it would
        # otherwise outlive that note going private (sweep 1004).
        raise HTTPException(status_code=404, detail="That name could not be found.")
    notes = entities_repo.notes_by_ids(session, note_ids)
    names = people_names.Names(people_names.names_of(entity), entity.kind in (None, "person"))
    mentions = _mention_rows(notes, names)
    dates = [
        {"entry_id": d.entry_id, "phrase": d.phrase, "at": d.at.isoformat(), "precision": d.precision}
        for d in entities_repo.dates_in(session, note_ids, PAGE_DATES)
    ]
    seen = [e.created_at for e in notes.values() if e.created_at]
    since = rooms.new_since(settings, entity.id)
    if look:
        rooms.looked(settings, entity.id)
    return {
        **_row(entity, len(notes)),
        "also_called": (called := other_names.of_entity(session, entity)),
        "offered_names": other_names.offered(session, entity, called),
        #: One of their words is somebody else's too, so the page says what counts.
        "shared": people.shared_word(session, entity.id) is not None,
        "mark": people.mark_of(session, entity.id) if entity.kind == "person" else None,
        "mentions": mentions,
        "related": related_rows(session, entity, note_ids),
        "dates": dates,
        "open_items": _open_items(session, entity, notes, names),
        "done_lately": _done_lately(session, entity, notes, names, says, parts),
        "timeline": _timeline(notes),
        "links": _linked_notes(session, notes, visible),
        "claims": _claims(session, notes, names),
        "changes": _changes(session, notes, names),
        "found_by": _found_by(entity),
        "first_seen": min(seen).isoformat() if seen else None,
        "last_seen": max(seen).isoformat() if seen else None,
        # L-general-747: the contact that is this person's stored form, so the page opens it.
        "contact": contacts_repo.for_entity_ids(session, [entity.id]).get(entity.id),
        "parts": rooms.plain(parts),
        "since": since.isoformat() if since else None,
        "new": rooms.what_is_new(since, list(notes.values()), parts),
    }


@router.post("/{entity_id}/unmake", status_code=204)
def unmake_room(entity_id: int, session: Session = Depends(get_session), settings: ConfigManager = Depends(get_config)) -> None:
    """The Undo of a page made by typing its name. One the person has worked on since, or a model found, stays."""
    if not names_let_go.unmake(session, _live(session, entity_id)):
        raise HTTPException(status_code=409, detail="That page has been changed since, so it stays.")
    session.commit()
    rooms.forget_looks(settings, entity_id)


#: WORLD_CLASS B4: what makes the page a person's or a project's.
PAGE_OPEN_ITEMS = 30
#: "Done lately": how long ago is lately, and how many of them the page shows.
DONE_DAYS = 14
DONE_SHOWN = 5
PAGE_MONTHS = 24
PAGE_MONTH_NOTES = 3
PAGE_LINKS = 12
#: A markdown task line, the shape the editor writes (`entry/meetings.py`).
_TASK = re.compile(task_line.head() + r"[ \t]*(.*)$")


def _names_line(line: str, names: people_names.Names) -> bool:
    """Whether a line says one of the names, or `@` and its first word (the
    app's way of naming the owner of a task: "Sam Lee" is written `@Sam`)."""
    if names.first(line):
        return True
    return any(m.casefold() in names.firsts for m in re.findall(r"(?<![\w@])@([A-Za-z][\w.'-]{0,39})", line))


def _open_items(session: Session, entity: Entity, notes: dict, names: people_names.Names) -> list[dict]:
    """The unticked tasks in its notes and the reminders on them, not finished.
    A person's page keeps only the task lines and reminders that name them: a meeting note
    that names Sam holds ten tasks, and two are Sam's; a project's notes are
    about the project, so every open task in them is the project's."""
    only_named = entity.kind == "person"
    items = _open_tasks(notes, names, only_named)
    items += [
        {"kind": "reminder", "id": r.id, "entry_id": r.entry_id, "text": r.text, "due_at": r.due_at.isoformat()}
        for r in _dated(items, reminders_repo.open_on_notes(session, list(notes)))
        if not only_named or _names_line(r.text, names)
    ]
    return items[:PAGE_OPEN_ITEMS]


def _done_lately(session: Session, entity: Entity, notes: dict, names: people_names.Names, says: rooms.Reads, parts: dict) -> list[dict]:
    """What was finished lately, newest first, so a tick can be seen and taken back once its toast has gone. A task line
    carries no day of its own, so its note's last change stands for it."""
    only_named = entity.kind == "person"
    since = clock.aware_utc(clock.utc()) - timedelta(days=DONE_DAYS)
    fresh = {i: e for i, e in notes.items() if e.updated_at and clock.aware_utc(e.updated_at) >= since}
    items = [{**t, "at": clock.aware_utc(fresh[t["entry_id"]].updated_at).isoformat()} for t in _open_tasks(fresh, names, only_named, done=True)]
    items += _rung_lately(session, notes, names, only_named, parts["reminders"]["items"], items, since)
    items += rooms.promises_kept(session, says, entity.name if only_named else None, since)
    return sorted(items, key=lambda item: item["at"], reverse=True)[:DONE_SHOWN]


def _rung_lately(
    session: Session, notes: dict, names: people_names.Names, only_named: bool, saying: list[dict], tasks: list[dict], since: datetime
) -> list[dict]:
    """The reminders ticked off since then, on its notes or only saying the name; a ticked task's own is that task."""
    said = {(t["entry_id"], t["text"].casefold()) for t in tasks}
    rung = [
        {"kind": "reminder", "id": r.id, "entry_id": r.entry_id, "text": r.text, "at": clock.aware_utc(r.done_at).isoformat()}
        for r in reminders_repo.done_on_notes(session, list(notes), since)
        if (r.entry_id, task_lines.shown(r.text).casefold()) not in said and (not only_named or _names_line(r.text, names))
    ]
    have = {r["id"] for r in rung}
    words = {w for _, w in said}
    return rung + [
        {"kind": "reminder", "id": r["id"], "entry_id": None, "text": r["title"], "at": r["done_at"]}
        for r in saying
        if r["done_at"] and r["id"] not in have and task_lines.shown(r["title"]).casefold() not in words
        and clock.aware_utc(datetime.fromisoformat(r["done_at"])) >= since
    ]


def _open_tasks(notes: dict, names: people_names.Names, only_named: bool, done: bool = False) -> list[dict]:
    """The unticked task lines (or the ticked ones), newest note first, each with its line so it can be ticked from the page."""
    items: list[dict] = []
    for entry in sorted(notes.values(), key=lambda e: e.created_at, reverse=True):
        title = _title(entry.content or "")
        for number, line in enumerate((entry.content or "").split("\n")):
            m = _TASK.match(line.rstrip("\r"))
            text = " ".join(m.group(2).split()) if m and (m.group(1) != " ") is done else ""
            if text and (not only_named or _names_line(text, names)):
                items.append({"kind": "task", "entry_id": entry.id, "title": title, "text": task_lines.shown(text) or text, "line": number})
    return items


def _dated(items: list[dict], reminders: list) -> list:
    """Gives each task the day its own reminder has, and returns the reminders that are nobody's task: a task with a
    day has a reminder in its own words, and that is one thing to do, said once."""
    asked = {(item["entry_id"], item["text"].casefold()): item for item in items}
    alone = []
    for r in reminders:
        if (task := asked.get((r.entry_id, task_lines.shown(r.text).casefold()))) is not None:
            task["due_at"] = r.due_at.isoformat()
            task["reminder_id"] = r.id
        else:
            alone.append(r)
    return alone


def _timeline(notes: dict) -> list[dict]:
    """Its notes by the month they were written, newest month first, each
    with its newest few notes: when it came up, and how much."""
    months: dict[str, list[Entry]] = {}
    for entry in sorted(notes.values(), key=lambda e: e.created_at, reverse=True):
        if entry.created_at:
            months.setdefault(entry.created_at.strftime("%Y-%m"), []).append(entry)
    return [
        {
            "month": month,
            "count": len(rows),
            "notes": [{"id": e.id, "title": _title(e.content or "")} for e in rows[:PAGE_MONTH_NOTES]],
        }
        for month, rows in sorted(months.items(), reverse=True)[:PAGE_MONTHS]
    ]


#: B4: a page's claims, newest note first. A name in two hundred notes has
#: said what matters in the newest forty; the rest are under Mentioned in.
PAGE_CLAIMS = 40


def _prose(text: str) -> str:
    """The note without its task lines: a task is an open item, listed above
    the claims, not a thing the note says about its subject."""
    return "\n".join(line for line in text.splitlines() if not _TASK.match(line))


def _found_by(entity: Entity) -> dict:
    """B4's stamp on the entity row: the model that found the name (null for
    one found before models were kept) and when."""
    return {"model": entity.model, "at": entity.created_at.isoformat() if entity.created_at else None}


def _claim_row(entry: Entry, title: str, sentence: str, span: tuple[int, int] | None, fact) -> dict:  # noqa: ANN001
    start, end = span or (0, 0)
    return {
        "entry_id": entry.id,
        "title": title,
        "text": sentence,
        "span_start": start,
        "span_end": end,
        "fact_id": fact.id if fact else None,
        # The stamp (B4): the night shift's row says who made it a claim and
        # when; a sentence read from the note now needed no model at all.
        "model": fact.model if fact else "local",
        "computed_at": fact.computed_at.isoformat() if fact and fact.computed_at else None,
    }


def _claims(session: Session, notes: dict, names: people_names.Names) -> list[dict]:
    """Each sentence in its notes that names it, cited to its note and span
    (B4, per-claim citations). One the person marked wrong (I7), or whose
    stored claim they deleted, is not said again here."""
    from tessellate.ai import timetravel, verdicts

    stored = timetravel.stored_claims(session, list(notes))
    known = verdicts.known(session)
    rows: list[dict] = []
    for entry in sorted(notes.values(), key=lambda e: e.created_at, reverse=True):
        content, cursor = entry.content or "", 0
        title = _title(content)
        for sentence in timetravel.claims(_prose(content)):
            span = timetravel.claim_span(content, sentence, cursor)
            cursor = span[1] if span else cursor
            fact = stored.get((entry.id, verdicts.norm(sentence)))
            if not _names_line(sentence, names) or known.is_wrong(entry.id, sentence) or (fact and fact.deleted_at):
                continue
            rows.append(_claim_row(entry, title, sentence, span, fact))
            if len(rows) >= PAGE_CLAIMS:
                return rows
    return rows


def _changes(session: Session, notes: dict, names: people_names.Names) -> list[dict]:
    """What changed about it: its notes' claims that name it, added, revised
    or dropped edit by edit (`timetravel.changes_over_time`, the same
    comparison a note's History draws)."""
    from tessellate.ai import timetravel

    rows = timetravel.changes_over_time(session, list(notes.values()), lambda s: bool(s) and _names_line(s, names), _prose)
    for row in rows:
        row["title"] = _title(notes[row["entry_id"]].content or "")
    return rows


def _linked_notes(session: Session, notes: dict, visible: set[int]) -> list[dict]:
    """The notes a link joins to its notes and that do not name it, most
    joined first: the wiring diagram a project's plan links to belongs on
    the project's page even though it never says the project's name."""
    if not notes:
        return []
    ids = list(notes)
    joined: Counter[int] = Counter()
    for source, target in relations_repo.touching_any(session, set(ids)):
        other = target if source in notes else source
        if other not in notes and other in visible:
            joined[other] += 1
    top = sorted(joined.items(), key=lambda kv: (-kv[1], kv[0]))[:PAGE_LINKS]
    rows = entities_repo.notes_by_ids(session, [i for i, _ in top])
    return [
        {"id": i, "title": _title(rows[i].content or ""), "links": n}
        for i, n in top if i in rows
    ]


def names_in_note(session: Session, entry: Entry) -> list[dict]:
    """The people, projects and things a note names, for its Connections
    (B4: a page reachable from the mention). A private note lends no names."""
    if entry.is_private:
        return []
    said = {entity_id for entity_id, ids in people.note_sets(session, entities_repo.unmerged(session), {entry.id}).items() if ids}
    named = {}
    for entity_id in entities_repo.entity_ids_in_note(session, entry.id) | said:
        try:
            live = _live(session, entity_id)
        except HTTPException:
            continue
        named[live.id] = live
    return [
        {"id": e.id, "name": e.name, "kind": e.kind}
        for e in sorted(named.values(), key=lambda e: e.name.casefold())
    ]


class EntityPatch(BaseModel):
    name: bounds.name_of(200) | None = None
    kind: str | None = Field(default=None, max_length=16)
    aliases: list[str] | None = Field(default=None, max_length=50)


@router.patch("/{entity_id}")
def patch_entity(entity_id: int, body: EntityPatch, session: Session = Depends(get_session)) -> dict:
    """A kind, a better name, other names. Only the fields sent change; an
    empty kind clears it."""
    entity = _live(session, entity_id)
    sent = body.model_fields_set
    if "name" in sent:
        name = (body.name or "").strip()
        if not name:
            raise HTTPException(status_code=422, detail="A name can't be empty.")
        entity.name = name
    if "kind" in sent:
        kind = (body.kind or "").strip().lower() or None
        if kind is not None and kind not in ENTITY_KINDS:
            raise HTTPException(status_code=422, detail="That isn't a kind this notebook knows.")
        entity.kind = kind
    if "aliases" in sent:
        other_names.replace(session, entity, body.aliases or [])
    if sent & {"name", "kind"}:
        log_action(session, names_let_go.EDITED, "entity", entity.id)  # their work: it outlives the notes that said it
    session.commit()
    return _row(entity, 0)


class OtherNameIn(BaseModel):
    name: str = Field(max_length=people_names.NAME_MAX)
    #: Asked and answered: keep it although it is somebody else's name already.
    anyway: bool = False


@router.post("/{entity_id}/names")
def add_name(entity_id: int, body: OtherNameIn, session: Session = Depends(get_session)) -> dict:
    """"Also called": 409 with `taken_by` when the name is somebody else's, until `anyway`."""
    done = other_names.add(session, body.name, entity=_live(session, entity_id), anyway=body.anyway)
    session.commit()
    return done


@router.post("/{entity_id}/names/remove")
def remove_name(entity_id: int, body: OtherNameIn, session: Session = Depends(get_session)) -> dict:
    done = other_names.remove(session, body.name, entity=_live(session, entity_id))
    session.commit()
    return done


@router.post("/names/{undo_id}/undo")
def undo_name(undo_id: int, session: Session = Depends(get_session)) -> dict:
    """Put an added or removed other name back as it was; asked again, it is done again."""
    done = other_names.undo(session, undo_id)
    session.commit()
    return done


class MergeInto(BaseModel):
    into_id: int


@router.post("/{entity_id}/merge")
def merge_into(entity_id: int, body: MergeInto, session: Session = Depends(get_session)) -> dict:
    """Fold this entity into another by hand: every mention follows, and its
    names become the other's aliases."""
    gone, keep = _live(session, entity_id), _live(session, body.into_id)
    if gone.id == keep.id:
        raise HTTPException(status_code=400, detail="That is one name already.")
    other_names.refuse_sealed_merge(session, gone, keep)
    moved, undo_id = merge_with_undo(session, keep, gone)
    session.commit()
    return {"kept": keep.id, "name": keep.name, "aliases": keep.aliases or [], "moved": moved, "undo_id": undo_id}


@router.post("/merges/{undo_id}/undo")
def undo_merge_route(undo_id: int, session: Session = Depends(get_session)) -> dict:
    """Split a merge back as it was (INBOX 553(a)): both names, their
    aliases and kinds, and every mention on the side it came from."""
    other_names.refuse_shut_merge_undo(session, undo_id)
    try:
        back = undo_merge(session, undo_id)
    except MergeUndoError as exc:
        if exc.reason == "missing":
            raise HTTPException(status_code=404, detail="That merge could not be found.") from exc
        if exc.reason == "undone":
            raise HTTPException(status_code=409, detail="That merge was already undone.") from exc
        raise HTTPException(
            status_code=409, detail="These names have changed since the merge, so it can't be undone."
        ) from exc
    session.commit()
    return {"restored": back.id, "name": back.name}
