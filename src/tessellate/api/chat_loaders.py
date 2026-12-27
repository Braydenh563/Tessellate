"""The note, goal, reminder, document, link and board rows a chat answer reads,
shaped as the composer wants them (INBOX 1351), out of `chat_extra.py` (L624,
the 800-line bar). Imports no composer module."""

from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import _visible
from tessellate.core import cjk, deps, text_memo
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import Category, Entry, writes
from tessellate.core.read_scope import scope
from tessellate.entry import reminder_events
from tessellate.repo import chat_pool as chat_pool_repo
from tessellate.repo import reminders as reminder_repo

NOTE_LIMIT = 400
log = logging.getLogger("tessellate.chat")


def _wall(at):  # noqa: ANN001, ANN202
    """A stored time on the person's own clock: read raw, a note written at 9 in the morning in Hobart was "yesterday"."""
    return loaded_users_clock(at).replace(tzinfo=None) if at else None


def _shaped(rows: list[tuple]) -> list[dict]:
    return [{"id": i, "content": c or "", "created_at": _wall(made), "category": cat or "", "archived": gone is not None, "draft": bool(draft), "tags": _tags(tags), "edited_at": _wall(edited)}
            for i, c, made, cat, gone, draft, tags, edited in rows]


#: The newest-notes rows, kept until a note or a category changes (L-general-2206): a turn reads this pool in up to
#: three answer shapes (`notebook_events`, `money_events`, the digest), each a 400-note query, and four concurrent
#: chats at 1,200 notes made `GET /statistics` 2.4 s. Rows, not the shaped dicts, so no caller can change what the next
#: turn reads.
_POOL_MEMO: dict = {}
text_memo.register(_POOL_MEMO.clear)


def _notes(session: Session) -> list[dict]:
    key = (scope(session), writes(Entry), writes(Category))
    rows = _POOL_MEMO.get("rows")
    if _POOL_MEMO.get("key") != key or rows is None:
        rows = chat_pool_repo.newest_notes_with_category(session, tuple(_visible()), NOTE_LIMIT)
        _POOL_MEMO.update(key=key, rows=rows)
    return _shaped(rows)


def _older_open(session: Session, pool: list[dict]):  # noqa: ANN202
    """The notes with an unticked box past the newest NOTE_LIMIT: "what is left" counts every open item, so it
    reads them too (L-general-526). Read only when asked for, and only when the pool was cut."""
    def older() -> list[dict]:
        if len(pool) < NOTE_LIMIT:
            return []
        return _shaped(chat_pool_repo.open_box_notes_outside(session, tuple(_visible()), [n["id"] for n in pool]))

    return older


def _open_more(session: Session):  # noqa: ANN202
    from tessellate.ai import open_work  # noqa: PLC0415

    return lambda: open_work.beyond_notes(session, _goals(session))


def _open_said(session: Session):  # noqa: ANN202
    from tessellate.ai import open_needs, promises, promises_ask, study  # noqa: PLC0415

    def said(listed: list[dict]) -> tuple[list[str], list[str]]:
        owed, needed = open_needs.beside(session, listed, lambda note: study.note_title(note.content or ""))
        book = promises.ledger(session)
        return [promises_ask.row(book, p) for p in owed], [f"- {n['text']} ([{n['where']}](#/notes/{n['id']}))" for n in needed]

    return said


def _open_doing(session: Session):  # noqa: ANN202
    from tessellate.ai import open_needs, study  # noqa: PLC0415

    def doing(said: str) -> tuple[str, list[str] | None] | None:
        if not (verb := open_needs.doing(said)):
            return None
        rows = open_needs.still_to(session, verb, lambda note: study.note_title(note.content or ""))
        return verb, [open_needs.line(r) for r in rows] if rows or open_needs.on_a_list_or_nowhere(verb, _notes(session)) else None

    return doing


def _documents_made(session: Session):  # noqa: ANN202
    """The documents made on some days, as note-shaped rows: a list by date names them beside the notes (L-chat-315)."""
    from tessellate.repo import documents as documents_repo

    def made(first, last) -> list[dict]:  # noqa: ANN001
        return [{"id": d.id, "content": f"{d.title}\n\n", "created_at": _wall(d.created_at), "kind": "document", "archived": False}
                for d in documents_repo.made_between(session, first, last, 8)]

    return made


def _documents_of(session: Session):  # noqa: ANN202
    """The live documents of one file type, newest edit first (L-chat-339: "my diagrams" is the .mmd store)."""
    from tessellate.repo import documents as documents_repo

    return lambda file_type: [{"id": d.id, "title": d.title} for d in documents_repo.live(session, limit=40, file_type=file_type)]


def _documents_read(session: Session):  # noqa: ANN202
    from tessellate.repo import documents as documents_repo
    from tessellate.repo import study as study_repo

    def read() -> list[dict]:
        rows = documents_repo.live(session, limit=200, file_type="md")
        #: A saved set from a note now private is never quoted (L-chat-3668).
        held = study_repo.held_ids(session, {d.id for d in rows})
        return [{"id": d.id, "title": d.title or "Untitled", "content": d.content or ""} for d in rows if d.id not in held]

    return read


def _tags(raw: str | None) -> list[str]:
    """A note's tags (the column is a JSON array); none when it is not one."""
    try:
        got = json.loads(raw or "[]")
    except ValueError:
        return []
    return [str(t) for t in got] if isinstance(got, list) else []


def _goals(session: Session) -> list[dict]:
    """Every goal and list, open and achieved, shaped as the Goals tab reads them (`repo.goals.shape`)."""
    from tessellate.repo import goals as goals_repo

    return goals_repo.page(session, state="all")["goals"]


def _reminders(session: Session) -> list[dict]:
    #: Their times on the person's clock, as the chat's `now` is: read as stored (UTC), an evening's reminder was "tomorrow at 2am".
    from tessellate.ai.reminder_private import reminder_texts

    rows = reminder_repo.every(session, include_done=True, limit=300)
    #: One kept on a private note is said without its words or its place, as every other lister says it.
    words = reminder_texts(session, rows)
    return [{"id": r.id, "text": words[r.id], "due_at": _wall(r.due_at), "done": r.done, "entry_id": r.entry_id, "priority": r.priority,
             "created_at": _wall(r.created_at), "done_at": _wall(r.done_at), "kind": reminder_events.said_kind(r), "end_at": _wall(r.end_at), "location": (r.location or "") if words[r.id] == (r.text or "") else "",
             "recurring": r.recurring, "repeat_day": r.repeat_day, "skip_dates": r.skip_dates,
             "repeat_zone": r.repeat_zone} for r in rows]


def _links(session: Session) -> list[dict]:
    from tessellate.repo import relations as relations_repo

    return [{"source": r.source_entry_id, "target": r.target_entry_id, "reason": r.reason, "created_at": _wall(r.created_at)} for r in relations_repo.all_rows(session)]


def _documents(session: Session) -> list[dict]:
    from tessellate.repo import documents as documents_repo

    return [{"id": d.id, "title": d.title, "file_type": d.file_type, "created_at": _wall(d.created_at), "updated_at": _wall(getattr(d, "updated_at", None)),
             "words": cjk.prose_word_count(d.content)} for d in documents_repo.live(session, limit=200)]


def _boards(session: Session) -> list[dict]:
    """Every board and mind map that is not private, with how many cards, sketches and objects it holds (L-chat-636)."""
    from tessellate.ai import activity
    from tessellate.repo import visible_notes
    from tessellate.repo import whiteboard as whiteboard_repo

    nodes, sketches, objects, _links_, touched = whiteboard_repo.board_stats(session)
    rows = visible_notes.all_rows(session, boards=True)
    #: A board is changed by its cards, sketches and objects, not only its own row: "edited between" reads both.
    return [{"id": e.id, "title": activity._title_of(e.content), "kind": e.board_kind, "created_at": _wall(e.created_at),  # noqa: SLF001
             "updated_at": max(filter(None, (e.updated_at, touched.get(e.id))), default=None),
             "items": nodes.get(e.id, 0) + sketches.get(e.id, 0) + objects.get(e.id, 0)} for e in rows]


def _near(session: Session):  # noqa: ANN202
    """The ids of notes near a phrase by meaning, through the app's own meaning search (None without one)."""
    def near(text: str) -> list[int] | None:
        from tessellate.search import search_manager

        try:
            found = search_manager.semantic_search(session, text, deps.get_embeddings(), limit=20)
        except Exception as exc:  # noqa: BLE001  # no embedder: the words alone match
            log.debug("meaning search unavailable (%s); the words alone match", exc)
            return None
        return [entry.id for entry, _score in found] if found else None

    return near
