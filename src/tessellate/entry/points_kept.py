"""The note "To raise with <name>": the points kept for a person until you meet (L-general-8508).

An ordinary note, so its lines are read and edited like any other. Whose it is stands in its properties, as a link and
when that contact was added: `raise with: "[[@Sam Lee#12|@Sam Lee]]"`, `contact added: 2026-12-27T00:10:05.123456`. The
moment says it: it is the same on every computer the contact is synced to, where the number is not, and a name is never
looked up. So the points of somebody private, gone or not here are shown for nobody. Only a join hands them on: the one
kept goes first in both and the one they were for stays behind it, which is what parting takes back."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from sqlalchemy.orm import Session

from tessellate.core import clock, task_line
from tessellate.core.database import Entry
from tessellate.entry import editing, manager, manager_private, moving, people, private_space, properties
from tessellate.entry.manager_text import bare_line, plain_label, readable_content
from tessellate.entry.schemas import EntryUpdate
from tessellate.repo import contacts, references
from tessellate.repo.contacts import Contact

TITLE = "To raise with "
PROPERTY = "raise with"
ADDED = "contact added"
LINK = re.compile(r"^\[\[@(?P<name>[^\]|#]+)#(?P<id>\d{1,12})(?:\|[^\]]*)?\]\]$")
#: A line of a list, its words in the one group.
ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(.*)$")


@dataclass(frozen=True)
class Whom:
    """The link as written, what it names, and when that contact was added."""

    link: str
    name: str
    number: int
    added: str


@dataclass(frozen=True)
class Point:
    entry: Entry
    #: The line of the whole note, and its words as written after the bullet.
    line: int
    raw: str
    #: As a page shows them: no marks, no link's address.
    text: str


def _whom(contact: Contact) -> Whom:
    plain = people.mention_key(contact.name)
    return Whom(f"[[@{plain}#{contact.id}|@{plain}]]", plain, contact.id, clock.naive_utc(contact.created_at).isoformat())


def _written(whom: list[Whom]) -> dict[str, object]:
    links, added = [w.link for w in whom], [w.added for w in whom]
    return {PROPERTY: links, ADDED: added} if len(whom) > 1 else {PROPERTY: links[0], ADDED: added[0]}


def _links(note: Entry) -> list[Whom]:
    """Whom the note is for, then whom it was for before each join; [] for any other note."""
    found = properties.split(readable_content(note) or "")[0]
    pairs = zip(found.get(PROPERTY) or [], found.get(ADDED) or [])
    return [Whom(link[0], link["name"], int(link["id"]), added.strip()) for value, added in pairs if (link := LINK.match(value.strip()))]


def _is(session: Session, whom: Whom, contact: Contact) -> bool:
    here = _whom(contact)
    #: The number and the name only part two added in one moment.
    return whom.added == here.added and (
        whom.number == here.number or (whom.name.strip().casefold() == here.name.casefold() and contacts.added_alone(session, contact)))


def every(session: Session) -> dict[int, tuple[Entry, Whom]]:
    """Each note a page may read that is kept for somebody, by its id, with the link that says for whom."""
    rows = [(note, _links(note)) for note in references.entries_holding(session, f"%{PROPERTY}:%") if not note.is_board]
    return {note.id: (note, links[0]) for note, links in rows if links}


def theirs(session: Session, kept: dict[int, tuple[Entry, Whom]], contact: Contact) -> list[Entry]:
    """The ones kept for this contact, the oldest first; none for a private one."""
    if people.hidden(session, contact):
        return []
    return [note for note, link in kept.values() if _is(session, link, contact)]


def of(session: Session, contact: Contact) -> list[Entry]:
    return theirs(session, every(session), contact)


def all_of(session: Session, contact: Contact) -> list[Entry]:
    """Every note of theirs, also a private one and one in the bin: each may be opened or restored later. A private one
    is read only while the private notes are unlocked."""
    rows = [(note, _links(note)) for note in references.notes_marked(session, f"%{PROPERTY}:%")]
    return [note for note, links in rows if links and _is(session, links[0], contact)]


def to_write_in(notes: list[Entry], entry_id: int | None) -> list[Entry]:
    """Where one more point goes: the note it came from (Undo), else one of their own. One that came with a join is the
    other contact's, and goes back with them."""
    return [note for note in notes if note.id == entry_id] or [note for note in notes if len(_links(note)) == 1]


def points(notes: list[Entry]) -> Iterator[Point]:
    """Every open line of those notes, in order."""
    for note in notes:
        whole = note.content or ""
        body = properties.strip(whole).splitlines()
        first = len(whole.splitlines()) - len(body)
        for number, line in enumerate(body, first):
            task, item = task_line.read(line), ITEM.match(line)
            if item and not (task and task[2] in "xX") and (text := bare_line(line)):
                yield Point(note, number, item[1], text)


def new(contact: Contact, line: str) -> str:
    """The text of a first note for them."""
    return properties.write(f"# {TITLE}{contact.name}\n\n- {line}", _written([_whom(contact)]))


def add(session: Session, note: Entry, line: str, at: int | None = None) -> None:
    """One more point, last or on line `at` of the note."""
    lines = (note.content or "").rstrip().splitlines()
    #: Never above the title: the note may have been written in since the line was taken out.
    lowest = next((p.line for p in points([note])), len(lines))
    lines.insert(len(lines) if at is None else min(max(at, lowest), len(lines)), f"- {line}")
    editing.update(session, note, EntryUpdate(content="\n".join(lines)))


def without(point: Point) -> str | None:
    """The note's text with that line taken out; None when nothing but the title the app gave it would be left."""
    lines = (point.entry.content or "").splitlines()
    left = "\n".join([*lines[: point.line], *lines[point.line + 1 :]])
    said = [line for line in properties.strip(left).splitlines() if line.strip()]
    return left if [line for line in said if not plain_label(line, 200).startswith(TITLE)] else None


def _for(note: Entry, contact: Contact) -> str:
    """The note's text as theirs, by the name they have now; a title the app gave it takes that name."""
    found, body = properties.split(readable_content(note))
    link, *before = _links(note)
    title, rest = (body.split("\n", 1) + [""])[:2]
    if plain_label(title, 200).casefold() == f"{TITLE}{link.name.strip()}".casefold():
        title = f"# {TITLE}{contact.name}"
    return properties.write(f"{title}\n{rest}", {**found, **_written([_whom(contact), *before])})


def _write(session: Session, note: Entry, content: str) -> None:
    if content == readable_content(note):
        return
    if note.is_deleted:  # in the bin: none of the work a read note's edit sets going
        manager.update_entry(session, note, content=content)
    else:
        editing.update(session, note, EntryUpdate(content=content))


def _set(session: Session, note: Entry, values: dict[str, object]) -> None:
    found, body = properties.split(readable_content(note))
    _write(session, note, properties.write(body, {**found, **values}))


def renamed(session: Session, contact: Contact, old: str) -> None:
    """Their notes take the new name with them, in the link and in the title the app gave it. A private contact's name
    is written nowhere, so theirs wait until they are ordinary again (`opened`)."""
    if old != contact.name and not people.hidden(session, contact):
        for note in all_of(session, contact):
            _write(session, note, _for(note, contact))


def joined(session: Session, notes: list[Entry], keep: Contact) -> None:
    """The notes of a contact just joined into `keep` are theirs, and still say whose they were."""
    for note in notes:
        _set(session, note, _written([_whom(keep), *_links(note)]))


def parted(session: Session, keep: Contact, other: Contact) -> None:
    """The notes that came with `other` go back with them; what was added since for `keep` is in a note of its own."""
    for note in all_of(session, keep):
        before = _links(note)[1:]
        if before and _is(session, before[0], other):
            _set(session, note, _written(before))


def _mark(session: Session, contact: Contact) -> list[Entry]:
    """Their ordinary notes, each marked to be ordinary again with them. One hidden by hand is left as it is."""
    notes = [note for note in all_of(session, contact) if not note.is_private]
    for note in notes:
        _set(session, note, {manager_private.WITH_THEM: True})
    return notes


def shut(session: Session, contact: Contact) -> None:
    """They were made private: the title names them, so the notes go private too."""
    for note in _mark(session, contact):
        manager_private.set_private(session, note, True)


def opened(session: Session, contact: Contact) -> None:
    """Ordinary again: so are the notes that went private with them, under the name they have now."""
    if people.hidden(session, contact):
        return
    for note in all_of(session, contact):
        if note.is_private and manager_private.WITH_THEM in properties.split(readable_content(note))[0]:
            manager_private.set_private(session, note, False)
        _write(session, note, _for(note, contact))


def going(session: Session, contact: Contact, into_private: bool) -> list[int]:
    """The notes that go where they go, asked before they move to another space."""
    if into_private:
        _mark(session, contact)
    return [note.id for note in all_of(session, contact)]


def gone_to(session: Session, contact: Contact, notes: list[int], space_id: str) -> None:
    """Into their person's new space, sealed by a private one as they are, and opened on the way out if they are."""
    leaving = private_space.leaving_ids(session, space_id, notes)
    moving.to_space(session, space_id, notes)
    private_space.after_leaving(session, leaving, keep_private=True)
    if leaving:
        opened(session, contact)
