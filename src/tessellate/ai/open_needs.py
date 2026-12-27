"""What the notes say the person still needs to do, for the to-do list (L-chat-7963): "I need to renew the passport" with no
tick box, promise or reminder of its own. Apart from `ai/open_jobs.py`, which `ai/told_done.py` reads and this reads both."""

from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.ai import open_jobs, promises, promises_deeds, promises_read, told_done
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
    return _not_done_since(session, found)


def _not_done_since(session: Session, found: list[dict]) -> list[dict]:
    """`found` without what a later note says was done."""
    from tessellate.core.database import Entry

    if not found:
        return []
    fresh = (*open_jobs.readable(), Entry.created_at >= clock.utc() - _FRESH)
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
            found.append({"kind": "plan", "id": note.id, "text": words[:1].upper() + words[1:], "where": title(note), "said": [(note.id, sentence)]})
    return found


def beside(session: Session, listed: list[dict], title) -> tuple[list[promises.Promise], list[dict]]:  # noqa: ANN001
    """The open promises, and the needs, that are none of the reminders and tick boxes already `listed`."""
    book = promises.ledger(session)
    fresh = {p.id: p for p in book.promises if p.state(book.today) == "open"}
    own = open_jobs.joined([*(p for p in open_jobs.of_promises(session) if p["promise"] in fresh), *needed(session, title)])
    rows = [r for r in own if not any(open_jobs.same_place(r, other) for other in listed)]
    return [fresh[r["promise"]] for r in rows if r["kind"] == "promise"], [r for r in rows if r["kind"] == "plan"]


#: The list a thing to do is kept on, where the list is not named for the doing: what is bought is on the shopping list.
_LISTS = {"buy": r"shop|grocer", "read": r"\bread", "watch": r"\bwatch", "pack": r"\bpack"}


def _list_of(verb: str) -> re.Pattern[str]:
    #: "Things to book", "bookings": a note named "A photo book of the trip" is no list of what to book.
    said = re.escape(verb)
    return re.compile(_LISTS.get(verb, rf"\b(?:to|still) {said}\b|\b{said}(?:ing)? list\b|\b{said}ings\b|^\W*{said}(?:ing)?\W*$"), re.IGNORECASE)


def on_a_list_or_nowhere(verb: str, notes: list[dict]) -> bool:
    """Whether nothing open of `verb` means there is nothing: an errand is, unless a note is the list for it, whose lines
    with no box still answer."""
    opens = (str(n.get("content") or "").lstrip("# \n").split("\n", 1)[0] for n in notes)
    return open_jobs.is_errand(verb) and not any(_list_of(verb).search(line) for line in opens)


#: Doings that ask for every open thing ("what have I not done yet"), or for no job at all.
_ANY_DOING = frozenset({"do", "finish", "complete", "tick", "sort", "remember", "know", "say", "write", "learn", "decide", "tell", "be", "see"})


def doing(said: str) -> str:
    """The plain form of the one doing asked after ("booked" is "book"); empty for one that asks for everything."""
    verb = promises_deeds.base(said)
    return "" if verb in _ANY_DOING else verb


def still_to(session: Session, verb: str, title) -> list[dict]:  # noqa: ANN001
    """What is open of one doing ("book", "pack"), one row a job: the reminders, tick boxes, promises and plans that say it,
    and every open box of the list kept for it."""
    from tessellate.ai import task_acts

    named = _list_of(verb)
    kind = promises_deeds.kind(verb)

    def fits(item: dict) -> bool:
        #: "Want to read: The Overstory, Tomorrow and Piranesi" is a list of its own, which its note answers title by title.
        if re.match(rf"{re.escape(verb)}\w*:", item["text"], re.I):
            return False
        if item["kind"] == "checklist" and named.search(title_of(item)):
            return True
        verbs = item.get("deeds") or {open_jobs.verb_and_words(open_jobs.plan_words(item["text"]) or item["text"])[0]}
        return any(v == verb or v and kind != "look" and promises_deeds.kind(v) == kind for v in verbs)

    def title_of(item: dict) -> str:
        return item["where"].removeprefix("in ")

    found = [i for i in task_acts.open_items(session, title) if fits(i)]
    return open_jobs.joined([*found, *filter(fits, _not_done_since(session, open_jobs.of_doing(session, verb, title)))])


def line(job: dict) -> str:
    """One job as its line of a list, with the note it is in to open: a note that is only the job is opened by its words."""
    note = job.get("entry_id") if job["kind"] == "reminder" else job["id"]
    text, where = job["text"].strip(), job["where"].removeprefix("in ")
    if note and where.casefold().rstrip(".…") in text.casefold():
        return f"- [{text}](#/notes/{note})"
    return f"- {text} ({f'[{where}](#/notes/{note})' if note else where})"
