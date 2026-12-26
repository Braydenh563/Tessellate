"""Notes matched to the people kept by hand (a contact, or somebody with other names, w-nicknames-1222), with no model:
a note as it is saved (`read_note`), and the ones already written in the background when a name is kept (`match_all`).

**Whom it matches.** A person with an open contact in any space, or with other names. Never one whose contacts are all
sealed (private, or in a private space, locked or not), and never in a private note or a private space's
(`entry/contact_people.py`). A name two of them share is neither's, as an "@" of it is.

**What it costs.** The names are read once and kept by their first word until a contact, a person or a space is
written, so a save looks at the handful its own words could mean, whatever the size of the address book."""

from __future__ import annotations

import re
import threading
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from tessellate.core import database, text_memo
from tessellate.core.database import LIKE_ESCAPE, WRITTEN_MODELS, Contact, Entity, EntityMention, Entry, Space, like_escape, writes
from tessellate.entry import contact_people, name_sources, names_let_go
from tessellate.entry import people_names as said

CHUNK = 200
#: With more names than this a query for each would cost more than reading the notes.
_ASKED_FOR = 40
_WORD = re.compile(r"[^\W_]+")
#: `entry/people.py` puts its two here (it reads the contacts, which read this): the people an `@` can mean in a session's
#: view, and whom a text's mentions mean.
KNOWN: Callable[[Session], Any] | None = None
MEANT: Callable[[Any, str], Iterable[int]] | None = None


def _words(text: str) -> list[str]:
    return _WORD.findall(unicodedata.normalize("NFC", text).casefold())


@dataclass(frozen=True)
class _People:
    """Every name of the people kept by hand, by its first word."""

    names: dict[int, tuple[str, ...]] = field(default_factory=dict)
    firsts: dict[str, list[tuple[int, frozenset[str]]]] = field(default_factory=dict)
    #: A name with no letters in it (an emoji) has no first word, and one in a script with no spaces is inside
    #: another: always asked.
    odd: frozenset[int] = frozenset()
    #: The names of the sealed people an open note may still be a mention of: only ever let go of, never matched.
    sealed: dict[int, tuple[str, ...]] = field(default_factory=dict)

    @classmethod
    def of(cls, names: dict[int, tuple[str, ...]], sealed: dict[int, tuple[str, ...]] | None = None) -> _People:
        firsts: dict[str, list[tuple[int, frozenset[str]]]] = {}
        odd = set()
        for person, theirs in names.items():
            for name in theirs:
                words = _words(said.clean(name))
                if words and not said.runs_on(said.clean(name)):
                    firsts.setdefault(words[0], []).append((person, frozenset(words)))
                else:
                    odd.add(person)
        return cls(names, firsts, frozenset(odd), sealed or {})

    def only(self, people: set[int]) -> _People:
        return _People.of({i: names for i, names in self.names.items() if i in people})

    def said_in(self, text: str) -> set[int]:
        """Who the text names. `people_names.says` decides, asked only about those whose words are all there."""
        words = set(_words(text))
        maybe = {person for word in words & self.firsts.keys() for person, needs in self.firsts[word] if needs <= words}
        return {person for person in maybe | self.odd if said.says(text, self.names[person])}


_kept: dict[str, tuple[tuple, _People]] = {}
#: What the last finished housekeeping match was made from, by database.
_matched: dict[str, tuple] = {}
_lock = threading.Lock()


def _forget() -> None:
    with _lock:
        _kept.clear()


text_memo.register(_forget)


def _url(session: Session) -> str:
    return str(session.get_bind().url)


def _state() -> tuple[int, int, int]:
    return writes(Contact), writes(Entity), writes(Space)


def _by_name(session: Session, shown: set[int], hidden: set[int]) -> tuple[dict[int, tuple[str, ...]], dict[int, tuple[str, ...]]]:
    """(the names of the people kept by hand, those of the sealed ones)."""
    e = Entity.__table__.c
    names: dict[int, tuple[str, ...]] = {}
    sealed: dict[int, tuple[str, ...]] = {}
    people = select(e.id, e.name, e.aliases).where(e.merged_into.is_(None), or_(e.kind.is_(None), e.kind == "person"))
    for person, name, aliases in session.execute(people):
        if aliases or person in shown or person in hidden:
            theirs = dict.fromkeys([name, *(str(a) for a in aliases or [])])
            (sealed if person in hidden else names)[person] = tuple(n for n in theirs if n and said.clean(n))
    return names, sealed


def _read_people(session: Session) -> _People:
    names, sealed = _by_name(session, *contact_people.sides(session))
    theirs = {person: {said.folded(n) for n in every} for person, every in names.items()}
    holders = Counter(folded for every in theirs.values() for folded in every)
    #: A contact whose name another already had points at nobody, or at somebody it does not name: one more of that name.
    holders.update(folded for person, name in contact_people.open_names(session) if (folded := said.folded(name)) not in theirs.get(person, ()))
    return _People.of({person: tuple(n for n in theirs if holders[said.folded(n)] == 1) for person, theirs in names.items()}, sealed)


def _people(session: Session) -> _People:
    """The people kept by hand, less anyone sealed. A session with its own unsaved change to them reads them itself."""
    unsaved = (*session.new, *session.dirty, *session.deleted)
    if session.info.get(WRITTEN_MODELS, set()) & {Contact, Entity, Space} or any(isinstance(o, (Contact, Entity, Space)) for o in unsaved):
        return _read_people(session)
    url, state = _url(session), _state()
    with _lock:
        held = _kept.get(url)
    if held is not None and held[0] == state:
        return held[1]
    people = _read_people(session)
    with _lock:
        _kept[url] = (state, people)
    return people


def mention(session: Session, entity_id: int, found: dict[int, str | None]) -> int:
    """Mentions of the entity in these notes (`{note: who found it}`); a note gone, binned for good or private since gets none."""
    return _mention_all(session, {(entity_id, i) for i in found}, found)


def _mention_all(session: Session, pairs: set[tuple[int, int]], found: dict[int, str | None] | None = None) -> int:
    if not pairs:
        return 0
    entry_ids = {entry_id for _, entry_id in pairs}
    m = EntityMention
    held = select(m.entity_id, m.entry_id).where(m.entry_id.in_(entry_ids), m.entity_id.in_({p for p, _ in pairs}))
    have = {(person, entry_id) for person, entry_id in session.execute(held)}
    live = set(session.scalars(select(Entry.id).where(Entry.id.in_(entry_ids), contact_people.open_notes(session))))
    fresh = sorted(pair for pair in pairs - have if pair[1] in live)
    by = found or {}
    session.add_all(EntityMention(entity_id=person, entry_id=i, found_by=by.get(i, name_sources.NAME)) for person, i in fresh)
    return len(fresh)


def _known(session: Session, space: str) -> Any:
    """The people an `@` can mean in a note of that space."""
    with database.impersonate_workspace(session, space):
        return KNOWN(session)


def _still_meant(session: Session, entry: Entry, gone: set[int]) -> set[int]:
    """Those of `gone` the note's `@` mentions mean, in the asker's view or in the note's own space: "@Tom" is Tom
    Bright where there is one Tom, which the names by themselves do not say."""
    text = entry.content or ""
    if not gone or "@" not in text:
        return set()
    if KNOWN is None:  # nobody can say what an `@` means yet, so none of them is let go
        return gone
    meant = gone & set(MEANT(KNOWN(session), text))
    return meant if meant == gone else meant | (gone & set(MEANT(_known(session, entry.workspace_id or "default"), text)))


def _let_go_of_unsaid(session: Session, entry: Entry, people: _People, have: set[int], says: set[int]) -> None:
    """The mentions the app made (`have`), in a note that no longer says the name."""
    gone = (have & people.names.keys()) - says
    gone -= _still_meant(session, entry, gone)
    left = {person for person in have & people.sealed.keys() if not said.says(entry.content or "", people.sealed[person])}
    if gone or left:
        session.execute(delete(EntityMention).where(EntityMention.entry_id == entry.id, EntityMention.entity_id.in_(gone | left)))
    if left:  # a sealed contact's name does not stay for a note that no longer says it
        names_let_go.let_go(session, left)


def read_note(session: Session, entry: Entry) -> None:
    """A note was written or rewritten: who it names, among the people kept by hand. A mention a model made is
    left; one the app made goes when the note no longer says the name, nor means them with an `@`."""
    if entry.is_private or contact_people.in_private_space(session, entry.workspace_id):
        return
    people = _people(session)
    if not (people.names or people.sealed):
        return
    says = people.said_in(entry.content or "")
    have = dict(session.execute(select(EntityMention.entity_id, EntityMention.found_by).where(EntityMention.entry_id == entry.id)).all())
    session.add_all(EntityMention(entity_id=person, entry_id=entry.id, found_by=name_sources.NAME) for person in sorted(says - have.keys()))
    ours = {person for person, found_by in have.items() if name_sources.is_ours(found_by, entry)}
    if ours:
        _let_go_of_unsaid(session, entry, people, ours, says)


def _never() -> bool:
    return False


def _next_notes(session: Session, people: _People, cursor: int, chunk: int) -> list:
    query = select(Entry.id, Entry.content, Entry.workspace_id).where(Entry.id > cursor, contact_people.open_notes(session), Entry.is_deleted.is_(False))
    # The first word is enough to leave most notes unread ("@Tom" is Tom Bright); `says` decides on the text.
    words = {said.like_word(said.clean(name).split()[0]) for names in people.names.values() for name in names}
    if len(words) <= _ASKED_FOR and all(words):
        query = query.where(or_(*(Entry.content.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE) for word in words)))
    return session.execute(query.order_by(Entry.id).limit(max(1, chunk))).all()


def _named_by(session: Session, people: _People, rows: list) -> set[tuple[int, int]]:
    """(person, note) for everyone these notes name, in words or with an `@` as their own space reads it."""
    pairs = {(person, i) for i, content, _ in rows for person in people.said_in(content or "")}
    known: dict[str, Any] = {}
    for i, content, space in rows:
        if KNOWN is not None and "@" in (content or ""):
            space = space or "default"
            known[space] = known.get(space) or _known(session, space)
            pairs |= {(person, i) for person in set(MEANT(known[space], content)) & people.names.keys()}
    return pairs


def _scan(wanted: set[int] | None, stop: Callable[[], bool], chunk: int) -> tuple[int, bool]:
    """One reading of the notes for all of `wanted` (everybody, when None), a chunk at a time, each its own commit so
    a save never waits on it. How many mentions it made, and whether it reached the end."""
    from tessellate.core import deps

    added, cursor = 0, 0
    with deps.get_db().session() as session, database.impersonate_workspace(session, ""):
        while not stop():
            # Read again for each chunk: one gone, folded away, sealed or renamed meanwhile is matched no further.
            people = _people(session) if wanted is None else _people(session).only(wanted)
            rows = _next_notes(session, people, cursor, chunk) if people.firsts or people.odd else []
            if not rows:
                return added, True
            added += _mention_all(session, _named_by(session, people, rows))
            cursor = rows[-1][0]
            session.commit()
    return added, False


def match_all(entity_ids: Iterable[int], stop: Callable[[], bool] | None = None, chunk: int = CHUNK) -> int:
    """Every note that says a name of one of these people is a mention of them. One job, and one reading of the notes,
    for everybody one save kept; run twice it adds nothing. How many it added."""
    from tessellate.core import jobs

    return _scan(set(entity_ids), stop or jobs.stop_requested, chunk)[0]


def match_notes(entity_id: int, chunk: int = CHUNK) -> int:
    """`match_all` for one person."""
    return match_all([entity_id], chunk=chunk)


def match_missed(stop: Callable[[], bool] = _never, chunk: int = CHUNK) -> int:
    """Housekeeping's: the mentions no save and no job made, for everybody at once (contacts made before contacts were
    matched, a job that was stopped). Nothing written since the last one that finished, and no note is read."""
    from tessellate.core import deps

    with deps.get_db().session() as session:
        url = _url(session)

    def state() -> tuple:
        return (*_state(), writes(Entry))

    before, mentions = state(), writes(EntityMention)
    if _matched.get(url) == (*before, mentions):
        return 0
    added, finished = _scan(None, stop, chunk)
    if finished and state() == before:
        _matched[url] = (*before, writes(EntityMention))
    return added


def let_go_of_matches(session: Session, entity: Entity, binned_only: bool = False, unsaid_only: bool = False) -> None:
    """Take back the mentions of this person that the app made (`entry/name_sources.py`): what a model found is the
    notes' own, and stays. `binned_only` leaves the notes that are not in the bin, `unsaid_only` those that still name
    them, by a name nobody shares or an `@`."""
    with database.impersonate_workspace(session, ""):
        theirs = select(EntityMention.id, Entry).join(Entry, Entry.id == EntityMention.entry_id)
        theirs = theirs.where(EntityMention.entity_id == entity.id, name_sources.ours())
        rows = session.execute(theirs.where(Entry.is_deleted.is_(True)) if binned_only else theirs).all()
        if unsaid_only:
            people, who = _people(session), {entity.id}
            open_rows = [(i, e) for i, e in rows if not e.is_private]
            rows = [(i, e) for i, e in open_rows if not who & (people.said_in(e.content or "") | _still_meant(session, e, who))]
        ids = [i for i, _ in rows]
        for at in range(0, len(ids), 500):
            session.execute(delete(EntityMention).where(EntityMention.id.in_(ids[at : at + 500])), execution_options={"synchronize_session": False})
