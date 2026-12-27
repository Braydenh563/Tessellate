"""An `@` mention: which person a text means, written `[[@Ada Lovelace]]`.

A `[[link]]` whose name starts with `@`, so every reader of links already shows, previews, exports and imports it, and
it reads as "@Ada Lovelace". Two contacts with one name write `[[@Sam Lee#12|@Sam Lee]]`: the number only breaks the
tie, and where it does not bear the name (another notebook's export) the name decides. A plain "@Ada Lovelace"
written by hand counts too, where exactly one person has the name.

`frontend/js/mention.js` holds the same reader for the screen; `tests/people_cases.json` runs through both. The private
rule is the private note's: a private contact is never offered, listed, or found by the words of a text."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import dataclass, replace
from functools import cached_property
from types import SimpleNamespace

from sqlalchemy.orm import Session

from tessellate.core import clock, first_line, text_memo, vault
from tessellate.core.database import Contact, Entity, Entry, writes_total
from tessellate.core.read_scope import once, scope
from tessellate.entry import by_address, contact_people, name_matching, people_names, private_space, wiki_names
from tessellate.entry.manager_text import plain_label, strip_inline_markdown, wiki_plain
from tessellate.repo import contacts as contacts_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import entities as entities_repo
from tessellate.repo import other_names
from tessellate.repo import references as references_repo

#: The longest name a mention writes, so the whole link stays under a `[[name]]`'s 120.
NAME_MAX = 90
#: How many documents, boards and reminders a person's page lists, each.
PAGE_ELSEWHERE = 30
#: Named in this many notes, somebody could be a contact; so many are offered at once.
OFTEN = 3
MOST_OFFERED = 3

_UNSAFE = re.compile(r"[\[\]|#\s]+")
_TARGET = re.compile(r"^\s*@\s*(?P<name>|.*?(?<!\s))\s*(?:#(?P<id>\d{1,12})\s*)?$")
#: Code and addresses, a link, a bracket holding an @ (a citation, a link's words), then a bare @.
_SCAN = re.compile(
    wiki_names._CODE + r"|\[\[(?P<inner>[^\[\]\n]{1,120})\]\]|\[[^\[\]\n]*@[^\[\]\n]*\]|(?<![\w.@/+%\\-])(?P<at>@)(?=\w)",
    re.IGNORECASE | re.MULTILINE,
)


def mention_key(name: str) -> str:
    """A name as a mention writes it: the marks a link is made of become spaces."""
    return _UNSAFE.sub(" ", name or "").strip()[:NAME_MAX].strip()


def _fold(name: str) -> str:
    return mention_key(name).lower()


@dataclass(frozen=True)
class Person:
    contact: int | None
    entity: int | None
    name: str
    #: Every name, `name` first.
    names: tuple[str, ...]
    detail: str = ""


def _ends_word(text: str, at: int) -> bool:
    """Whether a name can end before `text[at]`: "@Ada's" yes, "@Adalbert" and "@Ada-Marie" no."""
    after = text[at : at + 2]
    if not after:
        return True
    return not (re.match(r"\w", after) or re.match(r"-\w", after))


class Directory:
    """The people a text can mean, read by name."""

    def __init__(self, people: Iterable[Person]) -> None:
        self.people = list(people)
        #: Names are read in this order: a contact's name, a person's in the notes, any other name, then a
        #: contact's first word ("@Sam" for the one Sam in the book, as a meeting's task lines write it).
        self._tiers: list[dict[str, list[Person]]] = [{}, {}, {}, {}]
        for person in self.people:
            self._add(0 if person.contact else 1, person.name, person)
            for other in person.names[1:]:
                self._add(2, other, person)
            if person.contact and " " in mention_key(person.name):
                self._add(3, mention_key(person.name).split(" ", 1)[0], person)
        self._longest = max((len(name) for tier in self._tiers for name in tier), default=0)

    def _add(self, tier: int, name: str, person: Person) -> None:
        held = self._tiers[tier].setdefault(_fold(name), [])
        if person not in held:
            held.append(person)

    @cached_property
    def _by_word(self) -> dict[str, set[Person]]:
        """Each word of anybody's names, and whose names hold it."""
        held: dict[str, set[Person]] = {}
        for person in self.people:
            for word in {word for name in person.names for word in _fold(name).split()}:
                held.setdefault(word, set()).add(person)
        return held

    def alone(self, person: Person) -> list[str]:
        """Their names of one word that nobody else kept here has in a name: written as a name, such a word is theirs."""
        return [n for n in map(mention_key, person.names) if " " not in n and not self._by_word.get(n.lower(), set()) - {person}]

    def _called(self, name: str) -> tuple[list[Person], int]:
        folded = _fold(name)
        for number, tier in enumerate(self._tiers):
            if folded and folded in tier:
                return tier[folded], number
        return [], -1

    def resolve(self, target: str) -> Person | None:
        """Who a link's target (`@Sam Lee#12`) means: the number where it bears the name, else the oldest."""
        found = _TARGET.match(target.split("|", 1)[0])
        if found is None:
            return None
        if found["id"]:
            for person in self.people:
                if person.contact == int(found["id"]) and _fold(found["name"]) in map(_fold, person.names):
                    return person
        called, tier = self._called(found["name"])
        if tier == 3 and len(called) > 1:
            return None
        return min(called, key=lambda p: (p.contact is None, p.contact or p.entity or 0), default=None)

    def named(self, name: str) -> Person | None:
        """Who a name written on its own means ("Priya", "@Priya Shah", a link), when only one person can be meant."""
        words = name.strip()
        if words.startswith("[[") and words.endswith("]]"):
            return self.resolve(words[2:-2])
        called, _ = self._called(words.lstrip("@"))
        return called[0] if len(called) == 1 else None

    def all_named(self, name: str) -> list[Person]:
        """Everyone a name written on its own could mean: two for a first name two contacts share."""
        return list(self._called(name.strip().lstrip("@"))[0])

    def written(self, person: Person) -> str:
        """The link that means exactly this person."""
        name = mention_key(person.name)
        if person.contact and len(self._called(name)[0]) > 1:
            return f"[[@{name}#{person.contact}|@{name}]]"
        return f"[[@{name}]]"

    def _plain(self, text: str, start: int) -> tuple[int, Person] | None:
        """The longest known name written after the `@` at `start`; none when two people have it."""
        line = text[start + 1 : start + 2 + self._longest].split("\n", 1)[0]
        for size in range(min(len(line), self._longest), 0, -1):
            if line[size - 1].isspace() or not _ends_word(text, start + 1 + size):
                continue
            called, tier = self._called(line[:size])
            #: "@Sam Smith" is not the contact Sam Lee.
            if tier == 3 and people_names.SURNAME_NEXT.match(line, size):
                continue
            if called:
                return (start + 1 + size, called[0]) if len(called) == 1 else None
        return None

    def spans(self, text: str) -> Iterator[tuple[int, int, Person]]:
        """(start, end, person) of each mention, in order; never inside code, an address or a citation."""
        if "@" not in (text or "") or not self.people:
            return
        for match in _SCAN.finditer(text):
            if match["at"]:
                found = self._plain(text, match.start())
                if found:
                    yield match.start(), found[0], found[1]
            elif match["inner"]:
                person = self.resolve(match["inner"])
                if person:
                    yield match.start(), match.end(), person


# ---- who there is ----------------------------------------------------------------------------------------------


def hidden(session: Session, contact: Contact) -> bool:
    """Whether their name must never be written into a note: private, or in a private space."""
    return bool(contact.is_private) or private_space.is_private_space(session, contact.workspace_id)


def _shown(session: Session, everyone: list) -> list:
    """The ones of `everyone` that are not private; the private spaces are asked for once."""
    sealed = private_space.private_space_ids(session)
    return [(c, e) for c, e in everyone if not c.is_private and c.workspace_id not in sealed]


def _detail(contact: Contact) -> str:
    """One thing that tells two people of a name apart: the first detail, else the first line about them."""
    first = contacts_repo.row(contact)["first_detail"] or {}
    return str(first.get("value") or first_line.of(contact.description))[:80]


def _unique(names: Iterable[str]) -> tuple[str, ...]:
    seen: dict[str, str] = {}
    for name in names:
        if _fold(name):
            seen.setdefault(_fold(name), name)
    return tuple(seen.values())


def _without_contact(session: Session, everyone: list) -> list:
    """`(person, notes naming them)` for the people the notes name who have no contact, most named first."""
    taken = _with_contact(session, everyone)
    named = {e.id: (e, n) for e, n in entities_repo.named_with_counts(session)}
    named |= _written_only(session, named.keys() | taken)
    people = [(e, n) for e, n in named.values() if e.kind == "person" and e.id not in taken]
    return sorted(people, key=lambda row: (-row[1], row[0].name.casefold()))


def _with_contact(session: Session, everyone: list) -> set[int]:
    """The people whose names their contact says, or keeps back."""
    #: A private contact's person too: "named in 2 notes" would offer the very name it keeps back. Asked of every
    #: space, locked or not: `everyone` is short of a locked one's, and an answer that changes with it tells of them.
    #: While anything private is shut they are read like anyone with no contact, so a mention written then is counted
    #: the same for both; no list says either (`offers`, `listing`).
    shut = other_names.shut(session)
    mine = _shown(session, everyone) if shut else everyone
    taken = set(contacts_repo.for_entity_ids(session, [c.entity_id for c, _ in mine if c.entity_id]))
    return taken if shut else taken | contact_people.hidden(session)


def _written_only(session: Session, linked: set) -> dict:
    """`{id: (person, 0)}` for the people nothing is linked to whose name a note writes."""
    #: Still somebody: a page typed by hand, then the note. Every candidate is looked for in one read: a
    #: contact's page asks who there is.
    unlinked = [e for e in entities_repo.unmerged(session) if e.kind == "person" and e.id not in linked]
    texts = references_repo.notes_saying(session, [f"%{references_repo.like_part(mention_key(e.name))}%" for e in unlinked])
    return {e.id: (e, 0) for e in unlinked if any(_written(text, mention_key(e.name)) for _, text in texts)}


def offers(session: Session, kept_back: Collection[str]) -> list[dict]:
    """Who could be a contact: people `OFTEN` notes or more name, `{key, entity_id, name, notes}`, `MOST_OFFERED` of them."""
    if other_names.shut(session):  # who has no contact cannot be said without saying who has a private one
        return []
    everyone = contacts_repo.everyone(session)
    called = {_fold(c.name) for c, _ in _shown(session, everyone)}
    rows = [
        {"key": f"person:{e.id}", "entity_id": e.id, "name": e.name, "notes": n}
        for e, n in _without_contact(session, everyone) if n >= OFTEN and _fold(e.name) not in called
    ]
    return [row for row in rows if row["key"] not in kept_back][:MOST_OFFERED]


def _so_many(notes: int) -> str:
    return "1 note" if notes == 1 else f"{notes} notes"


def known(session: Session) -> Directory:
    """Contacts by name, then the people the notes name who have no contact, most named first. Read once by a request:
    a contact's page asks six times over, 20 ms each at 5,000 notes. One with changes of its own unsaved reads it again."""
    return once(session, "people_known", (writes_total(), vault.key() is None), lambda: _known(session))


def _known(session: Session) -> Directory:
    everyone = contacts_repo.everyone(session)
    people = [
        Person(c.id, c.entity_id, c.name, _unique([c.name, *([e.name, *(e.aliases or [])] if e else [])]), _detail(c))
        for c, e in _shown(session, everyone)
    ]
    people.sort(key=lambda p: (p.name.casefold(), p.contact))
    people += [
        Person(None, e.id, e.name, _unique([e.name, *(e.aliases or [])]), _so_many(n))
        for e, n in _without_contact(session, everyone)
    ]
    return Directory(people)


def contacts_in(session: Session, text: str, names: Iterable[str] = ()) -> list[dict]:
    """`{id, name}` of each contact `names` means or `text` names, by an `@` or by the whole name written out."""
    directory = known(session)
    found = [directory.named(name) for name in names] + [person for _, _, person in directory.spans(text)]
    said = [(p, people_names.Names(p.names, person=True).first(text)) for p in directory.people if p.contact and _fold(p.name) in _fold(text)]
    everyone = [p for p in [*found, *(p for p, at in said if at)] if p and p.contact]
    return [{"id": p.contact, "name": p.name} for p in dict.fromkeys(everyone)]


def listing(session: Session, limit: int) -> dict:
    """What the `@` menu and the chips read: contacts first, then the people the notes name most. `sealed` names the private contacts while they are open to the asker, so a
    chip opens one and the menu says why it is not offered. While anything private is shut only contacts are listed
    and `unchecked` says so, the same whether or not a private contact is among the rest (L-general-9500)."""
    everyone = contacts_repo.everyone(session)
    shown = {c.id for c, _ in _shown(session, everyone)}
    hidden = [c for c, _ in everyone if c.id not in shown]
    is_open = vault.key() is not None
    shut = bool(other_names.shut(session))
    people = [p for p in known(session).people if p.contact or not shut][:limit]
    #: How many notes, as their page and the list of names count them.
    counts = note_counts(session, entities_repo.by_ids(session, [p.entity for p in people if not p.contact]).values())
    return {
        "people": [
            {"contact": p.contact, "entity": p.entity, "name": p.name, "names": list(p.names),
             "detail": p.detail if p.contact else _so_many(counts.get(p.entity, 0))}
            for p in people
        ],
        "sealed": [{"contact": c.id, "name": c.name} for c in hidden] if is_open else [],
        "unchecked": shut or (bool(hidden) and not is_open),
    }


# ---- the notes that name them ----------------------------------------------------------------------------------


def _entities_in(directory: Directory, text: str | None) -> dict[int, Person]:
    return {p.entity: p for _, _, p in directory.spans(text or "") if p.entity}


name_matching.KNOWN, name_matching.MEANT = known, _entities_in


def sync(session: Session, entry: Entry, before: str = "") -> None:
    """Make this note's mentions the entity's: a name that came is added, and one the last text held and this one says
    nowhere goes. What a model found in the note's other words is never touched."""
    after = entry.content or ""
    if "@" not in after + before or entry.is_private or entry.is_deleted:
        return
    directory = known(session)
    now, was = _entities_in(directory, after), _entities_in(directory, before)
    held = entities_repo.entity_ids_in_note(session, entry.id)
    for entity_id in now.keys() - held:
        entities_repo.add_mention(session, entity_id, entry.id)
    low = after.lower()
    for entity_id in (was.keys() - now.keys()) & held:
        if not any(name.lower() in low for name in was[entity_id].names):
            entities_repo.drop_mention(session, entity_id, entry.id)


@dataclass(frozen=True)
class Holds:
    """How a database looks for a name: its names, and whether they are a person's, written after an `@` too."""

    names: tuple[str, ...]
    marked: bool = True
    #: A person's one-word names that count with no `@` (`Directory.alone`).
    plain: tuple[str, ...] = ()

    def patterns(self) -> set[str]:
        """LIKE patterns no text saying the name escapes: a person's `@` and first word, a name of two words, and a word of theirs alone."""
        names = [name for name in map(mention_key, self.names) if name]
        marked = {f"%@{references_repo.like_part(name.split(' ', 1)[0])}%" for name in names if self.marked}
        return marked | {f"%{references_repo.like_part(name)}%" for name in names if " " in name or name in self.plain or not self.marked}

    def words(self) -> list[str]:
        """What a board's words are searched for, before its text is read."""
        return ["@", *(name for name in self.names if " " in name or name in self.plain)] if self.marked else list(self.names)


def _holding(holds: Holds, read) -> list:  # noqa: ANN001  # read(like) -> rows with an id
    return list({row.id: row for like in holds.patterns() for row in read(like)}.values())


def _means(directory: Directory, person: Person, text: str | None) -> bool:
    return any(p == person for _, _, p in directory.spans(text or ""))


def _written(text: str, name: str) -> bool:
    """Whether the text writes the word as a name: a capital, the whole word, and not after an `@` or `#`."""
    return any(text[at].isupper() and text[max(0, at - 1):at] not in ("@", "#") for at, _ in people_names.spans(text, name))


def _naming(directory: Directory, person: Person) -> Callable[[str | None], bool]:
    """Whether a text mentions them or says their name in plain words: what their page lists and a question about
    them reads. A full name counts in any case; a name of one word where it is written as a name, unless somebody else
    kept here has that word in theirs ("Sam" is then any Sam, and counts only with their `@`)."""
    others = {_fold(name) for p in directory.people if p != person for name in p.names}
    full = [name for name in map(mention_key, person.names) if " " in name and _fold(name) not in others]
    plain = re.compile(rf"(?<![\w@#])(?:{'|'.join(map(re.escape, full))})(?!-?\w)", re.IGNORECASE) if full else None
    alone = directory.alone(person)

    def reads(text: str | None) -> bool:
        return (_means(directory, person, text) or bool(plain and plain.search(text or ""))
                or any(_written(text or "", name) for name in alone))

    return reads


def _notes(session: Session, directory: Directory, person: Person, reads: Callable | None = None) -> list[Entry]:
    holds, says = _reader(directory, person)
    reads = reads or says
    rows = _holding(holds, lambda like: references_repo.entries_holding(session, like))
    return [row for row in rows if not row.is_board and reads(row.content)]


def _find(directory: Directory, *, contact: int | None = None, entity: int | None = None) -> Person | None:
    return next((p for p in directory.people if (p.contact == contact if contact else p.entity == entity)), None)


def _boards(session: Session, holds: Holds, says: Callable[[str | None], bool]) -> list[dict]:
    found: dict[int, dict] = {}
    #: A thing's name can be the board's own.
    named = [] if holds.marked else [b for b in _holding(holds, lambda like: references_repo.entries_holding(session, like)) if b.is_board and says(b.content)]
    writing = references_repo.boards_writing(session, holds.words())
    for board, words in [*((b, None) for b in sorted(named, key=lambda b: -b.id)), *writing]:
        if board.id not in found and (words is None or any(says(text) for text in wiki_names._strings(words))):
            found[board.id] = {
                "kind": "board", "id": board.id, "title": plain_label(board.content or "", 80) or "Untitled board",
                "added": board.created_at, "changed": board.updated_at,
            }
    return list(found.values())[:PAGE_ELSEWHERE]


def _goals_and_links(session: Session, holds: Holds, says: Callable[[str | None], bool]) -> list[dict]:
    """The goals, lists and saved links that say a name."""
    goals = _holding(holds, lambda like: references_repo.goals_writing(session, like))
    rows = [
        {"kind": "goal", "id": g.id, "title": strip_inline_markdown(wiki_plain(g.title)), "added": g.created_at, "changed": g.created_at}
        for g in sorted(goals, key=lambda g: -g.id)
        if says(g.title) or any(says(step) for step in references_repo.step_texts(session, g.id))
    ][:PAGE_ELSEWHERE]
    marks = _holding(holds, lambda like: references_repo.bookmarks_writing(session, like))
    rows += [
        {"kind": "bookmark", "id": b.id, "title": strip_inline_markdown(wiki_plain(b.title or b.url)), "added": b.created_at, "changed": b.created_at}
        for b in sorted(marks, key=lambda b: -b.id) if says(b.title) or says(b.note)
    ][:PAGE_ELSEWHERE]
    return rows


def elsewhere(session: Session, holds: Holds, says: Callable[[str | None], bool]) -> list[dict]:
    """The documents, boards, reminders, goals and saved links that say a name, newest first of each: `{kind, id, title, added, changed}`."""
    if not holds.names:
        return []
    #: A person is named in what a document says; a thing in its title too ("Seed library grant").
    documents = _holding(holds, lambda like: documents_repo.writing(session, like) + ([] if holds.marked else documents_repo.title_holding(session, like)))
    rows = [
        {"kind": "document", "id": d.id, "title": d.title or "Untitled document", "added": d.created_at, "changed": d.updated_at}
        for d in sorted(documents, key=lambda d: -d.id) if says(d.content) or (not holds.marked and says(d.title))
    ][:PAGE_ELSEWHERE]
    rows += _boards(session, holds, says)
    reminders = _holding(holds, lambda like: references_repo.reminders_holding(session, like))
    rows += [
        {
            "kind": "reminder", "id": r.id, "title": strip_inline_markdown(wiki_plain(r.text)), "at": r.due_at.isoformat(), "done": bool(r.done),
            "done_at": clock.aware_utc(r.done_at).isoformat() if r.done_at else None,
            "added": r.created_at, "changed": r.created_at,
        }
        for r in sorted(reminders, key=lambda r: r.due_at, reverse=True)
        if says(r.text) or says(r.description)
    ][:PAGE_ELSEWHERE]
    rows += _goals_and_links(session, holds, says)
    return rows


def _reader(directory: Directory, person: Person | None) -> tuple[Holds, Callable[[str | None], bool]]:
    if person is None:
        return Holds(()), lambda text: False
    return Holds(person.names, plain=tuple(directory.alone(person))), _naming(directory, person)


def _by_words(entity: Entity) -> tuple[Holds, Callable[[str | None], bool]]:
    """A place, a project or a thing is found as it is written, any case."""
    names = people_names.Names(people_names.names_of(entity), person=False)
    return Holds(tuple(names.names), marked=False), lambda text: names.first(text) is not None


def readers(session: Session) -> Callable[[Entity], tuple[Holds, Callable[[str | None], bool]]]:
    """How each name is looked for in a text, with the people read once. Nobody at all for a person who is kept back as
    private; one a page was made for and no note names yet is read as the rest are."""
    directory = known(session)
    kept = _with_contact(session, contacts_repo.everyone(session))

    def of(entity: Entity) -> tuple[Holds, Callable[[str | None], bool]]:
        if entity.kind != "person":
            return _by_words(entity)
        person = _find(directory, entity=entity.id)
        if person is not None or entity.id in kept:
            return _reader(directory, person)
        person = Person(None, entity.id, entity.name, _unique(people_names.names_of(entity)))
        return _reader(Directory([*directory.people, person]), person)

    return of


def shared_word(session: Session, entity_id: int) -> str | None:
    """The mention that always means this person, when their one-word name is somebody else's word too; else None."""
    directory = known(session)
    person = _find(directory, entity=entity_id)
    if person is None:
        return None
    name = mention_key(person.name)
    return directory.written(person) if " " not in name and name not in directory.alone(person) else None


def mark_of(session: Session, entity_id: int) -> str | None:
    """The mention that means exactly this person, for a note written on their page."""
    directory = known(session)
    person = _find(directory, entity=entity_id)
    return directory.written(person) if person else None


def note_sets(session: Session, entities: Iterable[Entity], within: set[int]) -> dict[int, set[int]]:
    """The notes of `within` that each name is in: those linked to it and those whose words say it. The one count the
    list of names, a name's page, the `@` menu and a note's Connections all give."""
    entities = list(entities)
    found: dict[int, set[int]] = {entity.id: set() for entity in entities}
    if not found:
        return found
    for entity_id, note_id in entities_repo.mentions_within(session, within):
        if entity_id in found:
            found[entity_id].add(note_id)
    texts = [(i, text, text.casefold()) for i, text in references_repo.notes_saying(session, ["%"], within)]
    of = readers(session)
    for entity in entities:
        holds, says = of(entity)
        have = found[entity.id]
        #: A text without a name's first word says it in no way, and that is looked for far faster than the name is read.
        for first in {mention_key(name).split(" ", 1)[0].casefold() for name in holds.names if mention_key(name)}:
            have.update([i for i, text, low in texts if first in low and i not in have and says(text)])
    return found


#: The counts for the last few lists of names, by everything they hang on: a save makes the next one read the notes again.
_COUNTS = text_memo.Rows(4)


def note_counts(session: Session, entities: Iterable[Entity]) -> dict[int, int]:
    entities = list(entities)
    if session.new or session.dirty or session.deleted:
        return _note_counts(session, entities)
    key = (scope(session), writes_total(), vault.key() is None, tuple(entity.id for entity in entities))
    return dict(_COUNTS.get(key) or _COUNTS.put(key, _note_counts(session, entities)))


def _note_counts(session: Session, entities: list[Entity]) -> dict[int, int]:
    visible = entities_repo.visible_note_ids(session) if entities else set()
    return {entity_id: len(ids) for entity_id, ids in note_sets(session, entities, visible).items()}


def _bare(row: dict) -> dict:
    return {key: value for key, value in row.items() if key not in ("added", "changed")}


def notes_naming(session: Session, contact: Contact) -> list[Entry]:
    """Every note naming them that a page may read (none private or in the bin), newest first."""
    directory = known(session)
    person = _find(directory, contact=contact.id)
    ids = _note_ids(session, directory, person) if person else set()
    return contacts_repo.visible_notes(session, ids)


def page(session: Session, contact: Contact) -> dict:
    """The contact's record with everything that mentions it. A private one's holders are not looked for."""
    directory = known(session)
    person = _find(directory, contact=contact.id)
    notes = _notes(session, directory, person) if person else []
    record = contacts_repo.page(session, contact, [n.id for n in notes])
    named = {n["id"] for n in record.get("named_in", [])}
    #: A link to the contact by its address names it as an `@` does (L-general-3332).
    places = by_address.added(session, "contact", contact.id, [_bare(row) for row in elsewhere(session, *_reader(directory, person))])
    return {**record, "mentioned_in": [row for row in places if row["kind"] != "note" or row["id"] not in named]}


def adopt(session: Session, contact: Contact) -> None:
    """The notes that wrote the name before the contact had it now name its person."""
    directory = known(session)
    person = _find(directory, contact=contact.id)
    if person is None or not person.entity:
        return
    #: Marked mentions alone: `sync` takes only those away again when the note is edited.
    for note in _notes(session, directory, person, lambda text: _means(directory, person, text)):
        if person.entity not in entities_repo.entity_ids_in_note(session, note.id):
            entities_repo.add_mention(session, person.entity, note.id)
    session.flush()


# ---- a renamed contact -----------------------------------------------------------------------------------------


def _swapper(session: Session, contact: Contact, old: str):  # noqa: ANN202
    """A text with the links that meant this contact by its `old` name saying the name it has now. A person's own
    words after the bar stay, and so does a plain @name: the old name still finds the contact."""
    directory = known(session)
    now = _find(directory, contact=contact.id) or Person(contact.id, None, contact.name, (contact.name,))
    then = Directory([replace(p, name=old, names=_unique([old, *p.names])) if p.contact == contact.id else p for p in directory.people])
    fresh = directory.written(now)[2:-2]
    new = "@" + mention_key(contact.name)

    def swap(match: re.Match) -> str:
        inner = match["inner"] or ""
        target, _, shown = inner.partition("|")
        meant = then.resolve(target) if target.lstrip().startswith("@") else None
        if meant is None or meant.contact != contact.id or _fold(_TARGET.match(target)["name"]) != _fold(old):
            return match.group(0)
        if "#" in target and "#" not in fresh:
            written = f"{new}#{contact.id}"
        else:
            written = fresh.partition("|")[0]
        own = shown.strip() and _fold(shown.strip().lstrip("@")) != _fold(old)
        shown = shown.strip() if own else (new if "#" in written else "")
        return f"[[{written}|{shown}]]" if shown else f"[[{written}]]"

    return lambda text: _SCAN.sub(swap, text or "")


def _holders(session: Session, contact: Contact, old: str) -> dict:
    swap = _swapper(session, contact, old)

    def links(text: str) -> bool:
        return swap(text) != (text or "")

    like = f"%[[%@{references_repo.like_part(mention_key(old).split(' ', 1)[0])}%"
    private = wiki_names._private_holders(session, links, SimpleNamespace(id=None))
    return {
        "swap": swap,
        "notes": [row for row in references_repo.entries_holding(session, like) if links(row.content)],
        "documents": [row for row in documents_repo.writing(session, like) if links(row.content)],
        "boxes": wiki_names._boxes(session, links),
        "private": private,
        "locked": private is None,
        "blocked": "private" if hidden(session, contact) else None,
    }


def offer(session: Session, contact: Contact, old: str) -> dict | None:
    """What renaming a contact leaves behind, in the shape a renamed note's offer has; None when nothing is."""
    old = mention_key(old.strip().removeprefix("@"))
    if not old or _fold(old) == _fold(contact.name) or hidden(session, contact):
        return None
    plan = _holders(session, contact, old)
    if not (plan["notes"] or plan["documents"] or plan["private"] or plan["boxes"]):
        return None
    return {"old": f"@{old}", "new": f"@{mention_key(contact.name)}", "notes": len(plan["notes"]), "documents": len(plan["documents"]), **wiki_names._left(plan)}


def rewrite(session: Session, contact: Contact, old: str) -> dict | None:
    """Rewrite those links, one commit and one Undo for all of them (`wiki_names.undo`); None for a private contact."""
    plan = _holders(session, contact, mention_key(old.strip().removeprefix("@")))
    if plan["blocked"]:
        return None
    return wiki_names.apply(session, plan, "contact", contact.id, "renamed the mentions of a contact")


def renamed(session: Session, contact: Contact, old: str) -> dict | None:
    """After a contact's name changed: both names find it, and what still writes the old one is offered."""
    if _fold(old) == _fold(contact.name) or hidden(session, contact):
        return None
    contacts_repo.keep_names(session, contact, old)
    adopt(session, contact)
    return offer(session, contact, old)


# ---- a question about them -------------------------------------------------------------------------------------


def asked_about(session: Session, question: str) -> tuple[str, list[int]] | None:
    """A question that mentions people: its words with their names plain, and the notes that name every one of them
    (any one, when none names all), newest first. None when it mentions nobody."""
    directory = known(session) if "@" in (question or "") else Directory([])
    words, at, people = "", 0, []
    for start, end, person in directory.spans(question):
        words += question[at:start] + person.name
        at = end
        people += [person] if person not in people else []
    if not people:
        return None
    each = [_note_ids(session, directory, person) for person in people]
    shared = set.intersection(*each) or set.union(*each)
    return words + question[at:], entities_repo.newest_of(session, shared)


def _note_ids(session: Session, directory: Directory, person: Person) -> set[int]:
    named = set(contacts_repo.note_ids_naming(session, person.entity)) if person.entity else set()
    return named | {n.id for n in _notes(session, directory, person)}
