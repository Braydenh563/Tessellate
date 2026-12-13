"""What a note made on a day says, for an activity recap (split from activity.py for its size cap)."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import realise

_Event = tuple[datetime, str, str, str]  # activity's own row shape


_COUNT = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def _n(count: int) -> str:
    return _COUNT[count] if count < len(_COUNT) else str(count)


_NOTE_ID = re.compile(r"\(#/notes/(\d+)\)")
_LINE_MARKS = re.compile(r"^(?:[#*>+-]+\s*|\[[ xX]\]\s*)+")


def _first_sentence(text: str) -> str:
    #: A note of several lines is one sentence a line, never "Phone 020 7946 0011 Dentist check-up" run together (L189).
    #: Each line said plainly: no "## Actions." or "- Lena" markdown in a recap (L-chat-624); a heading
    #: over lines of its own is their label, not a sentence.
    raw = [line.strip() for line in text.splitlines() if line.strip()]
    lines = [" ".join(_LINE_MARKS.sub("", line).split()) for line in raw if not (line.startswith("#") and len(raw) > 1)]
    lines = [line for line in lines if line] or [" ".join(_LINE_MARKS.sub("", raw[0]).split())] if raw else []
    if len(lines) > 1:
        return realise.cut_title(". ".join(line.rstrip(".") if i + 1 == len(lines) else line.rstrip(".!?") for i, line in enumerate(lines)), 140)
    return realise.cut_title(re.split(r"(?<=[.!?])\s", lines[0] if lines else "", maxsplit=1)[0], 140)


_CHECK_ITEM = re.compile(r"^\s*[-*+]\s+\[(?P<box>[ xX])\]\s+(?P<item>.+?)\s*$")


def _checklist_gist(body: str) -> str:
    """A checklist said in words, not as its markdown (R9-16): its unticked items by name,
    or "all four done"; "" when the body is not made of checklist lines."""
    lines = [ln for ln in body.splitlines() if ln.strip()]
    found = [_CHECK_ITEM.match(ln) for ln in lines]
    if not lines or not all(found):
        return ""
    open_ = [m.group("item") for m in found if m.group("box") == " "]
    if not open_:
        return f"all {_n(len(found))} done"
    return f"{realise.join_items(open_)} still open"


def _glosses(session: Session, rows: list[_Event]) -> dict[str, str]:
    """The line a made note is said as on a "what did I do on 25 October":
    what the note says, not that it was made (audit 1030 Z28). A titled note
    is its link and its first sentence; one with no title is its sentence as
    the link."""
    from tessellate.ai import composer_read
    from tessellate.core.database import Entry

    found = {r[3]: int(m.group(1)) for r in rows if r[1] == "made" and r[2] == "note" and (m := _NOTE_ID.search(r[3]))}
    contents = dict(session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(set(found.values())))).all()) if found else {}
    said: dict[str, str] = {}
    for key, ident in found.items():
        content = str(contents.get(ident) or "")
        name, start = composer_read._title(content)  # noqa: SLF001
        body = (_checklist_gist(content[start:]) or _first_sentence(content[start:].strip())) if start else ""
        if start:
            said[key] = f"{key}: {body}" if body else key
        elif name:
            said[key] = f"[{realise.cut_title(content, 140).rstrip('.!?')}](#/notes/{ident})"  # its stop after the link, once (L-chat-624)
    return said


