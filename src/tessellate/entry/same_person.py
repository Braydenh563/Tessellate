"""The other notes that name a person this note names, for its Connections (L-general-8513).

With no model a name is only a stored person when it was saved as a contact or written with "@", so two notes
about Priya showed "Nothing is joined". The names are read from the note's own words (`people_of`), plus any
stored person the note names."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.entry import manager_text
from tessellate.repo import visible_notes

#: The people read from one note, the notes shown for them, and the newest notes holding a name that are looked at.
NAMES, SHOWN, READ = 3, 6, 200


#: What shows a capital word is a person in one note on its own: something only a person does, or done with one.
#: "is", "was" and "needs" are left out: "Boiler is loud" opens a sentence with a capital too.
_DOES = "said|says|asked|asks|wants|wanted|likes|liked|loves|prefers|thinks|told|agreed|sent|birthday"
_ONE_NAME = re.compile(
    rf"(?:\b(?:[Ww]ith|[Cc]all(?:ed)?|[Mm]et|[Aa]sk(?:ed)?|[Tt]ell|[Tt]old|[Ee]mail(?:ed)?)\s+(?P<after>[A-Z][a-z]{{2,}})\b)"
    rf"|(?:\b(?P<before>[A-Z][a-z]{{2,}})(?:['’]s)?\s+(?:{_DOES})\b)"
)
#: Capital words that do these things and are no person.
_NOT_PEOPLE = frozenset(
    "january february march april may june july august september october november december monday tuesday wednesday "
    "thursday friday saturday sunday she you the and but who why how his her its our was has had did can now then".split()
)


def people_of(text: str) -> list[str]:
    """The people the text names, in the order named: one note gives no other use of a word to tell a name from a
    sentence's first capital, so only what a person does counts."""
    lower = set(re.findall(r"\b[a-z]{3,}\b", text))
    found = (m["after"] or m["before"] for m in _ONE_NAME.finditer(text))
    return list(dict.fromkeys(n for n in found if n.lower() not in _NOT_PEOPLE | lower))


def names_in(content: str, stored: list[str]) -> list[str]:
    """The people the note names, as written: stored ones first, then those its words show."""
    have = {name.lower() for name in stored}
    return [*stored, *(n for n in people_of(content) if n.lower() not in have)][:NAMES]


def rows(session: Session, entry: Entry, stored: list[str], joined: set[int]) -> list[tuple[Entry, str]]:
    """`(note, name)` for the newest other notes naming the same person, none that is already joined."""
    if entry.is_private or entry.is_deleted:
        return []
    found: dict[int, str] = {}
    for name in names_in(manager_text.readable_content(entry) or "", stored):
        word = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
        for note_id, start, _ in visible_notes.named_with(session, name, limit=READ):
            if note_id != entry.id and note_id not in joined and word.search(start or ""):
                found.setdefault(note_id, name)
    newest = sorted(found, reverse=True)[:SHOWN]
    return [(session.get(Entry, note_id), found[note_id]) for note_id in newest]
