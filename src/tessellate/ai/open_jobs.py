"""What is still to do in the notebook, one row a job (L-chat-7963).

A job can be a tick box in a note, a promise, a plan ("I need to call the vet") and a reminder at once. Marking it done in
one place marks it in all of them (`ai/one_tick.py`), so an act that names a job is shown it once, whichever places it is in.
Read by `task_acts` ("tick off the vet") and by `told_done` ("I called the vet")."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import promises, promises_deeds, promises_read
from tessellate.ai.done_jobs import job_words, same_job
from tessellate.core import clock

#: How many notes with tick boxes, or that name a plan, are looked through: as the acts on tasks read them.
NOTES = 500
#: "I need to call the vet", "Don't forget to call the vet", "To do: call the vet": what opens a plan, before its words.
_PLAN_LEAD = re.compile(
    r"^(?:(?:still|so|and|also|ok|right|really|to-?do|reminder)[:,]? )*(?:(?:i|we)(?:['’](?:m|re|ve|d|ll))? )?(?:(?:am|are|will|have|had|still|really|also|just|definitely|gonna) )*"
    r"(?:(?:need|want|have|has|had|plan|planning|hope|hoping|mean|meaning|intend|ought|going|got|trying|remember|don['’]?t forget|must remember|would like|like) to|should|must|gotta|gonna|wanna|better) "
    r"(?:(?:still|really|also|finally|just) )*(?P<job>\S.*)$",
    re.IGNORECASE,
)
_ENDS = re.compile(r"[\s.!;]+$")


#: A job that starts like this names a thing: "the tent", "Mum's present".
_THING = re.compile(r"^(?:the|a|an|my|our|your|his|her|their|some|any|this|that|these|those|\d+|[^\W\d_]+(?:['’]s|s['’]))\s", re.I)


def verb_and_words(text: str) -> tuple[str, frozenset[str]]:
    """A job's plain verb and the stems of what it is about: "Call the vet about Biscuit" is "call", {vet, biscuit}. A job
    that names no verb ("passport") gives its first word as both, so a caller holds it against either."""
    plain = _plain(text)
    if _THING.match(plain):  # "my blue jacket": no doing is named
        return "", promises_read.words_of(plain)
    verb, rest = promises_deeds.longest(plain)
    return verb, promises_read.words_of(rest)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s'’-]", " ", text.casefold()).split())


def plan_words(sentence: str) -> str:
    """"call the vet" of "I need to call the vet.", or "" when the sentence is no plan of the writer's."""
    found = _PLAN_LEAD.match(sentence.strip())
    return _ENDS.sub("", found["job"]) if found and "?" not in sentence else ""


#: Verbs of errands. A recipe and a manual are orders too ("Boil the pasta", "Clean the filter monthly").
_ERRANDS = frozenset({"hand", "back", "take", "call", "book", "pay", "buy", "renew", "cancel"})


def is_errand(verb: str) -> bool:
    return promises_deeds.kind(verb) in _ERRANDS | {k.rstrip("e") for k in _ERRANDS}


def _ordered(sentence: str, verb: str) -> str:
    said = _plain(sentence)
    errand = verb and said.startswith(f"{verb} ") and is_errand(verb)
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


def readable() -> tuple:
    """What a note must be for its words to name a job: in use, not private, and no board."""
    from tessellate.core.database import Entry

    return (Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.is_board.is_(False), Entry.archived_at.is_(None))


def of_plans(session: Session, about: frozenset[str], title, done: bool = False, *, verb: str = "") -> list[dict]:  # noqa: ANN001
    """The plans whose sentence holds every word of `about`, in the notes; a sentence that only orders it ("Renew the
    passport before June") is one when `verb` is its own and an errand's."""
    #: The longest is looked for: "puppy" is the stem of "puppies".
    return _in_notes(session, max(about, key=len).rstrip("y"), lambda s, _first: (plan_words(s) or _ordered(s, verb)), title, about, done) if about else []


def of_doing(session: Session, verb: str, title) -> list[dict]:  # noqa: ANN001
    """The open plans to do one thing, whatever it is done to: "I need to book the vet" and "Book the train" for "book".
    An order is one only where a note opens on it: "Buy small, label with the month" in a note of tips is advice."""
    def named(sentence: str, first: bool) -> str:
        words = plan_words(sentence) or (_ordered(sentence, verb) if first else "")
        return words if words and promises_deeds.kind(verb_and_words(words)[0]) == promises_deeds.kind(verb) else ""

    return _in_notes(session, verb, named, title)


def _in_notes(session: Session, likely: str, named, title, about: frozenset[str] = frozenset(), done: bool = False) -> list[dict]:  # noqa: ANN001
    """The sentences `named(sentence, opens the note)` reads a job in, `about` it, no tick box and marked as `done` says.
    A notebook of thousands is asked for the notes that hold `likely`, not read whole."""
    from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape
    from tessellate.entry import task_lines

    notes = session.scalars(
        select(Entry)
        .where(Entry.content.ilike(f"%{like_escape(likely)}%", escape=LIKE_ESCAPE), *readable())
        .order_by(Entry.id.desc()).limit(NOTES)
    ).all()
    marks = promises.rows.marks(session)
    found = []
    for note in notes:
        boxes = {t["text"] for t in task_lines.flat(task_lines.parse(note.content or ""))}
        for at, sentence in enumerate(promises_read.sentences(note.content or "")):
            if sentence in boxes:
                continue
            words = named(sentence, not at)
            if words and about <= promises_read.words_of(words) and (marks.get((note.id, promises.key_of(sentence)), ("",))[0] == "done") == done:
                found.append({"kind": "plan", "id": note.id, "text": words[:1].upper() + words[1:], "where": f"in {title(note)}", "said": [(note.id, sentence)], "at": clock.aware_utc(note.created_at)})
    return found


#: Of a job's places, the one its row speaks for: the one whose words and place say most.
_FIRST = ("checklist", "promise", "plan", "reminder")


def joined(items: list[dict]) -> list[dict]:
    """`items` with one row a job: the places a tick on one of them takes along are left out."""
    kept: list[dict] = []
    for item in sorted(items, key=lambda i: _FIRST.index(i["kind"])):
        if not any(same_place(k, item) for k in kept):
            kept.append(item)
    return [i for i in items if any(i is k for k in kept)]


def _said(item: dict) -> list[tuple[int | None, str]]:
    return item.get("said") or [(item.get("entry_id") if item["kind"] == "reminder" else item["id"], item["text"])]


def same_place(a: dict, b: dict) -> bool:
    """Whether a tick on one of two places marks the other (`one_tick.mark`)."""
    if a["kind"] == b["kind"] or a.get("repeats") or b.get("repeats"):
        return a["kind"] == b["kind"] == "plan" and a["id"] == b["id"] and job_words(a["text"]) == job_words(b["text"])
    if any(i == j and i is not None and (same_job(x, y) or same_job(a["text"], b["text"])) for i, x in _said(a) for j, y in _said(b)):
        return True
    alone = any(i is None for i, _ in (*_said(a), *_said(b)))
    if alone or "promise" in (a["kind"], b["kind"]):
        return bool({job_words(a["text"]), job_words(a.get("full", ""))} & {job_words(b["text"]), job_words(b.get("full", ""))} - {frozenset()})
    return False
