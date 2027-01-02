"""What an answer drew on: the cited notes and documents by id, title and body, the related
row under them, and the name every closing line gives a note.

Moved from `chat_said.py` (file-size ratchet, 2026-12-20): the code is unchanged. Imports run one
way: `chat_said` and the service read from here, never back.
"""

from __future__ import annotations


from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.ai import composer_frame, composer_read, realise
from tessellate.api import chat_related
from tessellate.repo import documents as documents_repo
from tessellate.repo import visible_notes


def _closing_name(content: str) -> str:
    """What a next-step line and the Open chip call a note: its heading, a
    whole short first line, or, for a title-less note, the one name every
    surface gives it (`composer_frame.clipped_words`, R3-15; never its date,
    INBOX 1441)."""
    if not composer_frame.title_line(content):
        return composer_frame.clipped_words({"content": content})
    name, _ = composer_read._title(content)
    return realise.cut_title(name.strip(), 60) if name.strip() else ""


def _cited_ids(result: dict) -> list[tuple[str, int]]:
    """(kind, id) of what an answer drew on, in the order it cited them: a
    document's id is another table's, and reading it as a note's named an
    unrelated note in the closing line (INBOX 1357)."""
    ids: list[tuple[str, int]] = []
    for row in result.get("grounding") or []:
        #: A recording, file or other item is no note: its id would name the note that shares it (L-chat-666).
        if row.get("kind") not in (None, "note", "board", "map", "document"):
            continue
        try:
            key = ("document" if row.get("kind") == "document" else "entry", int(row.get("note_id")))
        except (TypeError, ValueError):
            continue
        if key not in ids:
            ids.append(key)
    return ids


def _cited_titles(session: Session, result: dict) -> list[str]:
    """The titles of the notes an answer drew on, in the order it cited them."""

    titles: list[str] = []
    for kind, nid in _cited_ids(result)[:3]:
        if kind == "document":
            doc_title = documents_repo.title_of(session, nid)
            title = realise.cut_title(doc_title.strip(), 60) if doc_title is not None else ""
        else:
            content = visible_notes.content_of(session, nid)
            title = _closing_name(content) if content is not None else ""
        if title:
            titles.append(title)
    return titles


def _cited_bodies(session: Session, result: dict) -> list[tuple[str, str]]:
    """(title, text) of the notes an answer drew on, for Detailed's supporting sentences."""

    out: list[tuple[str, str]] = []
    for kind, nid in _cited_ids(result)[:3]:
        content = visible_notes.content_of(session, nid) if kind != "document" else None
        if content is not None and (title := _closing_name(content)):
            out.append((title, content))
    return out


def _name_documents(session: Session, rows: list[dict]) -> None:
    """A document row a digest quoted names its document, as the composer's own
    rows do, so the page can draw it as a source card (INBOX 1466)."""
    for row in rows:
        if row.get("kind") == "document" and not row.get("title"):
            doc_title = documents_repo.title_of(session, row.get("note_id"))
            row["title"] = (doc_title or "Untitled") if doc_title is not None else ""


def _linked_unless_walk(req, result, shown) -> list:
    """The related row, except under a walk along a traced path (it names only
    the path's notes) or a date or count list (L-chat-494). `shown` are the
    answer's matching records: they are on the page already, in their own list."""
    if req.body.path_steps is not None or chat_related.no_panel(result):
        return []
    seen = frozenset(row.id for row in shown if getattr(row, "kind", None) in (None, "", "note"))
    return _linked_notes(req.session, result, req.question, seen)


def _linked_notes(session: Session, result: dict, asked: str, shown: frozenset[int]) -> list[dict]:
    """The notes linked to the ones an answer cited, not cited themselves (INBOX
    1466), each with why it is there (L-chat-494): the related row under a
    composed answer, which a model's answer has no use for."""
    return linked_to(session, {nid for kind, nid in _cited_ids(result) if kind == "entry"}, asked, shown)


def note_name(content: str) -> str:
    """What a row of the related notes calls one."""
    return _closing_name(content) or "Untitled note"


def linked_to(session: Session, cited: set[int], asked: str = "", shown: frozenset[int] = frozenset()) -> list[dict]:
    """The same row for a set of notes, asked by the panel beside a chat (`GET /chat/related`)."""
    return chat_related.items(session, cited, note_name, asked, shown) if cited else []


_CHECKLIST = task_line.TASK


def _first_cited_has_list(session: Session, result: dict) -> bool:
    """Whether the first note an answer cited keeps a checklist: "What is left
    in it" is a question only such a note answers (audit 1031 C47)."""

    for kind, nid in _cited_ids(result)[:1]:
        if kind != "document":
            content = visible_notes.content_of(session, nid)
            return bool(content is not None and _CHECKLIST.search(content))
    return False
