"""What the notes say the person still needs to do, for the to-do list (L-chat-7963): "I need to renew the passport" with no
tick box, promise or reminder of its own. Apart from `ai/open_jobs.py`, which `ai/told_done.py` reads and this reads both."""

from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.ai import open_jobs, promises, promises_read, told_done
from tessellate.core import clock

#: What a note says has to be done, where "I want to learn the cello" is a wish: the plan openers that are a need.
_NEEDS = re.compile(r"\b(?:need to|have to|has to|must|got to|gotta|ought to|should|forget to|remember to|to-?do)\b", re.IGNORECASE)
_NEED_WORDS = ("need to", "have to", "must ", "got to", "gotta", "ought to", "should ", "forget to", "remember to", "to do", "todo", "to-do")
#: A need this old with nothing done about it is an insight's to raise (`ai/insights.py`), not today's list.
_FRESH = timedelta(days=90)


def needed(session: Session, title) -> list[dict]:  # noqa: ANN001
    """What the notes of the last months say the person needs to do, each neither marked done nor done by a later note."""
    from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape

    fresh = (*open_jobs.readable(), Entry.created_at >= clock.utc() - _FRESH)
    says = or_(*(Entry.content.ilike(f"%{like_escape(w)}%", escape=LIKE_ESCAPE) for w in _NEED_WORDS))
    notes = session.scalars(select(Entry).where(*fresh, says).order_by(Entry.id.desc()).limit(open_jobs.NOTES)).all()
    marks = promises.rows.marks(session)
    found = [need for note in notes for need in _of_note(note, marks, title)]
    if not found:
        return []
    since = min(i["id"] for i in found)
    after = session.execute(select(Entry.id, Entry.content).where(*fresh, Entry.id > since).order_by(Entry.id.desc()).limit(open_jobs.NOTES))
    later = [(i, told_done.deeds(text)) for i, text in after]
    return [f for f in found if not any(i > f["id"] and any(told_done.settled(d, f) for d in deeds) for i, deeds in later)]


def _of_note(note, marks: dict, title) -> list[dict]:  # noqa: ANN001
    """The needs one note names that carry no mark of their own."""
    found = []
    for sentence in promises_read.sentences(note.content or ""):
        words = open_jobs.plan_words(sentence) if _NEEDS.search(sentence) else ""
        if words and not (marks.get((note.id, promises.key_of(sentence))) or ("",))[0]:
            found.append({"kind": "plan", "id": note.id, "text": realise.opening(words), "where": title(note), "said": [(note.id, sentence)]})
    return found


def beside(session: Session, listed: list[dict], title) -> tuple[list[promises.Promise], list[dict]]:  # noqa: ANN001
    """The open promises, and the needs, that are none of the reminders and tick boxes already `listed`."""
    book = promises.ledger(session)
    fresh = {p.id: p for p in book.promises if p.state(book.today) == "open"}
    own = open_jobs.joined([*(p for p in open_jobs.of_promises(session) if p["promise"] in fresh), *needed(session, title)])
    rows = [r for r in own if not any(open_jobs.same_place(r, other) for other in listed)]
    return [fresh[r["promise"]] for r in rows if r["kind"] == "promise"], [r for r in rows if r["kind"] == "plan"]
