"""Every kind of thing the notebook keeps, as a table a question can be asked of (L-chat-3660).

A kind's fields are read from its own model (`_mapped`): the column's type says what can be asked of it (a date is
ranged over, a number compared, summed and averaged, a flag is or is not), and its name is what it is called. What a
table cannot say of itself is written here once: which rows a person may see, what a field is also called (`_CALLED`),
and the few fields that are worked out from other tables (a note's words and links, a board's cards).

A model with no line here fails `tests/test_query_kinds.py`, so a new kind of thing is asked about or is left out by
name (`PARTS`, `LEFT_OUT`), never by oversight. Reads only, by `select` over the mapped columns."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable
from types import SimpleNamespace
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import PurePath

from sqlalchemy import and_, func, inspect, not_, or_, select
from sqlalchemy.orm import Session

from tessellate.ai import study
from tessellate.ai.composer_frame import note_words, short_name, stopped_title
from tessellate.ai.reminder_private import own_space, spoken
from tessellate.core import cjk, clock, filetypes, task_line, vault
from tessellate.core.database import (
    _reminder_live,
    Attachment, Bookmark, Category, Conversation, Entity, EntityMention, Entry, EntryLink, EntryProperty, EntryRevision, Goal, GoalItem,
    NoteGroup, NoteGroupMember, Reminder, Space, UNCATEGORISED,
)
from tessellate.core.database_models_review import ReviewCard

from tessellate.core.database_contacts import Contact
from tessellate.core.database_models_more import Document, MediaUpload, Recording, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.core.picture_kinds import PICTURES
from tessellate.core.read_scope import scope
from tessellate.core.write_counts import writes
from tessellate.entry import manager_text


@dataclass(frozen=True)
class Field:
    """`type`: date, dates (a list of them), number, flag, text, names (a list of values), bytes or ms (numbers with a unit of their own)."""

    key: str
    type: str
    called: tuple[str, ...]
    """What a person calls it, the first being how an answer does."""

    @property
    def number(self) -> bool:
        return self.type in ("number", "bytes", "ms")

    @property
    def counted(self) -> bool:
        return self.number or self.type == "names"


@dataclass(frozen=True)
class Part:
    """A named share of a kind ("images", "events"), as the words for it and what each row must hold."""

    one: str
    many: str
    called: tuple[str, ...]
    key: str
    value: object


@dataclass(frozen=True)
class Kind:
    key: str
    model: type
    one: str
    many: str
    called: tuple[str, ...]
    """Every word for it, plurals written as they are."""
    rows: Callable[["Book"], list[dict]]
    worked: tuple[Field, ...] = ()
    when: str = "created_at"
    """The date a window is read against, "newest" sorted by."""
    size: str = ""
    """What "longest", "biggest" and "average" measure."""
    parts: tuple[Part, ...] = ()
    fields: dict[str, Field] = field(default_factory=dict)
    holds: str = ""
    """What an empty one has none of."""
    shows: tuple[str, ...] = ()
    """The fields a list says of each, in order, where it has them."""
    tabled: tuple[str, ...] = ()
    """A table's columns, where they are not those."""


#: What a column is called beside its own name, first how an answer says it.
_CALLED = {
    "created_at": ("made", "created", "written", "wrote", "added", "saved", "bookmarked", "attached", "recorded", "date", "date made", "creation date", "age"),
    "updated_at": ("changed", "updated", "edited", "modified", "last edited", "last changed"),
    "edited_at": ("changed", "edited"), "last_opened_at": ("last opened", "last read", "last looked at", "last viewed"),
    "opened_at": ("opened", "last opened", "visited"), "due_at": ("due date", "due", "deadline", "date", "when", "time"), "end_at": ("end", "end time", "ends", "finishes"),
    "done_at": ("finished", "completed", "ticked off", "achieved", "done"), "access_count": ("times opened", "opens", "views", "opened", "viewed", "times", "read"),
    "source_url": ("source", "url", "source url", "link to the web", "web address", "web page", "website"), "size_bytes": ("size", "file size", "space", "storage"), "size": ("size", "file size", "space", "storage"),
    "duration_ms": ("length", "duration", "long", "time", "minutes", "hours"), "colour": ("colour", "color", "colours", "colors"), "is_read": ("read",), "group_name": ("group", "groups", "folder", "folders"), "mime": ("type", "file type", "format", "kind"),
    "file_type": ("type", "file type", "format", "language", "kind"), "caption": ("caption", "captions", "description"), "ocr_text": ("text in it", "text", "words in it"), "url": ("address", "link", "url", "link", "web address"),
    "location": ("place", "location", "address", "venue"), "recurring": ("repeat", "repeats", "recurring", "repeating"), "alert_minutes": ("alert", "alerts", "early alert"), "target_date": ("deadline", "due", "target date", "target", "due date", "end date", "date"),
    "description": ("description", "about", "job", "role", "details"), "birthday": ("birthday", "birthdays", "birth date", "date of birth"), "note": ("note", "comment"), "folder": ("folder", "folders"), "date_taken": ("taken", "date taken"),
    "properties": ("properties", "property"), "reason": ("reason", "reasons"), "link_type": ("type", "kind"), "term": ("term",), "pinned": ("pinned", "favourite", "favourites", "favorite", "favorites", "starred", "a favourite"), "rating": ("rating", "stars", "rated"), "priority": ("priority", "priorities"),
    "ai_confidence": ("filing confidence", "confidence"), "flagged": ("flagged",), "name": ("name",), "title": ("title", "titles", "name", "heading"),
}
#: Columns that are the app's own bookkeeping, not a fact a person would ask for.
_INNER = frozenset(
    "id key workspace_id category_id entry_id document_id parent_id entity_id made_entity_id source_id forked_from_id forked_at_turn reminder_id origin_document_id "
    "source_entry_id target_entry_id filing_similar_id client_key stored_name filename is_private sealed_by_space deleted_at is_deleted is_draft is_board board_settings map_topic "
    "archived_at suggested_tags discarded_tags tag_suggest_off filing_state filing_proposal filing_offer user_filed pinned_context entities_extracted_at source_title source_path "
    "graph_pin_x graph_pin_y threads caption_model caption_edited vision_ocr_text vision_ocr_model gps_lat gps_lon content messages tags peaks markers segments derived state recovered "
    "favicon page_text picture excerpt icon color details fields history period_start properties people importance repeat_day repeat_zone in_private_note board_only original_name text due merged_into "
    "reason_confidence origin two_way props hidden_from_all ai_confidence done kind".split()
)
_TYPES = {bool: "flag", datetime: "date", int: "number", float: "number"}
_OWN_TYPE = {"size": "bytes", "size_bytes": "bytes", "duration_ms": "ms", "target_date": "date"}


def _python_type(column_type: object) -> type | None:
    """What a column holds, a type of the app's own (a sealed text, a stamp in UTC) by what it is built on."""
    try:
        return getattr(column_type, "impl_instance", column_type).python_type  # type: ignore[attr-defined]
    except NotImplementedError:
        return None


def _mapped(model: type) -> dict[str, Field]:
    """The model's own columns as fields: a new column is asked about by its name with nothing written here."""
    out = {}
    for column in inspect(model).columns:
        if column.key in _INNER:
            continue
        kind = _OWN_TYPE.get(column.key) or _TYPES.get(_python_type(column.type), "text")
        plain = column.key.removesuffix("_at").removeprefix("is_").replace("_", " ")
        out[column.key] = Field(column.key, kind, _CALLED.get(column.key) or (plain,))
    return out


def _of(names: str, *called: str) -> Field:
    key, _, kind = names.partition(":")
    return Field(key, kind or "names", called)


_TAGS = _of("tags", "tags", "tag", "tagged", "hashtags", "labels", "hashtag")
_CATEGORY = _of("category:text", "category", "categories", "filed")
_SPACE = _of("space:text", "space", "spaces", "workspace")
_WORDS = _of("words:number", "words", "word count", "length", "long", "size", "word")
_LINKS = _of("links", "links", "linked", "connections", "connected", "link", "linked notes", "backlinks")
_FILES = _of("files", "files", "attachments", "attachment", "file", "attached files", "attached", "files attached")
_TITLE = _of("title:text", "title", "titles", "name", "heading")
_NOTE = _of("note:text", "note", "notes", "note attached", "linked note")
_USED_ON = _of("used_on:dates", "days used")
_NOTES = _of("notes", "notes", "note", "used", "size")
_ON_DOCUMENT = _of("document:text", "document", "documents", "doc", "docs")


class Book:
    """The rows of each kind, read when first asked for and kept while nothing they come from is written (`book`)."""

    def __init__(self, session: Session, now: datetime) -> None:
        self.session, self.now = session, now
        self._held: dict[str, list[dict]] = {}
        self._made: dict[str, object] = {}
        self._values: dict[str, dict[str, str]] = {}

    def once(self, key: str, make: Callable[[], object]):  # noqa: ANN201
        if key not in self._made:
            self._made[key] = make()
        return self._made[key]

    def local(self, at: object) -> object:
        if not isinstance(at, datetime):
            return at
        #: Naive, on the person's clock: what `recognise` gives a day as.
        return (at.astimezone(self.now.tzinfo) if at.tzinfo else at.replace(tzinfo=_utc()).astimezone(self.now.tzinfo)).replace(tzinfo=None)

    def rows(self, key: str) -> list[dict]:
        if key not in self._held:
            self._held[key] = KINDS[key].rows(self)
        return self._held[key]

    def fields(self, key: str) -> dict[str, Field]:
        """A kind's fields; a note's own properties ("status", "mood") and a contact's are fields too."""
        own = KINDS[key].fields
        extra = self.once(f"more:{key}", lambda: _own_fields(self, key))
        return {**extra, **own} if extra else own  # type: ignore[dict-item]

    def values(self, kind: str, key: str) -> dict[str, str]:
        """Each value the field holds, lower case, to how it is written."""
        where = f"{kind}.{key}"
        if where not in self._values:
            found: dict[str, str] = {}
            for row in self.rows(kind):
                held = row.get(key)
                for one in held if isinstance(held, (list, tuple)) else [held]:
                    if one not in (None, "") and isinstance(one, str):
                        found.setdefault(one.lower(), one)
            if key in ("category", "tags", "space"):
                found.update({name.lower(): name for name in self.known(key)})
            self._values[where] = found
        return self._values[where]

    def known(self, key: str) -> list[str]:
        """The names of every category, tag or space there is, one that holds nothing too."""
        rows = self.rows({"category": "category", "tags": "tag", "space": "space"}[key])
        return [row["_title"] for row in rows]

    def select(self, model: type, *where: object, order: object = None) -> list[dict]:
        """The rows of a model as its fields, dates on the person's clock."""
        kept = [c.key for c in inspect(model).columns if c.key not in _INNER or c.key in _READ_TOO]
        query = select(*(getattr(model, key) for key in kept)).where(*where, *_visible(self, model))
        rows = [{key: self.local(value) for key, value in zip(kept, row, strict=True)} for row in self.session.execute(query.order_by(order if order is not None else model.id))]
        if model is Entry and own_space(self.session):
            for row in rows:  # a private note's words are sealed in the row itself
                row["content"] = manager_text.readable(row["content"] or "")
        return rows


#: Read for what is worked out of them, and never said as they are.
_READ_TOO = frozenset(
    "id workspace_id category_id entry_id document_id source_id content messages tags details fields filename original_name text kind done archived_at board_settings source_entry_id target_entry_id key due".split()
)


def _utc():  # noqa: ANN202
    from datetime import timezone

    return timezone.utc


def _names(raw: object) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    try:
        held = json.loads(str(raw or "[]"))
    except ValueError:
        held = str(raw or "").split(",")
    return [str(x).strip() for x in held if str(x).strip()] if isinstance(held, list) else []


# --- the rows of each kind
def _categories(book: Book) -> dict[int, str]:
    """Each category by its name; the row a note not filed yet is given is the lack of one. One that only unread
    or binned notes use is as hidden as they are; one that holds nothing is named."""

    def make() -> dict[int, str]:
        filed = select(Entry.__table__.c.category_id).distinct()
        unread = set(book.session.scalars(filed)) - set(book.session.scalars(filed.where(*_visible(book, Entry), Entry.__table__.c.deleted_at.is_(None))))
        found = book.session.execute(select(Category.id, Category.name).where(Category.name != UNCATEGORISED)).all()
        return {ident: name for ident, name in found if ident not in unread}

    return book.once("categories", make)  # type: ignore[return-value]


def _private_spaces(book: Book) -> frozenset[str]:
    return book.once("private spaces", lambda: frozenset(book.session.scalars(select(Space.id).where(Space.is_private.is_(True)))))  # type: ignore[return-value]


def _visible(book: Book, model: type) -> list:
    """The one rule of what is read, for every kind: nothing private, its own flag's or its space's, but what is in
    the private space the question is asked inside. Outside it a private thing is neither counted nor said."""
    if model is Space:
        return [or_(Space.is_private.is_(False), Space.id == own_space(book.session))]
    columns, own, out = model.__table__.c, own_space(book.session), []
    shut = _private_spaces(book) - {own}
    if "workspace_id" in columns and shut:
        out.append(or_(columns.workspace_id.is_(None), columns.workspace_id.notin_(shut)))
    flags = [columns[flag] for flag in ("is_private", "in_private_note") if flag in columns]
    out.extend(or_(flag.is_(False), columns.workspace_id == own) if own else flag.is_(False) for flag in flags)
    return out


def _spaces(book: Book) -> dict[str, str]:
    named = lambda: {"default": "Default", **dict(book.session.execute(select(Space.id, Space.name).where(*_visible(book, Space))).all())}  # noqa: E731
    return book.once("spaces", named)  # type: ignore[return-value]


def _unseen(book: Book, model: type) -> frozenset[int]:
    """The ids `_visible` leaves out: what hangs on one is as private as it is. Off the table itself: a session that
    reads for the AI is shown no private document, so it could not say which are."""
    def make() -> frozenset[int]:
        seen = _visible(book, model)
        return frozenset(book.session.connection().execute(select(model.__table__.c.id).where(not_(and_(*seen)))).scalars()) if seen else frozenset()

    return book.once(f"unseen:{model.__tablename__}", make)  # type: ignore[return-value]


def _hidden(book: Book) -> frozenset[int]:
    """The private notes and boards."""
    return _unseen(book, Entry)


def _placed(book: Book, row: dict) -> dict:
    row["category"] = _categories(book).get(row.get("category_id"), "") if row.get("category_id") else ""
    row["space"] = _spaces(book).get(row.get("workspace_id") or "default", "")
    row["tags"] = list(dict.fromkeys(_names(row.get("tags"))))
    return row


def _heading(content: str) -> str:
    """The title written as one."""
    first = next(iter((content or "").strip().splitlines()), "")
    return first.lstrip("#").strip() if first.startswith("#") and first.lstrip("#").startswith((" ", "\t")) else ""


def _name(content: str) -> str:
    """A note as a list names it. "Your quick sketch note" is how a sentence says it: here it is "quick sketch"."""
    said = short_name({"content": content}) or "Untitled"
    return said[5:-5] if said.startswith("your ") and said.endswith(" note") else said


def _titles_of(content: str) -> tuple[str, str]:
    """(its title or nothing, what a list calls it): a first line that stands as a title is one."""
    name = _name(content)
    title = _heading(content) or ("" if name.startswith("“") or name == "Untitled" else name)
    #: A first sentence short enough to be its name is said whole, and is still no title.
    return title, stopped_title({"content": content}) or name if name.endswith("…”") else name


def _joined(book: Book, by_id: dict[int, dict]) -> dict[int, list[str]]:
    """The names of the notes each note is linked with, either way round."""
    joined: dict[int, list[str]] = defaultdict(list)
    for a, b, why in book.session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id, EntryLink.reason).order_by(EntryLink.id)):
        if a in by_id and b in by_id and a != b:
            for one, other in ((a, b), (b, a)) if why else ():
                by_id[one].setdefault("_reasons", {})[by_id[other]["_title"]] = why
            joined[a].append(by_id[b]["_title"])
            joined[b].append(by_id[a]["_title"])
    return joined


def _held(book: Book, notes: list[dict]) -> dict[int, list[dict]]:
    """The files of each note: those attached to it, and those its text shows (`![](/media/...)`)."""
    held: dict[int, list[dict]] = defaultdict(list)
    shown = {}
    for item in book.rows("file"):
        if item["entry_id"] is None:
            shown[item["filename"]] = item
        else:
            held[item["entry_id"]].append(item)
    for note in notes:
        if "/media/" in note["content"]:
            names = dict.fromkeys(manager_text.MEDIA_NAME_RE.findall(note["content"]))
            held[note["id"]].extend(shown.get(name) or _unnamed(name) for name in names)
    return held


def _unnamed(stored: str) -> dict:
    """A file shown in a note whose own row is not there: it is counted, and its stored name says nothing."""
    kind = _file_type("", stored)
    return {"_title": "a picture" if kind == "image" else "a file", "mime": kind}


def _boxes(content: str) -> list[str]:
    return [found[3] for line in content.splitlines() if (found := task_line.read(line))]


def _unticked(content: str) -> list[str]:
    return [found[3] for line in content.splitlines() if (found := task_line.read(line)) and found[2] == task_line.OPEN]


def _notes(book: Book) -> list[dict]:
    live = (Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.is_draft.is_(False), Entry.is_board.is_(False), Entry.archived_at.is_(None), *_visible(book, Entry))
    rows = [_placed(book, row) for row in book.select(Entry, *live, order=Entry.created_at) if (row["content"] or "").strip()]
    by_id = {row["id"]: row for row in rows}
    for row in rows:
        content = row["content"]
        row["title"], row["_title"] = _titles_of(content)
        row["words"] = note_words(content)
        row["boxes"], row["left"] = _boxes(content), _unticked(content)
        row["checklist"] = bool(row["boxes"])
        row["_open"] = f"#/notes/{row['id']}"
    joined = _joined(book, by_id)
    held = _held(book, rows)
    for row in rows:
        files = held.get(row["id"], ())
        row["links"] = list(dict.fromkeys(joined.get(row["id"], ())))
        row.update({key: [f["_title"] for f in files if part in ("", f["mime"])] for key, part in (("files", ""), ("images", "image"), ("pdfs", "PDF"))})
    for entry, key, value, number in book.session.execute(select(EntryProperty.entry_id, EntryProperty.key, EntryProperty.value, EntryProperty.number)):
        if entry in by_id:
            by_id[entry].setdefault(f"own:{key.lower()}", number if number is not None else value)
    return rows


def _own_fields(book: Book, kind: str) -> dict[str, Field]:
    """The fields a person made themselves: a note's properties, a contact's named lines."""
    if kind not in ("note", "contact"):
        return {}
    found: dict[str, list] = defaultdict(list)
    for row in book.rows(kind):
        for key, value in row.items():
            if key.startswith("own:"):
                found[key].append(value)
    return {key: Field(key, "number" if all(isinstance(v, (int, float)) for v in held) else "text", (key[4:],)) for key, held in found.items()}


def _status(row: dict, now: datetime) -> str:
    """Where a reminder stands, in a word: "done", "overdue", "due today" or "ahead"."""
    if row["done"] or not row["due_at"]:
        return "done" if row["done"] else "ahead"
    return "overdue" if row["due_at"] < now else "due today" if row["due_at"].date() == now.date() else "ahead"


def _reminders(book: Book) -> list[dict]:
    titles = book.once("titles", lambda: {row["id"]: row["_title"] for row in book.rows("note")})
    #: `spoken` reads the rows' `.entry_id` and the rest, and `select` gives dicts.
    found = book.select(Reminder, _reminder_live(), order=Reminder.due_at)  # a column select: the ORM filter misses it
    titled = select(Document.id, Document.title).where(Document.id.in_(select(Reminder.document_id)), Document.deleted_at.is_(None), *_visible(book, Document))
    documents = {i: title or "Untitled" for i, title in book.session.execute(titled)}
    #: A private one is left out whole, not counted (`reminder_private.spoken`, which reads attributes).
    kept = {row.id for row in spoken(book.session, [SimpleNamespace(**row) for row in found])}
    rows = [row for row in found if row["id"] in kept]
    for row in rows:
        held = titles.get(row["entry_id"], "")
        row["document"] = documents.get(row["document_id"], "")
        row.update(_title=row["text"] or "Untitled reminder", _open=f"#/reminders/{row['id']}", note=held, space=_spaces(book).get(row["workspace_id"], ""))
        row["recurring"] = "" if (row["recurring"] or "none") == "none" else row["recurring"]
        row["status"] = _status(row, book.now.replace(tzinfo=None))
    return rows


def _documents(book: Book) -> list[dict]:
    from tessellate.repo import study as study_repo

    sets = {d.id for d in study_repo.marked_rows(book.session, live_only=False) if study_repo.record_of(d.properties)}
    rows = book.select(Document, Document.archived_at.is_(None), Document.deleted_at.is_(None), order=Document.created_at)
    for row in rows:
        _placed(book, row)
        row.update(_title=row["title"] or "Untitled", _open=f"#/docs/{row['id']}", words=cjk.prose_word_count(row["content"]), code=filetypes.is_code(row["file_type"]), left=_unticked(row["content"] or ""))
    return [row for row in rows if row["id"] not in sets]


def _boards(book: Book) -> list[dict]:
    from tessellate.entry import private_board
    from tessellate.repo import whiteboard as whiteboard_repo

    live = (Entry.is_board.is_(True), Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.archived_at.is_(None), *_visible(book, Entry))
    maps = {i for i, settings in book.session.execute(select(Entry.id, private_board.SETTINGS_COLUMN).where(*live)) if '"map"' in (settings or "")}
    notes = book.once("titles", lambda: {row["id"]: row["_title"] for row in book.rows("note")})
    cards: dict[int, list[str]] = defaultdict(list)
    for board, entry in book.session.execute(select(WhiteboardNode.board_id, WhiteboardNode.entry_id).order_by(WhiteboardNode.id)):
        if entry not in _hidden(book):
            cards[board].append(notes.get(entry, "a card"))
    _nodes, sketches, objects, _link_sketches, touched = whiteboard_repo.board_stats(book.session)
    rows = book.select(Entry, *live, order=Entry.created_at)
    for row in rows:
        _placed(book, row)
        name = next(iter((row["content"] or "").strip().splitlines()), "").lstrip("# ")
        row.update(_title=name or "Untitled board", title=name, _open=f"#/library/board/{row['id']}", cards=cards.get(row["id"], []), drawn=sketches.get(row["id"], 0) + objects.get(row["id"], 0), map=row["id"] in maps)
        #: A board is changed by its cards, drawings and objects, and not only by its own row (L-chat-636).
        row.update(things=len(row["cards"]) + row["drawn"], type="mind map" if row["map"] else "whiteboard",
                   updated_at=max(filter(None, (row["updated_at"], book.local(touched.get(row["id"])))), default=None))
        row["edited_at"] = row["updated_at"]
    return rows


def _file_type(mime: str, name: str) -> str:
    main, _, sub = (mime or "").partition("/")
    suffix = PurePath(name).suffix.lower()
    if sub == "pdf" or not main and suffix == ".pdf":
        return "PDF"
    if main in ("image", "audio", "video"):
        return main
    if not main and suffix in PICTURES:
        return "image"
    return suffix[1:] or "file"


def _files(book: Book) -> list[dict]:
    """What is attached to a note, and the pictures put in without one: a private note's stay out."""
    live = {i: short_name({"content": manager_text.readable(c or "")}) for i, c in book.session.execute(
        select(Entry.id, Entry.content).where(Entry.id.in_(select(Attachment.entry_id)), *_visible(book, Entry), Entry.is_deleted.is_(False), Entry.archived_at.is_(None)))}
    rows = [row for row in book.select(Attachment) if row["entry_id"] in live]
    for row in rows:
        _placed(book, row).update(_title=row["filename"], _open=f"#/library/file/{row['id']}", note=live[row["entry_id"]], mime=_file_type(row["mime"], row["filename"]))
    for up in book.select(MediaUpload, MediaUpload.board_only.is_(False)):
        name = up["original_name"] or up["filename"]
        rows.append({**_placed(book, up), "size": up["size_bytes"] or 0, "_title": name, "_open": f"#/library/image/{up['id']}", "note": "", "entry_id": None, "mime": _file_type("", up["filename"])})
    return rows


def _recordings(book: Book) -> list[dict]:
    titles = book.once("titles", lambda: {row["id"]: row["_title"] for row in book.rows("note")})
    rows = [row for row in book.select(Recording, Recording.source_id.is_(None), Recording.deleted_at.is_(None)) if row["entry_id"] not in _hidden(book)]
    for row in rows:
        _placed(book, row).update(_title=(row["title"] or "").strip() or "Untitled recording", _open=f"#/library/recording/{row['id']}", note=titles.get(row["entry_id"], ""))
    return rows


def _contacts(book: Book) -> list[dict]:
    rows = book.select(Contact, Contact.deleted_at.is_(None))
    for row in rows:
        row.update(_title=row["name"], _open=f"#/library/contacts/{row['id']}", space=_spaces(book).get(row["workspace_id"], ""), phone=[], email=[], address=[], link=[])
        for way in json.loads(row["details"] or "[]"):
            if way.get("kind") in ("phone", "email", "address", "link"):
                row[way["kind"]].append(way["value"])
        for line in json.loads(row["fields"] or "[]"):
            if line.get("label") and line.get("value"):
                row.setdefault(f"own:{str(line['label']).lower()}", str(line["value"]))
    return rows


def _so_far(steps: list[tuple[str, bool]]) -> str:
    done = sum(d for _, d in steps)
    return f"{done} of {len(steps)}, {round(100 * done / len(steps))}%" if steps else ""


def _goals(book: Book) -> list[dict]:
    steps: dict[int, list[tuple[str, bool]]] = defaultdict(list)
    for goal, said, done in book.session.execute(select(GoalItem.goal_id, GoalItem.text, GoalItem.done_at).order_by(GoalItem.id)):
        steps[goal].append((said, done is not None))
    rows = book.select(Goal, Goal.deleted_at.is_(None))
    for row in rows:
        held = steps.get(row["id"], [])
        row.update(_title=row["title"] or "Untitled goal", _open=f"#/notes/goals/{row['id']}", steps=[s for s, _ in held], left=[s for s, d in held if not d], steps_done=sum(d for _, d in held), progress=_so_far(held), done=row["done_at"] is not None)
        row["target_date"] = datetime.fromisoformat(row["target_date"]) if row["target_date"] else None
    return rows


def _bookmarks(book: Book) -> list[dict]:
    rows = book.select(Bookmark, Bookmark.deleted_at.is_(None))
    for row in rows:
        row.update(_title=row["title"] or row["url"], _open=f"#/library/links/{row['id']}", tags=_names(row["tags"]), space=_spaces(book).get(row["workspace_id"], ""))
    return rows


def _chats(book: Book) -> list[dict]:
    rows = book.select(Conversation, Conversation.archived_at.is_(None))
    for row in rows:
        row.update(_title=row["title"] or "Untitled chat", _open=f"#/chat/{row['id']}", messages=len(json.loads(row["messages"] or "[]")), space=_spaces(book).get(row["workspace_id"], ""))
    return rows


def _held_by(book: Book, key: str, names: Iterable[str], extra: Callable[[str], dict]) -> list[dict]:
    held: dict[str, list[dict]] = {name: [] for name in names}
    for row in book.rows("note"):
        for name in row[key] if isinstance(row[key], list) else [row[key]]:
            if name:
                held.setdefault(name, []).append(row)
    return [{"_title": name, "name": name, "notes": [n["_title"] for n in found], "words": sum(n["words"] for n in found),
             "created_at": min((n["created_at"] for n in found), default=None), "last_used": max((n["created_at"] for n in found), default=None), "used_on": [n["created_at"] for n in found], **extra(name)} for name, found in held.items()]


def _links(book: Book) -> list[dict]:
    """One row for each two notes joined: a link to a private or binned note is not among them."""
    notes = {row["id"]: row for row in book.rows("note")}
    rows = [row for row in book.select(EntryLink) if row["source_entry_id"] in notes and row["target_entry_id"] in notes]
    for row in rows:
        a, b = notes[row["source_entry_id"]], notes[row["target_entry_id"]]
        row.update(_title=f"{a['_title']} to {b['_title']}", _open=a["_open"], note=a["_title"], space=a["space"])
    return rows


def _tag_rows(book: Book) -> list[dict]:
    return _held_by(book, "tags", (), lambda name: {"_open": f"#/notes?tag={name}"})


def _category_rows(book: Book) -> list[dict]:
    return _held_by(book, "category", _categories(book).values(), lambda name: {"_open": ""})


def _space_rows(book: Book) -> list[dict]:
    return _held_by(book, "space", _spaces(book).values(), lambda name: {"_open": ""})


def _flashcards(book: Book) -> list[dict]:
    """The cards in the review queue and in saved decks. A card is due on a day, at no hour, and one past its day is due today, as the queue has it."""
    today = book.now.replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0)
    out = [*_queued_cards(book), *_deck_cards(book)]
    for row in out:
        row["due_at"] = max(row["due_at"].replace(hour=0, minute=0, second=0, microsecond=0), today) if row["due_at"] else None
    return out


def _queued_cards(book: Book) -> list[dict]:
    """A queued card's words are read from its note again, so a rewritten note leaves none behind."""
    notes = {row["id"]: row for row in book.rows("note")}
    asked: dict[int, dict[str, str]] = {}
    out = []
    for row in book.select(ReviewCard, order=ReviewCard.due):
        note = notes.get(row["entry_id"])
        if note is None:
            continue
        if note["id"] not in asked:
            asked[note["id"]] = {study.card_key(card): card.q for card in study.cards(note["content"])}
        if q := asked[note["id"]].get(row["key"]):
            row.update(_title=q, due_at=row.pop("due"), _open=note["_open"], note=note["_title"], space=note["space"])
            out.append(row)
    return out


def _deck_cards(book: Book) -> list[dict]:
    from tessellate.repo import study as study_repo

    shown = study_repo.open_sources(book.session)
    out = []
    for doc in study_repo.marked_rows(book.session):
        record = study_repo.record_of(doc.properties)
        if not record or record["kind"] != "deck" or doc.id in _unseen(book, Document) or doc.archived_at or not shown(doc):
            continue
        day = study_repo.due_day(record, doc.created_at)
        row = {"_open": f"#/docs/{doc.id}", "note": doc.title.split(": ", 1)[-1], "space": _spaces(book).get(doc.workspace_id or "default", ""),
               "due_at": datetime.combine(day, datetime.min.time()) if day else None, "created_at": book.local(doc.created_at)}
        out.extend({"_title": line[6:].strip(), **row} for line in (doc.content or "").splitlines() if line.startswith("**Q:**"))
    return out


def _entities(book: Book) -> list[dict]:
    """The people, places and things the notes name: one a person cannot see a mention of is not among them."""
    notes = {row["id"]: row for row in book.rows("note")}
    named: dict[int, list[str]] = defaultdict(list)
    for entity, entry in book.session.execute(select(EntityMention.entity_id, EntityMention.entry_id).order_by(EntityMention.id)):
        if entry in notes:
            named[entity].append(notes[entry]["_title"])
    rows = [row for row in book.select(Entity, Entity.merged_into.is_(None), order=Entity.name) if row["id"] in named]
    for row in rows:
        row.update(_title=row["name"], _open="", notes=list(dict.fromkeys(named[row["id"]])))
    return rows


def _note_groups(book: Book) -> list[dict]:
    notes = {row["id"]: row["_title"] for row in book.rows("note")}
    members: dict[int, list[str]] = defaultdict(list)
    for group, entry in book.session.execute(select(NoteGroupMember.group_id, NoteGroupMember.entry_id).order_by(NoteGroupMember.added_at)):
        if entry in notes:
            members[group].append(notes[entry])
    rows = book.select(NoteGroup, order=NoteGroup.name)
    for row in rows:
        row.update(_title=row["name"], _open="", notes=members.get(row["id"], []), space=_spaces(book).get(row["workspace_id"], ""))
    return rows


def _revisions(book: Book) -> list[dict]:
    """Each kept earlier version of a note, never its words."""
    notes = {row["id"]: row for row in book.rows("note")}
    out = []
    for entry, at in book.session.execute(select(EntryRevision.entry_id, EntryRevision.created_at).order_by(EntryRevision.created_at)):
        if note := notes.get(entry):
            out.append({"_title": note["_title"], "_open": note["_open"], "note": note["_title"], "created_at": book.local(at), "category": note["category"], "tags": note["tags"], "space": note["space"]})
    return out


_TYPED = ("image", "images", "photo", "photos", "picture", "pictures", "pic", "pics", "screenshot", "screenshots")
_KINDS = [
    #: Before notes: "note groups" begins with a note's own word.
    Kind("group", NoteGroup, "note group", "note groups", ("note groups", "note group"), _note_groups, size="notes", holds="notes", shows=("notes",), worked=(_NOTES, _SPACE)),
    Kind("note", Entry, "note", "notes", ("notes", "note", "entries", "entry", "pages", "page"), _notes, holds="words", size="words",
         worked=(_TITLE, _TAGS, _CATEGORY, _SPACE, _WORDS, _LINKS, _FILES, _of("images", "images", *_TYPED), _of("pdfs", "PDFs", "pdf", "pdfs"),
                 _of("left", "tasks left", "tasks", "task", "open tasks", "boxes", "unticked boxes", "to dos", "todos", "todo", "to do", "checkboxes", "left to do"), _of("boxes", "checklist", "checklists", "tick list")), shows=("words", "category", "created_at"),
         parts=(Part("checklist", "checklists", ("checklists", "checklist", "tick lists", "tick list"), "checklist", True),)),
    Kind("reminder", Reminder, "reminder", "reminders", ("reminders", "reminder", "to dos", "todos"), _reminders, when="due_at", shows=("due_at", "recurring", "priority", "location"),
         worked=(_NOTE, _ON_DOCUMENT, _SPACE, _of("status:text", "status", "state")), parts=(Part("event", "events", ("events", "event", "appointments", "appointment", "meetings"), "kind", "event"),)),
    Kind("document", Document, "document", "documents", ("documents", "document", "docs", "doc"), _documents, size="words", holds="words", shows=("words", "category", "created_at"), tabled=("file_type", "updated_at"),
         worked=(_TITLE, _TAGS, _CATEGORY, _SPACE, _WORDS), parts=(Part("code file", "code files", ("code files", "code file", "scripts", "script"), "code", True),)),
    Kind("board", Entry, "board", "boards", ("boards", "board"), _boards, size="things", holds="things", shows=("type", "things", "created_at"),
         worked=(_TITLE, _TAGS, _CATEGORY, _SPACE, _of("cards", "cards", "card"), _of("things:number", "items", "item", "things on it", "things"), _of("type:text", "kind", "type")),
         parts=(Part("mind map", "mind maps", ("mind maps", "mind map", "mindmaps", "mindmap", "maps", "map"), "map", True), Part("board", "boards", ("whiteboards", "whiteboard"), "map", False))),
    Kind("file", Attachment, "file", "files", ("files", "file", "attachments", "attachment", "uploads"), _files, size="size", shows=("size", "note"),
         worked=(_NOTE, _TAGS, _CATEGORY, _SPACE), parts=(Part("image", "images", _TYPED, "mime", "image"), Part("PDF", "PDFs", ("pdfs", "pdf", "pdf files"), "mime", "PDF"),
                                                      Part("video", "videos", ("videos", "video"), "mime", "video"))),
    Kind("recording", Recording, "recording", "recordings", ("recordings", "recording", "voice notes", "voice memos", "voice memo", "voice note", "audio"), _recordings, size="duration_ms", shows=("duration_ms", "created_at", "note"),
         worked=(_NOTE, _TAGS, _CATEGORY, _SPACE)),
    Kind("contact", Contact, "contact", "contacts", ("contacts", "contact", "address book"), _contacts, shows=("description", "phone", "email"),
         worked=(_of("phone", "phone number", "phone", "phone numbers", "number", "mobile", "mobile number", "cell"), _of("email", "email", "email address", "emails", "e-mail", "mail", "email addresses"),
                 _of("address", "address", "addresses", "home address"), _of("link", "link", "links", "website"), _SPACE)),
    Kind("goal", Goal, "goal", "goals", ("goals", "goal", "targets"), _goals, when="created_at", size="steps", holds="steps", shows=("steps", "target_date"),
         worked=(_of("steps", "steps", "step", "tasks", "checklist", "items"), _of("steps_done:number", "steps done"), _of("progress:text", "progress"), _of("left", "steps left", "steps to go", "left"))),
    Kind("bookmark", Bookmark, "bookmark", "bookmarks", ("bookmarks", "bookmark", "saved links", "saved link", "saved pages"), _bookmarks, shows=("group_name", "created_at"), worked=(_TAGS, _SPACE)),
    Kind("chat", Conversation, "chat", "chats", ("chats", "chat", "conversations", "conversation"), _chats, size="messages", holds="messages", shows=("messages", "folder", "created_at"),
         worked=(_of("messages:number", "messages", "message", "length", "long", "turns"), _SPACE)),
    Kind("link", EntryLink, "link", "links", ("links", "link", "connections", "connection"), _links, shows=("created_at",), worked=(_SPACE,)),
    Kind("tag", Entry, "tag", "tags", ("tags", "tag", "hashtags", "hashtag", "labels"), _tag_rows, size="notes", holds="notes", shows=("notes",), worked=(_NOTES, _WORDS, _of("last_used:date", "last used"), _USED_ON)),
    Kind("category", Category, "category", "categories", ("categories", "category"), _category_rows, size="notes", holds="notes", shows=("notes",), worked=(_NOTES, _WORDS, _of("last_used:date", "last used"), _USED_ON)),
    Kind("space", Space, "space", "spaces", ("spaces", "space", "workspaces", "workspace"), _space_rows, size="notes", holds="notes", shows=("notes",), worked=(_NOTES, _WORDS)),
    Kind("flashcard", ReviewCard, "flashcard", "flashcards", ("flashcards", "flashcard", "flash cards", "flash card", "review cards", "review card"), _flashcards, when="due_at",
         shows=("note", "due_at"), worked=(_of("due_at:date", *_CALLED["due_at"]), _NOTE, _SPACE)),
    Kind("entity", Entity, "entity", "entities", ("entities", "entity"), _entities, size="notes", holds="notes", shows=("kind", "notes"),
         parts=(Part("person", "people", ("people", "persons", "person"), "kind", "person"),),
         worked=(_of("kind:text", "type", "kind"), _NOTES)),
    Kind("revision", EntryRevision, "revision", "revisions", ("revisions", "revision", "versions", "version"), _revisions, shows=("created_at",),
         worked=(_NOTE, _TAGS, _CATEGORY, _SPACE)),
]
#: Tag, category and space rows are their notes counted: the model's own columns say nothing of them.
#: An entity's and a revision's columns say nothing a row does not.
_COUNTED = {"tag", "category", "space", "revision", "entity"}


def _with_fields(kind: Kind) -> Kind:
    own = {} if kind.key in _COUNTED else _mapped(kind.model)
    return replace(kind, fields={**{f.key: f for f in kind.worked}, **{k: f for k, f in own.items() if k not in {w.key for w in kind.worked}},
                                 **({"created_at": Field("created_at", "date", _CALLED["created_at"])} if kind.key in _COUNTED else {})})


KINDS: dict[str, Kind] = {kind.key: _with_fields(kind) for kind in _KINDS}

#: The tables a kind above is read with, as one of its fields.
PARTS = frozenset("entry_properties goal_items whiteboard_nodes whiteboard_sketches whiteboard_objects media_uploads entity_mentions note_group_members".split())
#: Tables no question reads as a kind of thing: the app's own records, copies of what a kind already says, and what the
#: app worked out about a note. A new table fails `tests/test_query_kinds.py` until it is a kind, a part or named here.
LEFT_OUT = frozenset(
    "activity_runs ask_turns audit_log binned_readings board_libraries board_library_items board_library_marks chunk_vectors citation_styles contact_interactions contact_notes contact_relations "
    "derived_facts document_ai_edits document_ask_turns document_bookmarks document_links document_revisions document_vectors embeddings embeddings_staged "
    "entry_bookmarks entry_categories entry_dates entry_opens goal_links goal_notes job_run_log job_runs jobs night_runs "
    "note_scores note_types page_reads promise_marks relation_types stays_home tensions user_preferences users vault web_pages".split()
)

_READ = (Entry, Reminder, Document, Attachment, MediaUpload, Recording, Contact, Goal, GoalItem, Bookmark, Conversation, Category, Space, EntryLink, EntryProperty, WhiteboardNode, WhiteboardSketch, WhiteboardObject,
         ReviewCard, Entity, EntityMention, NoteGroup, NoteGroupMember, EntryRevision)
_BOOKS: dict[tuple, tuple[tuple, Book]] = {}
_BOOKS_MAX = 2
#: A lock or sign-out drops the rows kept: some were read inside a private space.
vault.ended_hooks.append(lambda _tokens: _BOOKS.clear())


def book(session: Session, now: datetime) -> Book:
    """The notebook as tables, kept while nothing it is read from has been written: a follow-on reads no row twice."""
    now = clock.on_users_zone(now)
    where = (scope(session), str(now.tzinfo), own_space(session))
    #: The day too: a card past its day is due on the day it is read.
    seen = (now.date(), tuple(writes(model) for model in _READ), session.execute(select(func.count(Entry.id), func.max(Entry.updated_at))).one())
    held = _BOOKS.get(where)
    if held and held[0] == seen:
        #: This request's own session and clock over the rows already read: another thread may be reading them too.
        again = Book(session, now)
        again._held, again._made, again._values = held[1]._held, held[1]._made, held[1]._values
        return again
    made = Book(session, now)
    _BOOKS.pop(where, None)
    while len(_BOOKS) >= _BOOKS_MAX:
        _BOOKS.pop(next(iter(_BOOKS)))
    _BOOKS[where] = (seen, made)
    return made
