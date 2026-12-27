"""Things said to chat that are not chat's to do, and the bin's own questions (the 2026-12-22 audits).

Each was read as a search ("make the passport note private" quoted the passport note, "how many
notes have I deleted" counted the kept ones) or, worse, as an act on the wrong thing ("delete the
bin" offered to bin the bin day note). Each reader takes the sentence and gives the line and, where
there is a place to do it, the button that opens it. They only read: nothing here changes a note."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:please|pls|hey|ok|okay|so|and|now|can you|could you|would you|i want to|i'd like to|let's)\s+)*"
_TAIL = r"(?:\s+(?:please|pls|now|for me|for good|forever|permanently|so far|yet|recently|lately|by (?:mistake|accident)))*\W*$"
_THE_BIN = r"(?:(?:my|the) )?(?:(?:recycle|rubbish) )?(?:bin|trash)(?: can)?"
_EMPTY = lazy_compile(
    rf"{_LEAD}(?:empty|clear|clean|purge|wipe|delete|remove|get rid of)(?: out| up)? (?:(?:everything|all|all (?:of )?(?:the|my) notes|the notes|(?:all )?the contents) (?:in|from|of) )?{_THE_BIN}{_TAIL}", re.I)
_BINNED = lazy_compile(
    rf"{_LEAD}how many (?:notes?|things|entries|items)? ?(?:(?:have|did) (?:i|we) (?:deleted?|binned?|thrown away|throw away)|(?:are |do i have |have i got )?(?:there )?in {_THE_BIN}|are deleted){_TAIL}"
    rf"|{_LEAD}how many (?:deleted|binned) (?:notes?|things|entries|items)(?: (?:do i have|have i got|are there|are in {_THE_BIN}))?{_TAIL}", re.I)
_DID_I = lazy_compile(
    rf"{_LEAD}(?:(?:did|have) (?:i|we) (?:already |accidentally )?(?:deleted?|binned?|thrown? (?:away|out)|got rid of|get rid of)|(?:is|was)(?= .* (?:in {_THE_BIN}|deleted|binned)\W*$)) "
    rf"(?P<t>\S.*?)(?: (?:in {_THE_BIN}|deleted|binned))?{_TAIL}", re.I)
_PRIVATE = lazy_compile(rf"{_LEAD}(?:make|mark|keep|set) (?P<t>\S.*?\bnotes?) (?:as )?(?:private|secret|hidden|sealed){_TAIL}|{_LEAD}(?:lock|hide|seal|encrypt|password[- ]protect) (?P<t2>\S.*?\bnotes?){_TAIL}", re.I)
_QUIT = lazy_compile(r"^(?:please )?(?:quit|exit|close|shut down|log ?out|sign out)(?: (?:the )?(?:app|application|program|tessellate|window))?(?: please| now)?\W*$", re.I)
_NAME_EDGE = re.compile(r"^(?:the|my|a|an|this|that|our) |\s+(?:notes?|entry)$", re.I)
_THIS = frozenset({"it", "that", "this", "them", "anything", "something", "any", "everything", "all"})

#: "I need to know the boiler pressure" asks; "I want to learn Welsh" is a wish, not a chore with a time to set.
_LOOKS_FOR = lazy_compile(r"^(?:know|find|see|look|understand|remember|recall|check|learn|work out|figure|ask you|be|have|get (?:to|a sense)|go through)\b", re.I)
_MUST = lazy_compile(r"^(?:i|we) (?:really |just )?(?:need to|have to|must|'ve got to|got to) ", re.I)

_OPEN_BIN = {"kind": "open", "surface": "reveal:library-bin", "label": "Open the bin"}


def _events(line: str, offer: dict | None = None) -> list[dict]:
    #: The button stands on the answer's last paragraph when that line is its label (`digestOffer`).
    out: list[dict] = [{"type": "answer", "delta": f"{line}\n\n{offer['label']}" if offer else line}]
    return [*out, {"type": "offer", "offer": offer}] if offer else out


def _name(topic: str) -> str:
    said = " ".join(topic.split())
    while (cut := _NAME_EDGE.sub("", said).strip()) != said:
        said = cut
    return said


def _titled(session: Session, name: str, deleted: bool) -> str | None:
    """The title of the note `name` says, newest first: one whose title holds every word, else one whose text does.
    A private note is never named here."""
    from tessellate.ai.commands import note_title
    from tessellate.core.database import Entry

    words = re.findall(r"[\w']+", name.lower())
    if not words:
        return None
    rows = select(Entry.content).where(
        Entry.is_deleted == deleted, Entry.is_private.is_not(True), Entry.is_board.is_not(True),
        *[Entry.content.contains(w, autoescape=True) for w in words if w.isascii()],
    ).order_by(Entry.updated_at.desc()).limit(50)
    whole = [re.compile(rf"\b{re.escape(w)}", re.I) for w in words]
    texts = [text for text in session.scalars(rows) if all(w.search(text) for w in whole)]
    titles = [note_title(text, size=48) for text in texts]
    return next((t for t in titles if all(w.search(t) for w in whole)), titles[0] if titles else None)


def _bin_count(session: Session) -> list[dict]:
    from tessellate.ai import parity_reads

    return _events(parity_reads.bin_line(session))


def _did_i(session: Session, topic: str) -> list[dict] | None:
    name = _name(topic)
    if not name or name.lower() in _THIS:
        return _bin_count(session)
    if gone := _titled(session, name, True):
        return _events(f"Yes. “{gone}” is in the bin. Say “restore the {name} note” to bring it back.", _OPEN_BIN)
    if kept := _titled(session, name, False):
        return _events(f"No. “{kept}” is still in your notes, not in the bin.")
    return _events(f"I found no note about “{name}”, in your notes or in the bin.")


def _private(session: Session, topic: str) -> list[dict]:
    title = _titled(session, _name(topic), False)
    note = f"“{title}”" if title else "the note"
    return _events(f"I cannot make a note private from chat. Open {note}, then its … menu, and press Make private. It is sealed with your password, and Make readable undoes it.")


def to_do(question: str, now, chip: bool) -> list[dict] | None:  # noqa: ANN001
    """The reply to a remark that is plainly a to-do ("I need to call the plumber tomorrow") and that no note
    answers: what sets the reminder, in place of "I couldn't find anything" (b1). `chip` says the page draws
    "Make this a reminder" under the answer when a day was said (`reminder_suggest`)."""
    from tessellate.ai import reminder_parser, reminder_suggest

    said = " ".join((question or "").replace("’", "'").split()).rstrip(" .!")
    lead = reminder_parser._INTENDS.match(said)  # noqa: SLF001
    task = said[lead.end():] if lead else ""
    if len(said) > 160 or "?" in said or re.search(r"[.!;:]\s", said) or (task and _LOOKS_FOR.match(task)):
        return None
    if reminder_suggest.suggest(said, now) is None:
        return _events(f"That sounds like something to do. Say when and I will remind you, like: remind me to {task} tomorrow at 9.") if task and _MUST.match(said) else None
    if chip:
        #: With no "I need to" too ("call mum on sunday"): the chip stands there, so "not sure I can do that" beside it was wrong (L-chat-10804).
        return _events("That sounds like something to do. Press Make this a reminder and I will remind you.")
    return _events(f"That sounds like something to do. Say it like this and I will remind you: remind me to {task}.") if task else None


def events(session: Session, question: str) -> list[dict] | None:
    """The reply for a thing chat does not do itself or a question about the bin, else None."""
    said = " ".join((question or "").replace("’", "'").split())
    if not said or len(said) > 160:
        return None
    if _QUIT.match(said):
        return _events("Everything you wrote is saved, so you can close the window. Your notes are here when you open it again.")
    if _EMPTY.match(said):
        return _events("I do not empty the bin from chat, because that cannot be undone. The bin has its own Empty the bin button, which asks first.", _OPEN_BIN)
    if _BINNED.match(said):
        return _bin_count(session)
    if found := _PRIVATE.match(said):
        return _private(session, found.group("t") or found.group("t2"))
    if found := _DID_I.match(said):
        return _did_i(session, found.group("t"))
    return None
