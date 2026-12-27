"""`/list` with several kinds and a filter (L-chat-1573).

    /list notes documents                      two sections
    /list notes and boards edited last week    only what changed in the span
    /list meetings with "night guard"          only what holds the phrase
    /list notes documents edited May with invoice

A plain single kind ("/list boards") stays the sentence "list my boards" for
the whole turn (`slash_extra._list_said`); everything here is answered by the
command itself from the stores, one section per kind, so a span and a phrase
mean the same thing for every kind. "Edited" is the last change a person made:
a note's `edited_at`, a document's or board's `updated_at`, a file's or a
reminder's made date (neither is edited in place).
"""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.ai.slash_more import SHOWN, _more, _notes, _window, note_title

#: What a typed word stands for; "meetings" has no sentence reader, so it lives only here.
KINDS = {
    "notes": "notes", "note": "notes",
    "documents": "documents", "document": "documents", "docs": "documents", "doc": "documents",
    "boards": "boards", "board": "boards", "whiteboards": "boards", "whiteboard": "boards",
    "maps": "mind maps", "map": "mind maps", "mind maps": "mind maps", "mind map": "mind maps", "mindmaps": "mind maps", "mindmap": "mind maps",
    "reminders": "reminders", "reminder": "reminders",
    "files": "files", "file": "files",
    "meetings": "meetings", "meeting": "meetings",
}  # fmt: skip
_TOKEN = re.compile(r"\"[^\"]*\"|“[^”]*”|\S+")
_JOINERS = {"and", "&", "plus"}


def _unquote(text: str) -> str:
    return text.strip().strip("\"“”").strip()


def _kinds_of(words: list[str]) -> list[str] | None:
    """Every word of the head as a kind (two-word kinds first, joiners and commas skipped), or None."""
    words = [w for w in (raw.strip(",").lower() for raw in words) if w and w not in _JOINERS]
    found: list[str] = []
    i = 0
    while i < len(words):
        pair = " ".join(words[i : i + 2])
        if pair in KINDS:
            kind, i = KINDS[pair], i + 2
        elif words[i] in KINDS:
            kind, i = KINDS[words[i]], i + 1
        else:
            return None
        if kind not in found:
            found.append(kind)
    return found or None


def parse(arg: str) -> tuple[list[str], str | None, str | None] | None:
    """`(kinds, span, phrase)` for the argument, or None when it is not that shape."""
    head: list[str] = []
    parts: dict[str, list[str]] = {}
    current = head
    for token in _TOKEN.findall(arg or ""):
        if token.lower() in ("edited", "with"):
            if token.lower() in parts:
                return None
            current = parts.setdefault(token.lower(), [])
        else:
            current.append(token)
    kinds = _kinds_of(head)
    if kinds is None:
        return None
    span = " ".join(parts["edited"]) if "edited" in parts else None
    phrase = _unquote(" ".join(parts["with"])) if "with" in parts else None
    if span == "" or phrase == "":
        return None
    return kinds, span, phrase


def plain_kind(arg: str) -> str | None:
    """The one kind of a bare "/list notes" (the sentence's), or None for anything combined."""
    got = parse(arg)
    if got is None or got[1] is not None or got[2] is not None or len(got[0]) != 1 or got[0][0] == "meetings":
        return None
    return got[0][0]


def _holds(phrase: str | None, *texts: str | None) -> bool:
    return phrase is None or any(phrase.lower() in (text or "").lower() for text in texts)


def _in(span: tuple[date, date] | None, moment: datetime | None) -> bool:
    return span is None or (moment is not None and span[0] <= moment.date() <= span[1])


def _row(link: str, title: str, tail: str = "") -> str:
    return f"- [**{title or 'Untitled'}**]({link}){tail}"


def _note_rows(session: Session, span, phrase, *, meetings: bool) -> list[str]:
    from tessellate.repo import properties

    entry, visible = _notes()
    rows = list(session.scalars(select(entry).where(*visible).order_by(func.coalesce(entry.edited_at, entry.created_at).desc(), entry.id.desc()).limit(500)))
    dates = properties.meeting_dates(session, [r.id for r in rows]) if meetings else None
    out = []
    for row in rows:
        if dates is not None and row.id not in dates:
            continue
        if not _in(span, row.edited_at or row.created_at) or not _holds(phrase, row.content):
            continue
        out.append(_row(f"#/notes/{row.id}", note_title(row.content or ""), f", {dates[row.id][1]}" if dates else ""))
    return out


def _document_rows(session: Session, span, phrase) -> list[str]:
    from tessellate.repo import documents

    return [_row(f"#/docs/{d.id}", d.title) for d in documents.live(session, limit=500) if _in(span, d.updated_at or d.created_at) and _holds(phrase, d.title, d.content)]


def _board_rows(session: Session, span, phrase, *, maps: bool) -> list[str]:
    from tessellate.ai import activity
    from tessellate.repo import visible_notes
    from tessellate.repo import whiteboard as whiteboard_repo

    touched = whiteboard_repo.board_stats(session)[4]
    out = []
    for e in visible_notes.all_rows(session, boards=True):
        if (e.board_kind == "map") != maps:
            continue
        moved = max(filter(None, (e.updated_at, touched.get(e.id))), default=e.created_at)
        if _in(span, moved) and _holds(phrase, e.content):
            out.append(_row(f"#/library/board/{e.id}", activity._title_of(e.content)))  # noqa: SLF001
    return out


def _reminder_rows(session: Session, span, phrase) -> list[str]:
    from tessellate.ai.reminder_private import spoken
    from tessellate.repo import reminders

    return [f"- [**{r.text}**](#/reminders), {realise.day_and_month(r.due_at)}" for r in spoken(session, reminders.every(session, include_done=True, limit=500)) if _in(span, r.created_at) and _holds(phrase, r.text)]


def _file_rows(session: Session, span, phrase) -> list[str]:
    from tessellate.core.database import Attachment

    rows = session.scalars(select(Attachment).order_by(Attachment.created_at.desc(), Attachment.id.desc()).limit(500))
    return [_row(f"#/library/file/{a.id}", a.filename) for a in rows if _in(span, a.created_at) and _holds(phrase, a.filename)]


def _rows_for(session: Session, kind: str, span, phrase) -> list[str]:
    if kind == "notes":
        return _note_rows(session, span, phrase, meetings=False)
    if kind == "meetings":
        return _note_rows(session, span, phrase, meetings=True)
    if kind == "documents":
        return _document_rows(session, span, phrase)
    if kind in ("boards", "mind maps"):
        return _board_rows(session, span, phrase, maps=kind == "mind maps")
    if kind == "reminders":
        return _reminder_rows(session, span, phrase)
    return _file_rows(session, span, phrase)


def _said(span_said: str | None, phrase: str | None) -> str:
    return "".join([f" {span_said}" if span_said else "", f" with “{phrase}”" if phrase else ""])


def run(session: Session, arg: str, now: datetime, guide: str) -> str:
    read = parse(arg)
    if read is None:
        return guide
    kinds, span_arg, phrase = read
    span, span_said = None, None
    if span_arg is not None:
        window = _window(span_arg, now.date())  # noqa: SLF001
        if window is None:
            return f"I couldn't read “{span_arg}” as a day or a span. Try /list notes edited yesterday, /list documents edited last week or /list notes edited in March."
        span = (window[0], window[1])
        from tessellate.ai.slash_more import _when_said

        span_said = f"edited {_when_said(window[2])}"  # noqa: SLF001
    said = _said(span_said, phrase)
    sections = []
    for kind in kinds:
        rows = _rows_for(session, kind, span, phrase)
        if not rows:
            sections.append(f"No {kind}{said}.")
            continue
        sections.append(f"**{kind.capitalize()}**, {realise.count_word(len(rows))}{said}:\n\n" + "\n".join(rows[:SHOWN]) + _more(len(rows)))
    return "\n\n".join(sections)


__all__ = ["KINDS", "parse", "plain_kind", "run"]
