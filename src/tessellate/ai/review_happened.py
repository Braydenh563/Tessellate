"""What a period held, said before its counts (L-chat-485, audit 1212 row 16).

"summarise my week" gave counts, four note names and "Reminders: 7 made",
and nothing the week contained. A period summary now opens on what happened:
the sentences of the period's notes that name a person, a decision or an
amount, newest note first, in the reader's second person, then the reminders
ticked off. The counts and standouts follow as before. No model; the same
with one on (decision 75).
"""

from __future__ import annotations

import re

from tessellate.ai import realise
from tessellate.ai.common_words import WORDS
from tessellate.core.lazyre import lazy_compile

_DECIDED = lazy_compile(r"\b(?:decided|decision|chose|agreed|settled on|going with|changed (?:my|our) mind|moves? to|moved to)\b", re.I)
_AMOUNT = lazy_compile(r"[$£€]\s?\d|\b\d+(?:[.,]\d+)?\s?(?:kg|km|miles?|hours?|minutes?|mins?|%)(?!\w)", re.I)
_CAPITAL = lazy_compile(r"\b[A-Z][a-z]{2,}\b")
#: "Slept 5 hours", "Ran 5km": a shorthand sentence on a past verb, which the reader did.
_DID = lazy_compile(r"^(?:[A-Z][a-z]{2,}ed|Slept|Ran|Went|Met|Got|Took|Made|Had|Spent|Bought|Paid|Sent|Read|Wrote|Saw)\b")
_AND_DID = lazy_compile(r", (?=(?:[a-z]{2,}ed|felt|slept|went|got|had|made|took|ran|spent)\b)")
_SPLIT = lazy_compile(r"(?<=[.!?])\s+|\n+")
_MARK = lazy_compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+")
#: Headings and boxed tasks are the note's shape and what is left, not what happened.
_NOT_SAID = lazy_compile(r"^\s*(?:#|[-*+]\s+\[[ xX]\])")
_CALENDAR = frozenset(
    "january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday".split()
)
#: Four clauses read as a paragraph; more is the counts' job.
_CLAUSES = 4


def _name(word: str) -> bool:
    """A person's or a thing's own name ("Dana", "Postgres"): no everyday word, no month or day."""
    low = word.lower()
    return low not in WORDS and low not in _CALENDAR


def _sentences(content: str) -> list[str]:
    out = []
    for part in _SPLIT.split(content or ""):
        text = "" if _NOT_SAID.match(part) else _MARK.sub("", part).strip()
        if text:
            out.append(text)
    return out


def _telling(sentence: str) -> bool:
    """Whether a sentence says something that happened: a decision, an amount, a person."""
    if _DECIDED.search(sentence) or _AMOUNT.search(sentence):
        return True
    #: A name in a clause, not a label ("Standup notes" is a note's name line).
    words = _CAPITAL.findall(sentence)
    return len(sentence.split()) > 3 and any(_name(w) for w in words) and not _DID.match(sentence)


def _said(sentence: str) -> str:
    """A note's sentence in the reader's words, its first letter lowered
    unless it is a name: "Slept 5 hours" is "you slept 5 hours"."""
    text = realise.shift_person(sentence.rstrip(" .;:"))
    if _DID.match(text):
        #: "slept 5 hours, felt awful" is two things done: "and" joins them.
        return "you " + _AND_DID.sub(" and ", text[:1].lower() + text[1:], count=1)
    first = text.split(" ", 1)[0]
    return text if _CAPITAL.fullmatch(first) and _name(first) else text[:1].lower() + text[1:]


def _clauses(notes: list[dict]) -> list[str]:
    """One clause a note, newest note first: its first two telling sentences joined with "and"."""
    out = []
    for note in sorted(notes, key=lambda n: str(n.get("created_at") or ""), reverse=True):
        told = [_said(s) for s in _sentences(str(note.get("content") or "")) if _telling(s)][:2]
        if told:
            out.append(" and ".join(told))
    return out[:_CLAUSES]


def happened(notes: list[dict], done: list[str], said: str) -> str:
    """"This week: Dana asked for a plan by 20 December and you decided to hire
    a contractor for testing; launch moves to 15 January. You ticked off Pay
    rent." for the period `said` names, or "" when nothing in it says so."""
    clauses = _clauses(notes)
    lines = [f"{said[:1].upper()}{said[1:]}: {'; '.join(clauses)}."] if clauses else []
    if done:
        lines.append(f"You ticked off {realise.join_items(done[:3])}.")
    return " ".join(lines)
