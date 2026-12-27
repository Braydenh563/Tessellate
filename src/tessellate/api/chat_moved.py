"""What a question asks for, where a later note changed it: "when is the launch" is the new day, not the first one written,
nor the one a reminder is still set for.

The change is read by rule (`ai/moved_on.py`), so the answer is the same with a model or without: with one it is handed
over as facts. A question that names more than one changed thing, or none, is left to the readers after this one.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import grounding, moved_on, study
from tessellate.api import library_offers, moved_out
from tessellate.core import config
from tessellate.core.calendar_words import day_said
from tessellate.repo import reminders as reminder_repo

_WHEN = re.compile(r"^(?:(?:so|and|ok|hey) )?(?:when(?:'s| is| are| does| do| will)\b|(?:what|which) (?:day|date|time)\b)(?P<about>.+)$|^is (?P<still>.+) still (?:on|happening|going ahead)\b", re.I)
_MUCH = re.compile(r"^(?:(?:so|and|ok|hey) )?(?:how much\b(?P<about>.+)|what(?:'s| is| does| are)\b(?P<worth>.*\b(?:price|cost|costs|quote|budget|fee|rent|deposit)\b.*))$", re.I)
_CHOSE = re.compile(
    r"^(?:(?:so|and|ok|hey) )?(?:what|which|who)\b(?P<about>.*\b(?:decided?|choose|chose|chosen|pick(?:ed)?|us(?:e|ed|ing)|go(?:ing)? with|went with|settled? on)\b.*)$", re.I)
#: "What's the latest on the fence?": whatever kind of change it was.
_LATEST = re.compile(
    r"^(?:(?:so|and|ok|hey) )?(?:(?:what(?:'s| is)|any) (?:the )?(?:latest|news|updates?|status|state|new)\b(?: (?:news|update|word))?(?: (?:on|with|about|for|of|from))?|"
    r"(?:what (?:happened|changed|has changed)|has anything changed) (?:to|with|about|on|for))\b(?P<about> .+)$", re.I)
#: The day out and the day back stand in one sentence; this asks for the second.
_COMING_BACK = re.compile(r"\b(?:back|return(?:ing)?|home|leave|leaving|end(?:s|ing)?|finish(?:es)?)\b", re.I)
#: "The latest on the fence price" is its amount alone, though the fence has a new supplier too.
_PRICED = re.compile(r"\b(?:price|cost|costs|quote|budget|fee|rent|deposit)\b", re.I)
#: "What did I decide" of a note that says the mind was changed is the decision reader's: it says so, and what was held before.
_DECIDE = re.compile(r"\bdecid(?:e|ed)\b", re.I)
_REVERSED = re.compile(r"\bchanged (?:my|our) mind\b", re.I)
_ASKS = ((_LATEST, (moved_on.DATE, moved_on.OFF, moved_on.AMOUNT, moved_on.PICK)), (_WHEN, (moved_on.DATE, moved_on.OFF)), (_MUCH, (moved_on.AMOUNT,)), (_CHOSE, (moved_on.PICK,)))
#: What a question says besides the thing it asks about.
_ASKING = frozenset(study.content_stems(
    "when what which who day date time much price cost costs quote budget fee rent decide decided choose chose chosen pick picked use used using go going with went "
    "settle settled happen happening start starts begin begins now again currently still exactly we our us have did does will charge charging pay paying need back return returning home leave leaving end finish"
))


def _asked(question: str) -> tuple[tuple[str, ...], frozenset[str]]:
    """The kinds of fact a question asks for, and the words of what it asks about."""
    text = " ".join(question.split()).rstrip("?!. ")
    for shape, kinds in _ASKS:
        if m := shape.search(text):
            words = frozenset(study.content_stems(" ".join(v for v in m.groupdict().values() if v)))
            if shape is _LATEST and _PRICED.search(text):
                kinds = (moved_on.AMOUNT,)
            words = words - _ASKING or words
            #: "My dentist appointment": the notes say dentist, and need not say appointment.
            return kinds, words - moved_on.SAYS_NO_MORE or words
    return (), frozenset()


def _names(change: moved_on.Change) -> frozenset[str]:
    """Who and what the two notes name anywhere: "the Harlow launch" is the launch of the note headed Harlow."""
    found = (w for f in (change.was, change.now) for words in moved_on.capitals(f.note.content) for w in words)
    return frozenset(study.content_stems(" ".join(found)))


def _is_about(change: moved_on.Change, asked: frozenset[str]) -> bool:
    said = frozenset(study.content_stems(f"{change.was.clause} {change.was.said} {change.now.clause} {change.now.said}"))
    return bool(asked & (change.was.about | change.now.about)) and asked <= said | _names(change)


def _note(note: moved_on.Note, at: datetime, today: date) -> str:
    return f"[your note of {day_said(at.date(), today)}](#/notes/{note.id})"


#: "Changed my mind: we use Postgres, not MongoDB" already says the choice and what it replaced: told back, not quoted.
_CHANGED_MIND = re.compile(r"^changed my mind\b", re.I)


def _told(change: moved_on.Change, to_you: Callable[[str], str]) -> str:
    said = to_you(change.now.quoted)
    return f"{said[:1].upper()}{said[1:]}."


def _lead(change: moved_on.Change, today: date) -> str:
    now = change.now
    if now.kind == moved_on.OFF:
        return f"It is off: “{now.quoted}”"
    value = f"{now.value:%A} {day_said(now.value.date(), today)}" if now.kind == moved_on.DATE else now.phrase
    return f"**{value}**: “{now.quoted}”"


def _left_behind(session: Session, change: moved_on.Change, today: date) -> str:
    """The reminder still set for the old day, which would ring on it."""
    waiting = reminder_repo.open_on_notes(session, [change.was.note.id])
    said = moved_out.for_reminders(session, waiting)
    late = next((r for r in waiting if said.get(r.id, {}).get("key") == change.key), None)
    if late is None:
        return ""
    return f"\n\nYour reminder [{late.text}](#/reminders/{late.id}) is still set for {day_said(config.loaded_users_clock(late.due_at).date(), today)}."


def _the_one(held: list[moved_on.Change], question: str) -> moved_on.Change | None:
    """The one change asked about; None when they are of different things. A trip's two days are one thing said once."""
    if len({(c.now.note.id, c.now.place, c.now.clause) for c in held}) != 1:
        return None
    turn = (max if _COMING_BACK.search(question) else min)(c.now.turn for c in held)
    held = [c for c in held if c.now.turn == turn]
    return max(held, key=lambda c: c.was.at) if len({c.now.value for c in held}) == 1 else None


def _each(held: list[moved_on.Change], today: date) -> tuple[str, list[moved_on.Change]]:
    """Several things changed about what is asked: each as it stands, the newest first, and the changes told."""
    last = {(c.now.note.id, c.now.place, c.now.clause): c for c in sorted(held, key=lambda c: c.was.at)}
    newest = sorted(last.values(), key=lambda c: c.now.at, reverse=True)
    return "\n".join(f"- {_lead(c, today)}, from {_note(c.now.note, c.now.at, today)}; before that “{c.was.quoted}”" for c in newest), newest


def _answer(session: Session, question: str, now: datetime, to_you: Callable[[str], str]) -> tuple[str, list[moved_on.Change]]:
    """The value as it stands, what it was, and any reminder left on the old day, with the changes it tells; "" when no
    later note changed what is asked."""
    kinds, asked = _asked(question)
    if not asked:
        return "", []
    no, today = set(library_offers.kept_back()), now.date()
    held = [c for c in moved_on.ledger(session).changes if c.kind in kinds and c.key not in no and _is_about(c, asked)]
    change = _the_one(held, question)
    if change is None:
        return _each(held, today) if _LATEST.search(question.strip()) else ("", [])
    was = change.was
    if _DECIDE.search(question) and _REVERSED.search(change.now.quoted):
        return ""
    if change.kind == moved_on.DATE and change.now.value.date() < today:
        return "", []
    before = f"One line up it said “{was.quoted}”." if was.note.id == change.now.note.id else f"Before that, {_note(was.note, was.at, today)} said “{was.quoted}”."
    source = _note(change.now.note, change.now.at, today)
    if change.kind == moved_on.PICK and _CHANGED_MIND.match(change.now.quoted):
        return f"{_told(change, to_you)} That is from {source}. {before}", [change]
    return f"{_lead(change, today)}, from {source}. {before}{_left_behind(session, change, today)}", [change]


def _rows(told: list[moved_on.Change]) -> list[dict]:
    """The sentence that stands and the one it replaced, each cited to its note."""
    cited = {(f.note.id, f.quoted): f for c in told for f in (c.now, c.was)}
    out = []
    for (note_id, quoted), fact in cited.items():
        start = max(0, fact.note.content.find(quoted))
        out.append({"sentence": quoted, "note_id": note_id, "source": quoted, "start": start, "end": start + len(quoted), "score": 1.0, "digest": True})
    return out


def events(session: Session, question: str, now: datetime, to_you: Callable[[str], str]) -> list[dict] | None:
    """`to_you` says a note's own sentence to the person who wrote it ("I use" to "you use")."""
    said, told = _answer(session, question, now, to_you)
    rows = _rows(told)
    return [{"type": "answer", "delta": said},
            {"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True}] if said else None
