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

from tessellate.ai import composer_subject, factgraph, realise, recognise
from tessellate.ai.common_words import WORDS
from tessellate.ai.composer_ask import _stem
from tessellate.ai.composer_digest_words import _verb_led
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_DECIDED = lazy_compile(r"\b(?:decided|decision|chose|agreed|settled on|going with|changed (?:my|our) mind|moves? to|moved to)\b", re.I)
_CAPITAL = lazy_compile(r"\b[A-Z][a-z]{2,}\b")
_SPLIT = lazy_compile(SENTENCE_END + r"\s+|\n+")
_MARK = lazy_compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+")
#: Headings and boxed tasks are the note's shape and what is left, not what happened.
_NOT_SAID = lazy_compile(r"^\s*(?:#|[-*+]\s+\[[ xX]\])")
_CALENDAR = frozenset(
    "january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday".split()
)
_LABELLED = lazy_compile(r"^\s*[A-Za-z][\w ]{0,40}:\s")
_MUSING = lazy_compile(r"^\s*(?:thinking (?:about|of)|wondering|considering|not sure|maybe|might)\b", re.I)
#: Four clauses read as a paragraph; more is the counts' job.
_CLAUSES = 4


def _name(word: str) -> bool:
    """A person's or a thing's own name ("Dana", "Postgres"): no everyday word, no month or day."""
    low = word.lower()
    #: "Thinking" opens a sentence; it is "think", an everyday word, not a name (test_composer_leftovers_1029c).
    return low not in WORDS and _stem(low) not in WORDS and low not in _CALENDAR


_AUX = frozenset("is are was were am has have had will would can could should must may might did does".split())
_RATING = lazy_compile(r"^\s*rat(?:ed|ing)\b", re.I)


def _has_verb(sentence: str) -> bool:
    """A clause, not a label, a bill line or a to-do ("rent 1,450 due on the 1st", "talk to Marcus")."""
    factgraph._tables()  # noqa: SLF001
    words = [w.lower() for w in re.findall(r"[A-Za-z']+", sentence)]
    if any(w in _AUX or composer_subject.did(w) for w in words) or _DECIDED.search(sentence):
        return True
    #: "goes", "wants": a present verb after its subject, so never the first word.
    return any(w.endswith("s") and {w[:-1], w[:-2]} & factgraph._LEMMAS for w in words[1:])  # noqa: SLF001


def top_places(ranked: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """The one or two categories "Most went under" names, from the three biggest: a second place shared with
    a third is no "then", and three level at the top are no "most"."""
    if len(ranked) > 2 and ranked[1][1] == ranked[2][1]:
        return [] if ranked[0][1] == ranked[1][1] else ranked[:1]
    return ranked[:2]


def _sentences(content: str) -> list[str]:
    out = []
    for part in _SPLIT.split(content or ""):
        text = "" if _NOT_SAID.match(part) else _MARK.sub("", part).strip()
        if text:
            out.append(text)
    return out


def _telling(sentence: str) -> bool:
    """Whether a sentence says something that happened: a decision, an amount, a person."""
    #: "Thinking about whether to move to ..." weighs a move, it decided nothing; "Idea: a bike route ..."
    #: and "Pros: more time" are a note's labels, not something that happened (the month recap, hub 12-13).
    if _MUSING.match(sentence) or _RATING.match(sentence) or not _has_verb(sentence):
        return False
    #: "Book the Alfa Pendular, 60 days ahead" is a job the note leaves to do, never what the month held (audit b1).
    if _verb_led(sentence) and not composer_subject.did(sentence.split()[0].lower()):
        return False
    if _DECIDED.search(sentence):
        return True
    if _LABELLED.match(sentence):
        return False
    #: Amounts are read by the recogniser (tests/test_one_reader.py).
    if recognise.measures(sentence):
        return True
    #: A name in a clause, not a label ("Standup notes" is a note's name line).
    words = _CAPITAL.findall(sentence)
    return len(sentence.split()) > 3 and any(_name(w) for w in words) and not composer_subject.subjectless(sentence)


def _said(sentence: str) -> str:
    """A note's sentence in the reader's words, its first letter lowered
    unless it is a name: "Slept 5 hours" is "you slept 5 hours"."""
    text = realise.shift_person(sentence.rstrip(" .;:"))
    if composer_subject.subjectless(text):
        #: "slept 5 hours, felt awful" is two things the reader did (`composer_subject`).
        return "you" + composer_subject.give_subject(text)[3:]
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


_NOTE_ID = lazy_compile(r"\(#/notes/(\d+)\)")


def recap_lead(session, rows: list, said: str, themed: bool) -> list[str]:  # noqa: ANN001
    """"summarise this month" said a log of reminders set: the recap's rows
    (when, doing, kind, said) as `happened` says them, then a blank line, or
    nothing when the notes made in the window say nothing that happened
    or the recap is not said by theme."""
    from sqlalchemy import select

    from tessellate.core.database import Entry

    if not themed:
        return []
    ids = {int(m.group(1)) for _w, doing, kind, link in rows if doing == "made" and kind == "note" and (m := _NOTE_ID.search(link))}
    notes = [{"created_at": e.created_at, "content": e.content} for e in session.scalars(select(Entry).where(Entry.id.in_(ids))).all()] if ids else []
    lead = happened(notes, [r[3] for r in rows if r[1] == "done" and r[2] == "reminder"], said)
    return [lead, ""] if lead else []
