"""Whether a person has done anything with a thing since some moment: one check for every kind (an import's Undo asks it).

`marks` writes down a short print of each row as it stands, with what hangs on it (a reminder, a link, a card on a
board); `since` answers which have a different one now. The check reads what is stored, so a locked vault changes nothing.

It fails safe: **every column counts but the few in `LEFT_OUT`**, which the app writes by itself, so a column added
later keeps a note until it is said not to count, and `tests/test_import_touched_1227.py` refuses a new table that
points at one of these kinds until it is in `PARTS` or `THE_APPS_OWN`.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from sqlalchemy import column as named_column
from sqlalchemy import literal_column, select, table as named_table
from tessellate.entry.made_rows import MadeRows
from sqlalchemy.orm import Session

from tessellate.core.database import Attachment, Base, Bookmark, Category, Contact, Conversation, Document, Entry, Goal, MediaUpload, Recording, Reminder
from tessellate.entry.manager import FILING_ACTOR

KINDS: dict[str, type] = {"notes": Entry, "documents": Document, "media": MediaUpload, "recordings": Recording, "bookmarks": Bookmark,
                          "reminders": Reminder, "chats": Conversation, "categories": Category}
#: What an import does not make by itself, and the Bin holds.
OTHERS: dict[str, type] = {"goals": Goal, "contacts": Contact, "attachments": Attachment}
_TABLES = KINDS | OTHERS
_AT_ONCE = 500

#: Set by the act of binning, and by any write at all: neither says what was done.
_ALWAYS = {"updated_at", "deleted_at"}
_READINGS = {"ocr_text", "caption_model", "vision_ocr_text", "vision_ocr_model"}
#: The columns the app writes by itself. A note's category is one: the filing sets it, and a person's move sets
#: `user_filed` and `edited_at` with it.
LEFT_OUT: dict[str, set[str]] = {
    "entries": {"ai_confidence", "suggested_tags", "filing_state", "filing_similar_id", "filing_proposal", "filing_offer", "access_count",
                "last_opened_at", "is_deleted", "binned_category", "binned_place", "entities_extracted_at", "category_id"},
    "bookmarks": {"favicon", "excerpt", "page_text", "picture", "facts", "opened_at"},
    "media_uploads": {*_READINGS, "size_bytes", "in_private_note", "board_only", "date_taken", "gps_lat", "gps_lon"},
    "attachments": {*_READINGS, "size", "date_taken", "gps_lat", "gps_lon"},
    "recordings": {"size_bytes", "duration_ms", "peaks", "state", "recovered", "derived"},
    "categories": {"auto_icon", "colour_place"},
    "entry_links": {"id"},
}


@dataclass(frozen=True)
class Part:
    """Rows that hang on a thing: `table.column` names it. `only`: the columns that count, where the row is a thing of
    its own and just its being there is this one's business. `where`: which of them, as SQL."""

    table: str
    column: str
    only: tuple[str, ...] = ()
    where: str = ""


def _goals(kind: str) -> Part:
    return Part("goal_links", "ref_id", ("goal_id", "item_id"), f"kind = '{kind}'")


PARTS: dict[str, tuple[Part, ...]] = {
    "notes": (
        Part("reminders", "entry_id"),
        #: A [[link]] out of the note follows its words, which count already.
        Part("entry_links", "source_entry_id", where="COALESCE(origin, '') <> 'wiki'"),
        Part("entry_links", "target_entry_id"),
        Part("attachments", "entry_id"),
        Part("document_links", "entry_id", ("document_id",)),
        Part("entry_bookmarks", "entry_id", ("bookmark_id",)),
        Part("note_group_members", "entry_id", ("group_id",)),
        Part("entry_categories", "entry_id", ("category_id",)),
        Part("contact_notes", "entry_id", ("interaction_id",)),
        Part("promise_marks", "entry_id"),
        Part("goal_notes", "entry_id", ("goal_id", "item_id")),
        Part("review_cards", "entry_id"),
        Part("recordings", "entry_id", ("id",)),
        Part("entries", "parent_id", ("id",)),
        Part("whiteboard_nodes", "entry_id", ("id", "board_id")),
        Part("whiteboard_nodes", "board_id"),
        Part("whiteboard_objects", "board_id"),
        Part("whiteboard_sketches", "board_id"),
    ),
    "documents": (
        Part("reminders", "document_id"),
        Part("document_links", "document_id", ("entry_id",)),
        Part("document_bookmarks", "document_id", ("bookmark_id",)),
        Part("document_ask_turns", "document_id"),
        Part("document_ai_edits", "document_id"),
        Part("document_revisions", "document_id", ("id", "name"), "COALESCE(name, '') <> ''"),
        Part("documents", "parent_id", ("id",)),
        _goals("document"),
    ),
    "media": (_goals("image"),),
    "recordings": (Part("recordings", "source_id", ("id",)), _goals("recording")),
    "bookmarks": (Part("entry_bookmarks", "bookmark_id", ("entry_id",)), Part("document_bookmarks", "bookmark_id", ("document_id",)), _goals("bookmark")),
    "reminders": (Part("goal_items", "reminder_id", ("id",)), _goals("reminder")),
    "chats": (Part("conversations", "forked_from_id", ("id",)),),
    "categories": (),
    "goals": (Part("goal_items", "goal_id"), Part("goal_notes", "goal_id"), Part("goal_links", "goal_id")),
    "contacts": (Part("contact_interactions", "contact_id"), Part("contact_relations", "contact_id"), Part("contact_relations", "other_id")),
    "attachments": (),
}
#: Read off a note's words, or kept for search: not something a person did.
THE_APPS_OWN = frozenset({"chunk_vectors", "derived_facts", "document_vectors", "embeddings", "embeddings_staged", "entity_mentions", "entry_dates",
                          "entry_opens", "entry_properties", "entry_revisions", "note_scores"})
#: What a thing is filed under. A category with something live in it is not removed whatever its own print says.
OF_ITSELF = frozenset({(name, "category_id") for name in ("entries", "documents", "media_uploads", "recordings", "attachments", "entry_categories")})


def _print(*parts: object) -> str:
    return hashlib.sha1("\x1f".join(map(str, parts)).encode(), usedforsecurity=False).hexdigest()[:16]


def _stored(session: Session, name: str, key: str, ids: list[int], columns: Iterable[str], where: str = "") -> Iterator[tuple[int, dict]]:
    """`(id, {column: the value in the file})` of each row whose `key` is one of `ids`: nothing opened, no space or bin hiding a row."""
    columns = tuple(columns)
    for at in range(0, len(ids), _AT_ONCE):
        asked = select(named_column(key), *(named_column(one) for one in columns)).select_from(named_table(name)).where(named_column(key).in_(ids[at : at + _AT_ONCE]))
        for row in session.execute(asked.where(literal_column(where)) if where else asked):
            yield row[0], dict(zip(columns, row[1:], strict=True))


def _counted(name: str, *more: str) -> list[str]:
    """The columns of a table that say something was done."""
    return [one.name for one in Base.metadata.tables[name].columns if one.name not in LEFT_OUT.get(name, set()) | _ALWAYS | set(more)]


def _said(values: dict) -> str:
    """A caption counts when it is the person's words."""
    if "caption_edited" in values and not values["caption_edited"]:
        values = {key: value for key, value in values.items() if key != "caption"}
    return repr(sorted(values.items()))


def _filings(session: Session, notes: list[int]) -> Iterator[tuple[int, dict]]:
    """`(note, payload)` of each event the filing left on these."""
    log = Base.metadata.tables["audit_log"].c
    for at in range(0, len(notes), _AT_ONCE):
        for note, payload in session.execute(select(log.entity_id, log.payload).where(
                log.entity_type == "entry", log.entity_id.in_(notes[at : at + _AT_ONCE]), log.action == "filed", log.actor == FILING_ACTOR)):
            yield note, payload or {}


def _by_the_filer(session: Session, notes: list[int]) -> set[tuple[int, int]]:
    """`(note, category)` the filing added beside a note's own one: its event says so, the row does not."""
    return {(note, category) for note, payload in _filings(session, notes)
            for category in set((payload.get("after") or {}).get("also_in") or ()) - set((payload.get("before") or {}).get("also_in") or ())}


def made_by_filing(session: Session, notes: list[int]) -> set[int]:
    """The categories the filing of these notes had to make, that nobody has named, described or dressed since. The
    making is part of the filing's own event (`core/events.py`), or an event of its own with the filing's name on it."""
    log = Base.metadata.tables["audit_log"].c
    made = {also["entity_id"] for _, payload in _filings(session, notes) for also in payload.get("also") or ()
            if also.get("entity_type") == "category" and also.get("action") == "created"}
    of_categories = select(log.entity_id).where(log.entity_type == "category")
    made |= set(session.scalars(of_categories.where(log.action == "created", log.actor == FILING_ACTOR)))
    made -= set(session.scalars(of_categories.where(log.action == "edited")))
    return {row.id for row in session.scalars(select(Category).where(Category.id.in_(made))) if not (row.description or row.colour or row.icon)}


def _now(session: Session, kind: str, ids: list[int]) -> dict[int, str]:
    session.flush()
    name = _TABLES[kind].__tablename__
    found = {row_id: [_said(values)] for row_id, values in _stored(session, name, "id", ids, _counted(name))}
    filer = _by_the_filer(session, ids) if kind == "notes" else set()
    for part in PARTS[kind]:
        hung: dict[int, list[str]] = {}
        for row_id, values in _stored(session, part.table, part.column, ids, part.only or _counted(part.table, "created_at"), part.where):
            if part.table != "entry_categories" or (row_id, values["category_id"]) not in filer:
                hung.setdefault(row_id, []).append(_said(values))
        for row_id, rows in hung.items():
            if row_id in found:
                found[row_id] += [part.table, part.column, *sorted(rows)]
    return {row_id: _print(*parts) for row_id, parts in found.items()}


def marks(session: Session, ids: dict[str, list[int]]) -> dict[str, dict[str, str]]:
    """`{kind: {id: its print}}` as each thing stands."""
    return {kind: {str(row_id): said for row_id, said in _now(session, kind, some).items()} for kind, some in ids.items()}


def since(session: Session, ids: dict[str, list[int]], before: dict[str, dict[str, str]]) -> dict[str, set[int]]:
    """Of these, the ones a person has done something with since `before`; one with no print there is taken as such."""
    return {kind: {row_id for row_id, said in _now(session, kind, some).items() if before.get(kind, {}).get(str(row_id)) != said}
            for kind, some in ids.items()}


def words(session: Session, ids: Iterable[int]) -> dict[int, str]:
    """A print of a note's words and tags alone, for a change that writes only those."""
    session.flush()
    return {row_id: words_print(**values) for row_id, values in _stored(session, "entries", "id", list(ids), ("content", "tags"))}


def words_print(content: str, tags: str | None) -> str:
    return _print(content, tags or "[]")


def done_by_hand(session: Session, rows: MadeRows) -> set[int]:
    """Notes a person has already done something with while the import that made them was still writing the rest. One it
    brought back from the bin has a life before it: only what was logged since it began counts, and not by the import."""
    log, notes, back = Base.metadata.tables["audit_log"].c, rows.ids["notes"], set(rows.ids["back"])
    return {found for at in range(0, len(notes), _AT_ONCE) for event, found in session.execute(select(log.id, log.entity_id).where(
        log.entity_type == "entry", log.entity_id.in_(notes[at : at + _AT_ONCE]), log.action.not_in(("created", "imported", "filed", "dated")),
        log.actor.not_like("system:%"))) if event not in rows.logged and (found not in back or event > rows.log_from)}
