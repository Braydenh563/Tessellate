"""The other names a note gives somebody: "Genevieve, or Gen", "everyone calls her Gen" (w-nicknames-1222).

They are offered on the person's page and taken with one press, never set by themselves (`offered`). A line that says
it outright ("goes by", "known as", "calls her") may give any name; one that only puts two names side by side
("Genevieve, or Gen", "Genevieve (Gen)") counts when the second is a short form of the first, since "Genevieve, or
Tom" is two people. "Her" is this person only in a note that names nobody else."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entity, Entry, like_escape
from tessellate.entry import people_names, properties
from tessellate.entry.contact_people import open_notes

#: Short forms that do not open as the name does.
_SHORT_FOR = {
    "robert": "bob bobby", "william": "bill billy", "richard": "dick rick ricky", "edward": "ted teddy ned", "elizabeth": "beth betty libby lizzie liz",
    "margaret": "peggy meg maggie", "james": "jim jimmy", "john": "jack", "henry": "harry hank", "charles": "chuck", "alexander": "sandy sasha xander lex",
    "alexandra": "sandy sasha lexi", "katherine": "kit kitty kate kathy", "catherine": "kate kit kitty kathy", "mary": "molly polly", "sarah": "sally",
    "anthony": "tony", "andrew": "drew", "theodore": "ted teddy", "christopher": "kit topher", "patricia": "trish tricia", "antonio": "tony",
    "anne": "nancy", "helen": "nell", "eleanor": "nell nora", "rebecca": "becky becca", "michael": "mick", "lawrence": "larry", "genevieve": "vivi ginny",
}
_NAME = r"[A-Z][\w'’-]{1,24}(?:\s[A-Z][\w'’-]{1,24})?"
_OUTRIGHT = r"(?:is|was)\s+(?:also\s+|usually\s+|always\s+|better\s+)?(?:known\s+as|called|nicknamed)|goes\s+by|prefers\s+to\s+be\s+called|likes\s+to\s+be\s+called|(?:,\s*)?(?:aka|a\.k\.a\.|also\s+known\s+as|also\s+called|nicknamed|known\s+as)"
_CALLS = re.compile(rf"\b(?i:everyone|everybody|people|friends|family|they|we|i|who|all)\s+(?:(?i:just|all|always|usually|only)\s+)*(?i:calls?|called)\s+(?i:her|him|them)\s+(?P<name>{_NAME})(?=\s*(?:$|[.,;!?)\n]|\s(?:now|too|for|and|but|because|at|since|as)\b))")
#: A day, a month or another word for a time is nobody's other name ("goes by June" is left to be typed).
_TIMES = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october "
    "november december today tomorrow tonight yesterday morning afternoon evening night noon midnight midday weekend weekday week "
    "month year spring summer autumn winter christmas easter".split()
)
#: At most this many of the newest notes are read, and this many names offered.
NOTES, OFFERS = 200, 3


@dataclass(frozen=True)
class Said:
    name: str
    line: str


def is_short_for(short: str, full: str) -> bool:
    """Whether one name is a short form of the other: "Gen" of Genevieve, "Bob" of Robert."""
    short, full = people_names.folded(short), people_names.folded(full).split(" ")[0]
    if not short.isalpha() or len(short) < 2 or short == full:
        return False
    if short in _SHORT_FOR.get(full, "").split():
        return True
    stem = re.sub(r"(?:ie|y|i|s)$", "", short) if len(short) > 3 else short
    return len(short) <= len(full) and stem[:2] == full[:2] and full.startswith((stem, stem[:-1] if stem[-1:] == stem[-2:-1] else stem))


def _beside(line: str, own: str) -> Iterable[tuple[str, int, bool]]:
    """(name, where, said outright) for each name one line puts to `own`."""
    main = rf"(?<![\w-]){re.escape(own)}"
    for found in re.finditer(rf"{main}\s*(?:{_OUTRIGHT})\s*(?P<name>{_NAME})(?=\s*(?:$|[.,;!?)\n]|\s(?:to|at|by|in|now|these|when|and|since)\b))", line):
        yield found["name"], found.start(), True
    for found in re.finditer(rf"{main}\s*(?:,\s*or\s+|\(\s*|,\s*|\s+prefers\s+)(?P<name>{_NAME})(?P<sure>\s+for\s+short)?\s*(?:[,.);]|$)", line):
        yield found["name"], found.start(), bool(found["sure"])
    for found in re.finditer(rf"(?<![\w-])(?P<name>{_NAME})\s+is\s+(?:short\s+for|(?:the\s+)?nickname\s+(?:of|for))\s+{re.escape(own)}(?!\w)", line):
        yield found["name"], found.start(), True


def _sentence(line: str, at: int) -> str:
    start = max((m.end() for m in re.finditer(r"[.!?]\s+", line[:at])), default=0)
    end = re.search(r"[.!?](?:\s|$)", line[at:])
    return line[start: at + end.start() if end else len(line)].strip(" #>*-+\t").removeprefix("[ ]").removeprefix("[x]").strip()[:200]


def read(text: str | None, names: list[str], others: Iterable[str] = ()) -> list[Said]:
    """The names `text` gives the person called `names`; `others` are the other people it may name."""
    found: dict[str, Said] = {}
    about = people_names.says(text, names)
    #: "Gen" may be somebody of its own in the notes already: that is who the line says she is.
    alone = lambda name: about and not people_names.says(text, [o for o in others if people_names.folded(o) != people_names.folded(name)])  # noqa: E731
    for line in str(text or "").splitlines():
        hits = [(name, at) for own in names for name, at, sure in _beside(line, own) if sure or is_short_for(name, own)]
        hits += [(m["name"], m.start()) for m in _CALLS.finditer(line) if alone(m["name"])]
        for name, at in hits:
            found.setdefault(people_names.folded(name), Said(people_names.clean(name), _sentence(line, at)))
    have = {people_names.folded(n) for n in names}
    return [hit for key, hit in found.items() if key not in have and not _a_time(key)]


def _a_time(name: str) -> bool:
    return any(word in _TIMES or word.removesuffix("s") in _TIMES for word in name.split())


#: A first word that is how somebody is addressed, not what they are called.
_TITLES = frozenset("dr mr mrs ms miss mx prof professor sir dame lord lady rev father sister st".split())


def _first_name(name: str, others: Iterable[str]) -> str:
    """The first name of a full one, "" where it could not be told to be theirs: a title, "Mum", or somebody else's too."""
    words = people_names.clean(name).split()
    key = people_names.folded(words[0]) if words else ""
    if len(words) < 2 or len(key) < people_names.NAME_MIN or key.strip(".") in _TITLES or people_names.kind_of(words[0]) == "family":
        return ""
    return "" if any(people_names.folded(other).split()[:1] == [key] for other in others) else words[0]


def _others(session: Session, entity: Entity) -> list[str]:
    """Every name of the other people."""
    people = session.scalars(select(Entity).where(Entity.kind == "person", Entity.id != entity.id))
    return [name for other in people for name in people_names.names_of(other)]


def _by_first_name(text: str, first: str) -> list[Said]:
    """The sentence that says the first name on its own: "Priya Shah" is another Priya, and "Priya Nair" the whole name."""
    for line in text.splitlines() if first else ():
        for start, end in people_names.spans(line, first):
            if line[start].isupper() and not re.match(r"[ \t]+[A-Z][\w'’-]", line[end:]):
                return [Said(first, _sentence(line, start))]
    return []


def offered(session: Session, entity: Entity | None, known: Iterable[str], taken: Callable[[str], bool]) -> list[dict]:
    """`[{name, note_id, said}]`: what the person's open notes also call them, less the names they have (`known` too)
    and any `taken` says is somebody else's."""
    if entity is None or entity.kind not in (None, "person"):
        return []
    names = people_names.names_of(entity)
    others = _others(session, entity)
    first = _first_name(entity.name, others)
    if not names:  # a sealed contact's person, whose name is in its row alone
        return []
    #: By their words, not their mention rows: with no model a name nobody has added to has none yet.
    saying = or_(*(Entry.content.ilike(f"%{like_escape(name)}%", escape=LIKE_ESCAPE) for name in filter(None, (*names, first))))
    rows = session.execute(
        select(Entry.id, Entry.content).where(saying, open_notes(session), Entry.is_deleted.is_(False), Entry.archived_at.is_(None))
        .order_by(Entry.id.desc()).limit(NOTES)
    ).all()
    have, out = {people_names.folded(n) for n in (*names, *known)}, []
    for note_id, written in rows:
        content = properties.strip(written)  # who came to a meeting is a list, not something said
        for hit in [*read(content, names, others), *_by_first_name(content or "", first)] if len(out) < OFFERS else ():
            key = people_names.folded(hit.name)
            if key not in have and not taken(hit.name):
                have.add(key)
                out.append({"name": hit.name, "note_id": note_id, "said": hit.line})
    return out[:OFFERS]

