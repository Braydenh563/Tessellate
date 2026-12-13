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

from tessellate.core.lazyre import lazy_compile

#: A present-tense verb said of someone, lower case: "climbs", "works", "lives"; "is" and "has" too.
_THIRD_PERSON = lazy_compile(r"(?:is|has|was|[a-z]{2,}[^su\W]s)\b")
#: A person's or a place's name: one or two capitalised words ("Jonas", "Dr Patel"), no digits.
_PROPER = lazy_compile(r"[A-Z][a-z'’-]+(?: [A-Z][a-z'’-]+)?")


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
    return person_led(label, rest) or f"you noted {_head(label)}: {rest}"
