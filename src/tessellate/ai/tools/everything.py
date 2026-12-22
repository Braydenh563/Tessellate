"""One lister for the whole notebook, and one for boards (L-chat-381).

The owner, 2026-12-07: "it needs to be able to interact with and read and
retrieve and advise you and perform actions for anything and everything in the
notebook", and "files and documents and, graph views, and recordings and more".
Each lister the agent had read one kind (notes, documents, files, ...), none
took an end date, and nothing crossed kinds, so "what did I make between 3 and
17 November" had no tool. `list_everything` walks every kind by the day it was
made or last edited; `list_boards` is the board and map half with their own
type; `object_history` (`history.py`) is the edit side.

Rows are `{kind, id, title, made, edited}` and always carry `kind` and `id` as
the tool that reads that kind wants them (a note id and a document id are
different spaces). Private things, the bin and an outside client's scope are
left out here once, as `_visible` does for notes.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import tessellate.ai.tools.windows as windows
from tessellate.ai.tools._common import DEFAULT_LIST_LIMIT, outside_reminder_clauses, WRITTEN_OR_EDITED, ToolError, _clip, _day_said, _limit_arg, _readable, mark_outside_documents, _visible, graph_view_names
from tessellate.core import config as cfg
from tessellate.core import deps, filetypes, mcp_scope
from tessellate.core.database import Attachment, Entry, MediaUpload, Reminder
from tessellate.core.database_models_more import Document, Recording, WhiteboardNode, WhiteboardObject
from tessellate.entry.manager_text import extract_title

#: The kinds a row can be, in the order a summary lists them.
KINDS = ("note", "meeting", "board", "map", "diagram", "document", "code", "deck", "file", "image", "audio", "recording", "reminder", "goal", "bookmark", "contact", "graph_view")

#: What a person or a model calls a kind, to the kind (after lower-casing and a trailing "s" is dropped).
_ALIASES = {
    "mindmap": "map", "mind map": "map", "whiteboard": "board", "canvas": "board",
    "flowchart": "diagram", "mermaid": "diagram", "chart": "diagram",
    "doc": "document", "text": "document", "script": "code", "source": "code", "source file": "code", "code file": "code",
    "quiz": "deck", "flashcard": "deck", "flashcard deck": "deck", "study set": "deck",
    "upload": "file", "attachment": "file", "pdf": "file", "spreadsheet": "file",
    "picture": "image", "photo": "image", "screenshot": "image", "scan": "image",
    "voice": "recording", "voice note": "recording", "memo": "recording", "sound": "audio",
    "list": "goal", "todo": "goal", "task": "goal", "to-do": "goal",
    "link": "bookmark", "person": "contact", "people": "contact",
    "view": "graph_view", "graph view": "graph_view", "saved view": "graph_view", "graph": "graph_view",
    "notes": "note", "all": "",
}
_DIAGRAM_TYPES = {"mmd"}


def kind_of(word) -> str:  # noqa: ANN001
    """The kind a word names: "" for every kind, or a name in `KINDS`; a word that names none is an error the model can fix."""
    text = " ".join(str(word or "").lower().replace("_", " ").split())
    if not text:
        return ""
    for candidate in (text, text[:-1] if text.endswith("s") else text, text[:-2] if text.endswith("es") else text):
        found = _ALIASES.get(candidate, candidate.replace(" ", "_"))
        if found in KINDS or found == "":
            return found
    raise ToolError(f"kind “{_clip(text, 30)}” is not one of: {', '.join(KINDS)}.")


def _naive(at: datetime | None) -> datetime | None:
    if at is None:
        return None
    return at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at


def on(at: datetime | None) -> str:
    """A stored instant as the day it fell on the user's calendar: "9 November"."""
    if at is None:
        return ""
    zone = cfg.user_now(deps.get_config()).tzinfo
    aware = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    return _day_said(aware.astimezone(zone).date())


def _edited(made: datetime | None, edited: datetime | None) -> datetime | None:
    """The edit stamp, or None when it is only the making (a stamp within a minute of it)."""
    made, edited = _naive(made), _naive(edited)
    if edited is None or made is None or (edited - made).total_seconds() < 60:
        return None
    return edited


class _Item:
    """One listed thing; `stamps` is made and edited, the two the window reads."""

    __slots__ = ("kind", "id", "title", "made", "edited", "extra", "body")

    def __init__(self, kind: str, row_id: int, title: str, made, edited=None, body: str = "", **extra) -> None:  # noqa: ANN001
        self.kind, self.id, self.title, self.body = kind, row_id, title, body
        self.made, self.edited, self.extra = _naive(made), _edited(made, edited), extra

    def latest(self) -> datetime:
        return max(stamp for stamp in (self.edited, self.made, datetime.min) if stamp is not None)

    def row(self) -> dict:
        out = {"kind": self.kind, "id": self.id, "title": self.title, "made": on(self.made), "made_at": self.made.isoformat() if self.made else None}
        if self.edited is not None:
            out["edited"] = on(self.edited)
            out["edited_at"] = self.edited.isoformat()
        return {**out, **self.extra}


def _title_of(text: str, fallback: str = "") -> str:
    return _clip(extract_title(text) or " ".join((text or "").split()) or fallback, 80)


def _scope(model_id) -> tuple:  # noqa: ANN001
    scoped = mcp_scope.current.get()
    return () if scoped is None else (model_id.in_(scoped),)


def _notes(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if not kinds & {"note", "meeting"}:
        return []
    from tessellate.entry import meetings
    from tessellate.entry import manager

    window = windows.clause(since, until, WRITTEN_OR_EDITED)
    query = select(Entry).where(*_visible(), *([] if window is None else [window]))
    out = []
    for entry in session.scalars(query):
        text = _readable(entry)
        kind = "meeting" if meetings.is_meeting(text, manager.entry_tags(entry)) else "note"
        if kind in kinds:
            out.append(_Item(kind, entry.id, _title_of(text, "Untitled note"), entry.created_at, entry.edited_at, text))
    return out


def board_items(session: Session, kinds: set[str] | None = None) -> list[_Item]:
    """Every live board and map, with its edit stamp: the latest of its own edit, a card placed or a drawing changed."""
    from tessellate.api.routes_whiteboard import _board_settings

    wanted = kinds or {"board", "map"}
    if not wanted & {"board", "map"}:
        return []
    boards = list(session.scalars(select(Entry).where(Entry.is_board.is_(True), Entry.is_deleted.is_(False), Entry.is_private.is_(False), *_scope(Entry.id))))
    nodes = dict(session.execute(select(WhiteboardNode.board_id, func.max(WhiteboardNode.created_at)).group_by(WhiteboardNode.board_id)).all())
    objects = dict(session.execute(select(WhiteboardObject.board_id, func.max(WhiteboardObject.updated_at)).group_by(WhiteboardObject.board_id)).all())
    counts = dict(session.execute(select(WhiteboardNode.board_id, func.count(WhiteboardNode.id)).group_by(WhiteboardNode.board_id)).all())
    out = []
    for entry in boards:
        kind = _board_settings(entry)[0]
        if kind not in wanted:
            continue
        stamps = [_naive(s) for s in (entry.edited_at, nodes.get(entry.id), objects.get(entry.id)) if s is not None]
        out.append(_Item(kind, entry.id, _title_of(_readable(entry), "Untitled board"), entry.created_at, max(stamps) if stamps else None, cards=counts.get(entry.id, 0)))
    return out


#: The kinds a `Document` row is listed as.
DOCUMENT_KINDS = frozenset({"document", "diagram", "code", "deck"})


def _documents(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if not kinds & DOCUMENT_KINDS:
        return []
    from tessellate.repo import study

    deck_ids = {d.id for d in study.marked_rows(session) if "study" in (d.properties or "")}
    window = windows.clause(since, until, (Document.created_at, Document.updated_at))
    query = select(Document).where(Document.deleted_at.is_(None), Document.is_private.is_(False), Document.sealed_by_space.is_(False), *([] if window is None else [window]))
    out = []
    for doc in session.scalars(query):
        ftype = filetypes.normalise(doc.file_type)
        kind = "deck" if doc.id in deck_ids else "diagram" if ftype in _DIAGRAM_TYPES else "code" if filetypes.is_code(ftype) else "document"
        if kind in kinds:
            out.append(_Item(kind, doc.id, _clip(doc.title or "Untitled", 80), doc.created_at, doc.updated_at, doc.content or "", file_type=ftype))
    return out


def _files(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if not kinds & {"file", "image", "audio"}:
        return []
    out = []
    window = windows.clause(since, until, (MediaUpload.created_at,))
    for up in session.scalars(select(MediaUpload).where(MediaUpload.board_only.is_(False), *([] if window is None else [window]))):
        kind = windows.file_kind(up)
        if kind in kinds:
            out.append(_Item(kind, up.id, _clip(up.original_name or up.filename, 80), up.created_at, source="upload", caption=_clip(up.caption or "", 80)))
    window = windows.clause(since, until, (Attachment.created_at,))
    pairs = session.execute(
        select(Attachment, Entry).join(Entry, Entry.id == Attachment.entry_id).where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), *([] if window is None else [window]))
    )
    for att, entry in pairs:
        kind = windows.file_kind(att)
        if kind in kinds:
            out.append(_Item(kind, att.id, _clip(att.filename, 80), att.created_at, source="attachment", attached_to_note=entry.id))
    return out


def _recordings(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if "recording" not in kinds:
        return []
    window = windows.clause(since, until, (Recording.created_at, Recording.updated_at))
    query = select(Recording).where(Recording.deleted_at.is_(None), *([] if window is None else [window]))
    return [
        _Item("recording", r.id, _clip(r.title or "Recording", 80), r.created_at, r.updated_at, seconds=round((r.duration_ms or 0) / 1000))
        for r in session.scalars(query)
    ]


def _reminders(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if "reminder" not in kinds:
        return []
    window = windows.clause(since, until, (Reminder.created_at,))
    query = select(Reminder).where(Reminder.deleted_at.is_(None), *outside_reminder_clauses(session), *([] if window is None else [window]))
    rows = session.scalars(query).all()
    from tessellate.ai.tools.tool_write import reminder_texts

    texts = reminder_texts(session, rows)
    return [_Item("reminder", r.id, _clip(texts[r.id], 80), r.created_at, due=on(r.due_at), done=bool(r.done)) for r in rows]


def _goals(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if "goal" not in kinds:
        return []
    from tessellate.core.database import Goal

    window = windows.clause(since, until, (Goal.created_at, Goal.done_at))
    query = select(Goal).where(*([] if window is None else [window]))
    return [_Item("goal", g.id, _clip(g.title, 80), g.created_at, g.done_at, goal_kind=g.kind, done=g.done_at is not None) for g in session.scalars(query)]


def _bookmarks(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    if "bookmark" not in kinds or mcp_scope.current.get() is not None:
        return []
    from tessellate.core.database import Bookmark
    from tessellate.search.index_core import _in_private_space

    window = windows.clause(since, until, (Bookmark.created_at,))
    query = select(Bookmark).where(*([] if window is None else [window]))
    return [
        _Item("bookmark", b.id, _clip(b.title or b.url, 80), b.created_at, body=f"{b.url} {b.note or ''} {b.tags or ''}", url=_clip(b.url, 200))
        for b in session.scalars(query)
        if not _in_private_space(b)
    ]


def _contacts(session: Session, since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    """Never a private contact (`search/extras.contacts`, the one reader of that rule)."""
    if "contact" not in kinds:
        return []
    from tessellate.search import extras

    return [
        _Item("contact", c.id, _clip(c.name, 80), c.created_at, c.updated_at, words, details=_clip(words.replace("\n", "; "), 200))
        for c, words in extras.contacts(session)
        if windows.inside([_naive(c.created_at), _naive(c.updated_at)], since, until) or not (since or until)
    ]


def _graph_views(since, until, kinds: set[str]) -> list[_Item]:  # noqa: ANN001
    """Saved graph views by name, from the settings mirror (the page keeps each view whole in its own browser and mirrors the names, L-chat-422); none have a date, so a window leaves them out."""
    if "graph_view" not in kinds or since or until:
        return []
    return [_Item("graph_view", n, _clip(name, 80), None) for n, name in enumerate(graph_view_names())]


def gather(session: Session, kinds: set[str], since=None, until=None) -> list[_Item]:  # noqa: ANN001
    """Every item of these kinds that was made or edited inside the window (no window: all of them)."""
    everything = {*KINDS} if not kinds else kinds
    items = [
        *_notes(session, since, until, everything),
        *board_items(session, everything),
        *_documents(session, since, until, everything),
        *_files(session, since, until, everything),
        *_recordings(session, since, until, everything),
        *_reminders(session, since, until, everything),
        *_goals(session, since, until, everything),
        *_bookmarks(session, since, until, everything),
        *_contacts(session, since, until, everything),
        *_graph_views(since, until, everything),
    ]
    return items


def _by_filter(items: list[_Item], by: str, since, until) -> list[_Item]:  # noqa: ANN001
    """Keep what the window holds by the stamp `by` names: made, edited, or either (the default)."""
    if not (since or until):
        return items
    keep = []
    for item in items:
        stamps = {"made": [item.made], "edited": [item.edited]}.get(by, [item.made, item.edited])
        if windows.inside(stamps, since, until):
            keep.append(item)
    return keep


def _by_arg(args: dict) -> str:
    by = str(args.get("by") or "").strip().lower()
    return by if by in ("made", "edited") else ""


def _summary(counts: dict[str, int]) -> str:
    """"3 notes, 1 board and 2 maps": what a person is told the window held."""
    parts = [f"{n} {kind.replace('_', ' ')}{'' if n == 1 else 's'}" for kind in KINDS if (n := counts.get(kind))]
    return "nothing" if not parts else parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _page(items: list[_Item], args: dict, default_limit: int = DEFAULT_LIST_LIMIT) -> tuple[list[dict], dict]:
    limit = _limit_arg(args, default=default_limit)
    offset = max(0, int(args.get("offset") or 0))
    items.sort(key=lambda i: (i.latest(), i.id), reverse=True)
    shown = items[offset : offset + limit]
    page = {"returned": len(shown), "total_matching": len(items), "offset": offset, "has_more": offset + len(shown) < len(items)}
    if page["has_more"]:
        page["next_offset"] = offset + len(shown)
    return [i.row() for i in shown], page


def _terms(query) -> list[list[str]]:  # noqa: ANN001
    """The words of a query, one list per alternative: "confirm email | Harbor" is two asks answered in one call."""
    return [words for part in str(query or "").lower().split("|") if (words := part.split())]


def _list_everything(session: Session, args: dict) -> dict:
    """Every kind of thing in the notebook by the day it was made or edited: "what did I make between 3 and 17 November"."""
    kinds = {k for part in str(args.get("kind") or "").replace("|", ",").split(",") if (k := kind_of(part))}
    since, until = args.get("since"), args.get("until")
    items = _by_filter(gather(session, kinds, since, until), _by_arg(args), since, until)
    if terms := _terms(args.get("query")):
        items = [i for i in items if any(all(w in f"{i.title} {i.body}".lower() for w in term) for term in terms)]
    counts: dict[str, int] = {}
    for item in items:
        counts[item.kind] = counts.get(item.kind, 0) + 1
    rows, page = _page(items, args)
    mark_outside_documents(session, (row["id"] for row in rows if row["kind"] in DOCUMENT_KINDS))
    window = windows.said(since, until)
    result = {
        "items": rows, "counts": counts, "summary": _summary(counts), **page,
        "note_to_model": "Each row's kind and id are what that kind's tool reads (a note id and a document id are different). `made` is the day it was created, `edited` the last change.",
        "label": f"ph:stack Listed everything{f' ({window})' if window else ''}",
    }
    if window:
        result["window"] = window
    return result


def _list_boards(session: Session, args: dict) -> dict:
    """Boards and maps, by type and by the day each was made or last changed: "what maps did I make this month"."""
    kind = kind_of(args.get("kind"))
    if kind and kind not in ("board", "map"):
        raise ToolError("kind is 'board' or 'map'; list_everything lists the other kinds.")
    since, until = args.get("since"), args.get("until")
    items = _by_filter(board_items(session, {kind} if kind else None), _by_arg(args), since, until)
    words = str(args.get("query") or "").lower().split()
    if words:
        items = [i for i in items if all(w in i.title.lower() for w in words)]
    counts: dict[str, int] = {}
    for item in items:
        counts[item.kind] = counts.get(item.kind, 0) + 1
    rows, page = _page(items, args)
    window = windows.said(since, until)
    return {
        "boards": rows, "counts": counts, "summary": _summary(counts), **page,
        "label": f"ph:squares-four Listed {kind + 's' if kind else 'boards and maps'}{f' ({window})' if window else ''}",
    }


def board_hits(session: Session, term: str, hit) -> list[dict]:  # noqa: ANN001
    """Boards whose name or kind matches `hit`; a name with a slip ("harbour roadmap") is the board it nearly spells."""
    import tessellate.ai.tools.names as names

    kind_words = {"board": "board whiteboard canvas", "map": "map mind map mindmap"}
    boards = board_items(session)
    near = None if any(hit(b.title) for b in boards) else names.fold(term, [b.title for b in boards])
    return [
        {"board_id": b.id, "board_title": b.title, "board_kind": b.kind, "cards": b.extra.get("cards", 0), "match": "the board itself"}
        for b in boards
        if hit(f"{b.title} {kind_words.get(b.kind, b.kind)} {b.kind}s") or b.title == near
    ]
