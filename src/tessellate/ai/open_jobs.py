"""What is still to do in the notebook, one row a job (L-chat-7963).

A job can be a tick box in a note, a promise, a plan ("I need to call the vet") and a reminder at once. Marking it done in
one place marks it in all of them (`ai/one_tick.py`), so an act that names a job is shown it once, whichever places it is in.
Read by `task_acts` ("tick off the vet") and by `told_done` ("I called the vet")."""

from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.ai import promises, promises_deeds, promises_read
from tessellate.ai.done_jobs import job_words, same_job
from tessellate.core import clock

#: How many notes with tick boxes, or that name a plan, are looked through: as the acts on tasks read them.
_NOTES = 500
#: "I need to call the vet", "Don't forget to call the vet", "To do: call the vet": what opens a plan, before its words.
_PLAN_LEAD = re.compile(
    r"^(?:(?:still|so|and|also|ok|right|really|to-?do|reminder)[:,]? )*(?:(?:i|we)(?:['’](?:m|re|ve|d|ll))? )?(?:(?:am|are|will|have|had|still|really|also|just|definitely|gonna) )*"
    r"(?:(?:need|want|have|has|had|plan|planning|hope|hoping|mean|meaning|intend|ought|going|got|trying|remember|don['’]?t forget|must remember|would like|like) to|should|must|gotta|gonna|wanna|better) "
    r"(?:(?:still|really|also|finally|just) )*(?P<job>\S.*)$",
    re.IGNORECASE,
)
_ENDS = re.compile(r"[\s.!;]+$")


def verb_and_words(text: str) -> tuple[str, frozenset[str]]:
    """A job's plain verb and the stems of what it is about: "Call the vet about Biscuit" is "call", {vet, biscuit}. A job
    that names no verb ("passport") gives its first word as both, so a caller holds it against either."""
    verb, rest = promises_deeds.longest(_plain(text))
    return verb, promises_read.words_of(rest)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s'’-]", " ", text.casefold()).split())


def plan_words(sentence: str) -> str:
    """"call the vet" of "I need to call the vet.", or "" when the sentence is no plan of the writer's."""
    found = _PLAN_LEAD.match(sentence.strip())
    return _ENDS.sub("", found["job"]) if found and "?" not in sentence else ""


#: Verbs of errands. A recipe and a manual are orders too ("Boil the pasta", "Clean the filter monthly").
_ERRANDS = frozenset({"hand", "back", "take", "call", "book", "pay", "buy", "renew", "cancel"})


def _ordered(sentence: str, verb: str) -> str:
    said = _plain(sentence)
    errand = verb and said.startswith(f"{verb} ") and promises_deeds.kind(verb) in _ERRANDS | {k.rstrip("e") for k in _ERRANDS}
    return _ENDS.sub("", sentence.strip()) if errand and "?" not in sentence and not re.search(r"\b(?:every|each|always|never|if|when)\b", said) else ""


def of_promises(session: Session, done: bool = False, *, side: str = promises.MINE) -> list[dict]:
    """The promises the person made (or, by `side`, was made) that are open, or with `done` those they marked done."""
    book = promises.ledger(session)
    return [
        {"kind": "promise", "id": said.entry_id, "promise": p.id, "text": p.what, "who": (who := book.names(p.owing)), "full": f"{who} {p.what}",
         "where": f"promised to {who}" if side == promises.MINE else f"promised by {who}",
         "said": [(s.entry_id, s.line.quote) for s in p.said], "deeds": p.deeds, "due": p.due}
        for p in book.promises for said in p.said[:1]
        if p.side == side and p.closed == done and not p.dropped and not (done and p.settled_by == "note")
    ]


def of_plans(session: Session, about: frozenset[str], title, done: bool = False, *, verb: str = "") -> list[dict]:  # noqa: ANN001
    """The plans whose sentence holds every word of `about`, in the notes; a sentence that only orders it ("Renew the
    passport before June") is one when `verb` is its own and an errand's. A notebook of thousands is asked for the notes
    that hold the longest of them, not read whole."""
    from tessellate.core.database import Entry
    from tessellate.entry import task_lines

    if not about:
        return []
    likely = max(about, key=len).rstrip("y")  # "puppy" is the stem of "puppies"
    notes = session.scalars(
        select(Entry)
        .where(Entry.content.ilike(f"%{likely}%"), Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.is_board.is_(False), Entry.archived_at.is_(None))
        .order_by(Entry.id.desc()).limit(_NOTES)
    ).all()
    marks = promises.rows.marks(session)
    found = []
    for note in notes:
        boxes = {t["text"] for t in task_lines.flat(task_lines.parse(note.content or ""))}
        for sentence in promises_read.sentences(note.content or ""):
            if sentence in boxes:
                continue
            words = plan_words(sentence) or _ordered(sentence, verb)
            if words and about <= promises_read.words_of(words) and (marks.get((note.id, promises.key_of(sentence)), ("",))[0] == "done") == done:
                found.append({"kind": "plan", "id": note.id, "text": words[:1].upper() + words[1:], "where": f"in {title(note)}", "said": [(note.id, sentence)], "at": clock.aware_utc(note.created_at)})
    return found


#: Of a job's places, the one its row speaks for: the one whose words and place say most.
_FIRST = ("checklist", "promise", "plan", "reminder")


def joined(items: list[dict]) -> list[dict]:
    """`items` with one row a job: the places a tick on one of them takes along are left out."""
    kept: list[dict] = []
    for item in sorted(items, key=lambda i: _FIRST.index(i["kind"])):
        if not any(_one(k, item) for k in kept):
            kept.append(item)
    return [i for i in items if any(i is k for k in kept)]


def _said(item: dict) -> list[tuple[int | None, str]]:
    return item.get("said") or [(item.get("entry_id") if item["kind"] == "reminder" else item["id"], item["text"])]


def _one(a: dict, b: dict) -> bool:
    """Whether a tick on one of two places marks the other (`one_tick.mark`)."""
    if a["kind"] == b["kind"] or a.get("repeats") or b.get("repeats"):
        return a["kind"] == b["kind"] == "plan" and a["id"] == b["id"] and job_words(a["text"]) == job_words(b["text"])
    if any(i == j and i is not None and (same_job(x, y) or same_job(a["text"], b["text"])) for i, x in _said(a) for j, y in _said(b)):
        return True
    alone = any(i is None for i, _ in (*_said(a), *_said(b)))
    if alone or "promise" in (a["kind"], b["kind"]):
        return bool({job_words(a["text"]), job_words(a.get("full", ""))} & {job_words(b["text"]), job_words(b.get("full", ""))} - {frozenset()})
    return False


#: What a note says has to be done, where "I want to learn the cello" is a wish: the plan openers that are a need.
_NEEDS = re.compile(r"\b(?:need to|have to|has to|must|got to|gotta|ought to|should|forget to|remember to|to-?do)\b", re.IGNORECASE)
_NEED_WORDS = ("need to", "have to", "must ", "got to", "gotta", "ought to", "should ", "forget to", "remember to", "to do", "todo", "to-do")
#: A need this old with nothing done about it is an insight's to raise (`ai/insights.py`), not today's list.
_FRESH = timedelta(days=90)


def needed(session: Session, title) -> list[dict]:  # noqa: ANN001
    """What the notes of the last months say the person needs to do, each neither marked done nor done by a later note."""
    from tessellate.ai import told_done
    from tessellate.core.database import Entry

    readable = (Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.is_board.is_(False), Entry.archived_at.is_(None),
                Entry.created_at >= clock.utc() - _FRESH)
    notes = session.scalars(select(Entry).where(*readable, or_(*(Entry.content.ilike(f"%{w}%") for w in _NEED_WORDS))).order_by(Entry.id.desc()).limit(_NOTES)).all()
    marks = promises.rows.marks(session)
    found = []
    for note in notes:
        for sentence in promises_read.sentences(note.content or ""):
            words = plan_words(sentence) if _NEEDS.search(sentence) else ""
            if words and not (marks.get((note.id, promises.key_of(sentence))) or ("",))[0]:
                found.append({"kind": "plan", "id": note.id, "text": words[:1].upper() + words[1:], "where": title(note), "said": [(note.id, sentence)]})
    if found:
        since = min(i["id"] for i in found)
        later = [(i, told_done.deeds(text)) for i, text in session.execute(select(Entry.id, Entry.content).where(*readable, Entry.id > since).order_by(Entry.id.desc()).limit(_NOTES))]
        found = [f for f in found if not any(i > f["id"] and any(told_done.settled(d, f) for d in deeds) for i, deeds in later)]
    return found


def beside(session: Session, listed: list[dict], title) -> tuple[list[promises.Promise], list[dict]]:  # noqa: ANN001
    """The open promises, and the needs, that are none of the reminders and tick boxes already `listed`."""
    book = promises.ledger(session)
    fresh = {p.id: p for p in book.promises if p.state(book.today) == "open"}
    own = joined([*(p for p in of_promises(session) if p["promise"] in fresh), *needed(session, title)])
    rows = [r for r in own if not any(_one(r, other) for other in listed)]
    return [fresh[r["promise"]] for r in rows if r["kind"] == "promise"], [r for r in rows if r["kind"] == "plan"]
