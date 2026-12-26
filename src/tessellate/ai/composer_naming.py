"""How a sentence speaks for a title-less note without making its name the
subject (composer audit 2026-12-12 row 12, L-chat-481).

The note's name stays the owner's one name (`composer_frame.name_of`: a
title, else the first line cut at about six words in quotes; HANDOVER
2026-11-10). A clipped quote is a name, never a noun a sentence can lean on:
"“New deadlift PR today: 110kg. Felt…” has 110kg." read as the quote owning
a weight. So a title-less note that opens on a label is said as what the
person noted ("You noted a new deadlift PR today: 110kg."), and one that opens
on a person's name and a verb is said as that person doing it ("Jonas climbs
at the Northside gym on Thursdays"). No model; the same with one on.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_lists import clean
from tessellate.core.calendar_words import WEEKDAYS
from tessellate.core.lazyre import lazy_compile

#: A present-tense verb said of someone, lower case: "climbs", "works", "lives"; "is" and "has" too.
_THIRD_PERSON = lazy_compile(r"(?:is|has|was|[a-z]{2,}[^su\W]s)\b")
#: A person's or a place's name: one or two capitalised words ("Jonas", "Dr Patel"), no digits.
_PROPER = lazy_compile(r"[A-Z][a-z'’-]+(?: [A-Z][a-z'’-]+)?")


#: What happened somewhere the writer was, as the last word of a label's own noun: "Data structures lab", "Japan trip";
#: never a note about one ("Training log", "Notes for the trip", audit 1222).
_EVENT_HEAD = lazy_compile(
    r"(?:lab|practical|session|workout|training|game|match|meeting|appointment|trip|visit|shift|run|ride|swim)(?:\s+\w{1,3})?", re.I)
_AFTER_NOUN = lazy_compile(r"\s+(?:with|at|to|for|on|in|of|from|about|and)\b", re.I)
_OWN_ARTICLE = lazy_compile(r"(?:the|a|an|this|my|your)\b", re.I)


def an_event(label: str) -> bool:
    """Whether `label` names something one is at: "gym session", "Meeting with Sam"."""
    words = _AFTER_NOUN.split(label.strip(), maxsplit=1)[0].split()
    return any(_EVENT_HEAD.fullmatch(" ".join(words[-n:])) for n in (1, 2) if len(words) >= n)


def your_note(label: str) -> str:
    """The note a label names: "your boiler note", "your note “the weird note”", "your meeting notes"; never
    "your the weird note note" (audit 1222)."""
    if _OWN_ARTICLE.match(label):
        return f"your note “{label}”"
    return f"your {label}" if re.search(r"\bnotes?$", label, re.I) else f"your {label} note"


def own_words(label: str, bodies: list[str]) -> str:
    """A labelled line of a note with no title, whole and as written: "you wrote “Bees: worth rereading”"."""
    said = ". ".join(b.strip().rstrip(".") for b in bodies)
    return f"you wrote “{label.strip()}: {said}”"


def person_led(label: str, body: str) -> str:
    """"Jonas climbs at the Northside gym" for a note that reads "Jonas: climbs
    at the Northside gym"; "" when the label is not a name or the body does
    not open on a verb said of it."""
    label, body = label.strip(), body.strip()
    if not _PROPER.fullmatch(label) or not _THIRD_PERSON.match(body):
        return ""
    return f"{label} {body}"


def _head(label: str) -> str:
    """The label in running text: "Gym maxes" as "gym maxes", "New deadlift PR today" as
    "a new deadlift PR today"; a one-word name ("Kyoto") as written."""
    from tessellate.ai import composer_frame

    words = label.strip().split()
    #: Lowered as any name in a frame is, so "Japan trip" keeps its capital (L-chat-613).
    sentence_case = len(words) > 1 and words[0][:1].isupper() and words[0][1:].islower()
    if sentence_case:
        words[0] = composer_frame._lower(words[0])  # noqa: SLF001
    head = " ".join(words)
    if (head[:1].isupper() and not sentence_case) or head.endswith("s"):
        return head
    return ("an " if head[:1] in "aeiou" else "a ") + head


def noted(label: str, clause: str) -> str:
    """A title-less note's labelled line with no name as its subject: "has squat
    80kg, bench 60kg ..." under "Gym maxes" as "you noted gym maxes: squat 80kg,
    ..."; under "Jonas", "has climbs at ..." as "Jonas climbs at ..."."""
    rest = re.sub(r"^has\s+", "", clause.strip())
    #: Only a clause with a figure is "you noted ...: 80kg"; a plain one ("back in September ...", "on 2 September ...")
    #: keeps its own telling: a day's date is not a figure.
    return person_led(label, rest) or (f"you noted {_head(label)}: {rest}" if re.search(r"\d", _DAY_LEAD.sub("", rest)) else "")


_DAY_LEAD = lazy_compile(r"^(?:on|in the week of)\s+(?:[a-z]+day\s+)?\d{1,2}\s+[a-z]+(?:\s+\d{4})?\b", re.I)


_LABELLED = lazy_compile(r"[A-Za-z][\w ]{1,30}")


def says_again(label: str, question: str) -> bool:
    """A label the lead says again ("Cloud computing on 24 November"): not a day name ("Sunday: call Mum" is its own),
    not one the question names."""
    return bool(_LABELLED.fullmatch(label or "")) and label.strip().capitalize() not in WEEKDAYS and not set(label.lower().split()) & set(clean(question).lower().split())


def opened(label: str, opening: str, clauses: list[str], bodies: list[str]) -> str:
    """The line of a title-less note named by its own first words, which are not said twice ("“harbor standup: Mia
    says…” says Mia says…") and are never the subject of a clause ("“Bees: worth rereading” has worth rereading",
    audit 1222): the label and what follows are the note's own line, quoted when no clause fits it."""
    if clauses[0].startswith("says "):
        return f"{label.strip()}: " + ". ".join([clauses[0].removeprefix("says "), *(b[:1].upper() + b[1:] for b in bodies[1:])])
    if clauses[0].startswith("has "):
        #: A clipped quote is never the subject (L-chat-481).
        return (noted(label, clauses[0]) if len(clauses) == 1 else "") or own_words(label, bodies)
    return joined(f"{opening} {clauses[0]}".lstrip(), clauses)


def joined(line: str, clauses: list[str]) -> str:
    for clause in clauses[1:]:
        line += (", though " if clause.startswith("you were still") else ", and ") + clause
    return line


def note_says(named: str, label: str, bodies: list[str]) -> str:
    """Nothing in the words is something done there: the note says them, nobody wrote them "at the Japan trip" (audit 1222)."""
    if not named:
        return own_words(label, bodies)
    return f"{named} says “{'. '.join(b.rstrip('.') for b in bodies)}”"


def line_of(frame: str, opening: str, label: str, clauses: list[str], bodies: list[str], named: str) -> str:
    """A labelled line under its frame: the note's words where nothing in them was done there, else the clauses."""
    if frame == "did" and clauses[0].startswith("you wrote"):
        return note_says(named, label, bodies)
    if frame == "noted" and opening.startswith("“"):
        return opened(label, opening, clauses, bodies)
    return joined(f"{opening} {clauses[0]}".lstrip(), clauses)
