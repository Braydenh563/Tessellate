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

from tessellate.core import task_line
from tessellate.ai import composer_frame, composer_subject, composer_verbuse, factgraph, realise, recognise, study
from tessellate.ai.common_words import WORDS
from tessellate.ai.composer_ask import _stem
from tessellate.ai.composer_digest_words import _verb_led
from tessellate.core import note_marks
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_DECIDED = lazy_compile(r"\b(?:decided|decision|chose|agreed|settled on|going with|changed (?:my|our) mind|moves? to|moved to)\b", re.I)
_CAPITAL = lazy_compile(r"\b[A-Z][a-z]{2,}\b")
_SPLIT = lazy_compile(SENTENCE_END + r"\s+|\n+")
#: Headings and boxed tasks are the note's shape and what is left, not what happened.
_NOT_SAID = lazy_compile(rf"^\s*#|{task_line.head()}")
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


_RATING = lazy_compile(r"^\s*rat(?:ed|ing)\b", re.I)


def _sentences(content: str) -> list[str]:
    out = []
    for part in _SPLIT.split(content or ""):
        text = "" if _NOT_SAID.match(part) else note_marks.LIST_MARK.sub("", part).strip()
        if text:
            out.append(text)
    return out


#: A verb with its subject before it, whatever the word after says.
_FINITE = frozenset("""is are was were am be been has have had will would can could should must may might shall needs need wants want
isn't aren't wasn't weren't won't can't couldn't didn't doesn't don't hasn't haven't hadn't did does do goes costs cost says said""".split())
_WORDS = lazy_compile(r"[A-Za-z][A-Za-z'\u2019-]*")


#: What follows "moves" the verb and not "notes" the noun ("Meeting notes with Dana").
_AFTER_VERB = frozenset("to up down out off back the a an my your our his her their it".split())


def _finite(word: str, after: str) -> bool:
    """Whether a word past the first is a verb said of what came before it: "is", "asked", "moves to"."""
    low = word.lower().replace("\u2019", "'")
    if low in _FINITE or composer_subject.did(low):
        return True
    return low.endswith("s") and after.lower() in _AFTER_VERB and factgraph.is_verb(low[:-2] if low.endswith("oes") else low[:-1])


def _a_clause(sentence: str) -> bool:
    """A subject and its verb, the writer's own "Slept 5 hours" among them. "Rent 1,450 due on the 1st", "Rated 5 of 5",
    "Anarres vs Urras" and "talk to Marcus about it" say nothing that happened (audit 1222 a2)."""
    if composer_subject.subjectless(sentence):
        return True
    words = _WORDS.findall(sentence)
    if len(words) < 2 or words[1].lower() in composer_verbuse._AFTER and factgraph.is_verb(words[0].lower()):  # noqa: SLF001
        return False
    return any(_finite(w, after) for w, after in zip(words[1:], [*words[2:], ""], strict=True))


def _telling(sentence: str) -> bool:
    """Whether a sentence says something that happened: a decision, an amount, a person."""
    #: "Thinking about whether to move to ..." weighs a move, it decided nothing; "Idea: a bike route ..."
    #: and "Pros: more time" are a note's labels, not something that happened (the month recap, hub 12-13).
    if _MUSING.match(sentence) or _RATING.match(sentence) or not _a_clause(sentence):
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
    first = re.sub(r"['\u2019]s$", "", text.split(" ", 1)[0])
    return text if _CAPITAL.fullmatch(first) and _name(first) else text[:1].lower() + text[1:]


def _source(note: dict, content: str) -> str:
    """" (Standup notes)": the note a clause came from, linked when it can be
    opened. One line with no link to give is its own name already."""
    if note.get("id"):
        return f" ([{composer_frame.name_of(note)}](#/notes/{note['id']}))"
    lines = [line for line in content.splitlines() if line.strip()]
    return f" ({study.note_title(content, size=60)})" if len(lines) > 1 else ""


def _finished(note: dict, sentence: str) -> bool:
    """Whether a sentence is a job since ticked off (`note["finished"]`): "you still need to buy Nell a present" was
    said the day after it was ticked (owner, 2026-12-26)."""
    return any(quote in sentence or sentence in quote for quote in note.get("finished") or ())


def only_finished(note: dict) -> bool:
    """A note that says nothing but jobs since ticked off, so there is nothing of it to bring up."""
    return bool(note.get("finished")) and all(_finished(note, s) for s in _sentences(str(note.get("content") or "")))


def _clauses(notes: list[dict]) -> list[tuple[int | None, str]]:
    """One clause a note, newest note first: its first two telling sentences joined with "and",
    then the note they came from, linked (L-general-3181), each beside its note's id."""
    out = []
    for note in sorted(notes, key=lambda n: str(n.get("created_at") or ""), reverse=True):
        content = str(note.get("content") or "")
        told = [_said(s) for s in _sentences(content) if _telling(s) and not _finished(note, s)][:2]
        if told:
            out.append((note.get("id"), " and ".join(told) + _source(note, content)))
    return out[:_CLAUSES]


def _account(notes: list[dict], done: list[str]) -> list[tuple[int | None, str]]:
    """The clauses a period is told by: one line out of a whole period is no account of it (audit 1222 a2)."""
    clauses = _clauses(notes)
    return [] if len(clauses) < 2 and not done else clauses


def told_ids(notes: list[dict], done: list[str]) -> set[int]:
    """The notes `happened` has already told, so what follows it does not name them again."""
    return {ident for ident, _ in _account(notes, done) if ident is not None}


_WHOLE_SENTENCE = re.compile(r"(?:I|I'm|I’m|I'll|I’ll|I've|I’ve|we|we're|we’re)\s", re.I)
def _ticked(text: str) -> str:
    """A finished reminder's words: a whole sentence of the reader's is quoted, never run into ours."""
    return f"“{text}”" if _WHOLE_SENTENCE.match(text) else text


def happened(notes: list[dict], done: list[str], said: str) -> str:
    """"This week: Dana asked for a plan by 20 December and you decided to hire
    a contractor for testing; launch moves to 15 January. You ticked off Pay
    rent." for the period `said` names, or "" when nothing in it says so.
    `done` holds the reminders whose words may be shown (`reminder_private.sayable`)."""
    told = "; ".join(clause for _, clause in _account(notes, done))
    #: `said` is "" under a heading that has named the period already.
    opening = f"{said[:1].upper()}{said[1:]}: {told}" if said else f"{told[:1].upper()}{told[1:]}"
    lines = [f"{opening}."] if told else []
    if done:
        lines.append(f"You ticked off {realise.join_items([_ticked(text) for text in done[:3]])}.")
    return " ".join(lines)


def most_filed(ranked: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """The two fullest categories, or the first alone when others share the second place, or none when three
    or more share the first: no one of them holds "most" (audit 1222 a2)."""
    if len(ranked) < 3 or ranked[1][1] > ranked[2][1]:
        return ranked[:2]
    return ranked[:1] if ranked[0][1] > ranked[1][1] else []



def recap_lead(session, rows: list, said: str, themed: bool) -> list[str]:  # noqa: ANN001
    """"summarise this month" said a log of reminders set: the recap's rows
    (when, doing, kind, said) as `happened` says them, then a blank line, or
    nothing when the notes made in the window say nothing that happened
    or the recap is not said by theme."""
    from sqlalchemy import select

    from tessellate.core.database import Entry

    if not themed:
        return []
    ids = {int(m.group(1)) for _w, doing, kind, link in rows if doing == "made" and kind == "note" and (m := note_marks.NOTE_TARGET.search(link))}
    notes = [{"id": e.id, "created_at": e.created_at, "content": e.content} for e in session.scalars(select(Entry).where(Entry.id.in_(ids))).all()] if ids else []
    lead = happened(notes, [r[3] for r in rows if r[1] == "done" and r[2] == "reminder"], said)
    return [lead, ""] if lead else []
