"""The notes behind an answer the composer is unsure of, for the model (L-chat-495).

CHAT_PLAN decision 75: with a model up it leads and the composer's facts are
only labelled context. A count or a worked sum is exact and goes to the model
as facts it must not change (`librarian.FACTS_BRIEF`). A list the composer read
out of the notes ("what is on 15 December", "summarise my week") is its reading,
which can be wrong ("my uni days this week are Tuesday and Thursday" under a
Tuesday's date): that goes as a draft, with the notes it read, so the model can
drop a line a note does not bear out (`librarian.FACTS_DRAFT_BRIEF`).
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core import first_line
from tessellate.core.note_marks import NOTE_TARGET
from tessellate.repo import visible_notes

#: How many notes ride with a draft; the prompt budget cuts each in `librarian`.
_MOST = 6
_COUNT_ASK = re.compile(r"\b(?:how many|how much|count|number of|total)\b", re.I)


def unsure(prepared: dict) -> bool:
    """An activity review, or a read tool's rows with no count on them (a dated
    reading, not "list my work notes", whose filed list is exact)."""
    stats, read = prepared.get("stats"), prepared.get("tool_read") or []
    if stats is not None:
        return stats.get("kind") == "activity"
    return bool(read) and not any(isinstance(e, dict) and e.get("counts") for e in read)


def needs_figure(prepared: dict, listed: bool, drafted: bool, question: str) -> bool:
    """Whether the model's words must say a figure: a statistic with no list
    under it, unless it is a draft of the notes no figure was asked of
    ("summarise my week" asks none; "how many" does)."""
    if prepared.get("stats") is None or listed:
        return False
    return not drafted or bool(_COUNT_ASK.search(question or ""))


def notes_for(session: Session, prepared: dict, facts: str) -> list[tuple[str, str]]:
    """(title, text) of the visible notes the draft names, linked or listed, in its order."""
    if not unsure(prepared):
        return []
    ids = [int(n) for n in NOTE_TARGET.findall(facts)]
    ids += [f["id"] for f in (prepared.get("stats") or {}).get("facts") or [] if isinstance(f, dict) and isinstance(f.get("id"), int)]
    ids = list(dict.fromkeys(ids))[:_MOST]
    found = dict(visible_notes.by_ids(session, ids)) if ids else {}
    return [(_title(found[i]), found[i]) for i in ids if found.get(i)]


def _title(content: str) -> str:
    first = first_line.of(content)
    return first.lstrip("# ").strip()[:80] or "Untitled note"
