"""Every name one person goes by, and whether a text says one of them. The one place that knows.

A person has a main name (`Entity.name`) and other names (`Entity.aliases`), set by hand (`repo/other_names.py`) or
left by a merge. Everything that knows a person by name asks here, so "Gen came over" counts for Genevieve in a
mention, a search, a promise, an event, a link offer and the graph alike:

- `spans(text, name)` and `first_said(text, names)`: where a text says a name, by one rule for what counts;
- `holder(session, name)`: whose name this is, a main name before an other one, through merges;
- `Book`: the people who have other names, for a reader that meets many words (a search, the promises, an answer).

**What counts as the name.** Whole words, any case. A name that is also an ordinary word ("Will", "Rose", "Buddy")
counts only with its capital, and where the capital could be the sentence's own ("Will call the bank") only in a
person's place ("Will said", "asked Will"). Three letters or fewer need the capital ("gen z" is nobody). "Mum" is
whoever the writer calls that, never "her mum" or "Tom's mum". An accent counts however it was typed, either
apostrophe is the same one, and a script with no spaces and no capitals (`_UNSPACED`) asks for neither.

A leaf: it reads the entity table and imports nothing that could come back here. A private contact's other names are
never in that table (`repo/other_names.py`), so nothing here can say one."""

from __future__ import annotations

import re
import string
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai import common_words
from tessellate.core.database import Entity, writes
from tessellate.core.read_scope import once

#: What people are called for short that a note also says of a thing. "Gene" and the surnames in `common_words.NAME_TOO` are not among them.
_PET_WORDS = frozenset(
    "buddy pal honey bear bean peanut pumpkin sunny red ace duke boss chief captain doc prof coach champ tiger angel "
    "princess baby bug bee bird birdie fish chip buster rusty smudge pepper cookie sugar sweetie love darling olive "
    "basil sky river storm stone rock blue pop pops star junior tiny shorty twin ducky monkey mouse cat dog fox wolf".split()
)
_NEVER_A_THING = frozenset("tony martin gene victor carol christian taylor tyler jean robin".split())
_MONTHS = frozenset("may june april august".split())
_FAMILY = frozenset(
    "mum mom mam mummy mommy dad daddy pa ma nan nana gran granny grandma grandpa grandad granddad papa auntie aunty "
    "aunt uncle sis bro".split()
)
#: Longest other name, and the shortest: one letter is an initial, and matches half a notebook.
NAME_MAX, NAME_MIN = 80, 2

_VERBS_ON = (
    r"called|calls|call|rang|rings|ring|phoned|phone|texted|text|emailed|email|messaged|message|asked|ask|told|tell|met|"
    r"meet|meeting|thanked|thank|visited|visit|invited|invite|hugged|owe|owes|dear|hi|hey|hello|chase|remind|see"
)
#: A verb done to a person, right before one.
_BEFORE_SURE = re.compile(rf"\b(?:{_VERBS_ON})$", re.IGNORECASE)
#: What stands right after one: something only a person does.
_AFTER = re.compile(
    r"(?: ?(?:['’]s\b|,|:)| (?:said|says|say|called|calls|came|comes|asked|asks|wants|wanted|needs|needed|told|texted|rang|sent|"
    r"paid|owes|owed|promised|agreed|thinks|thought|loves|loved|likes|liked|hates|gave|brought|took|got|went|left|made|"
    r"turned|met|and (?:I|me|we)\b|(?:is|was|will be) (?:coming|here|back|visiting|away|ill|sick|home|late|staying|"
    r"bringing|going|[a-z]+ing)|has [a-z]+ed|hasn['’]t|didn['’]t|doesn['’]t|won['’]t|will|never|still|just|also|over)\b)"
)
_AFTER_SURE = re.compile(r"\s(?:said|says|called|came|asked|wants|told|texted|rang|sent|promised|and\s+I)\b")
_SOMEONES = re.compile(r"(?:\b(?:a|an|the|his|her|their|your|whose|each|every|any|no)|['’]s|s['’])\s+$", re.IGNORECASE)
_MARKS = frozenset(".,;:!?)")
#: What a line can begin with before its words: a bullet, a box, a number, a heading's marks.
_LEAD_MARKS = string.whitespace + string.digits + "#>*+-.)[]xX"
_ENDS_THING = re.compile(r"$|[.,;:!?)]| (?:to|about|for|back|and|today|yesterday|tomorrow|tonight|on|if|that|again)\b")
_NEAR = 40
#: Han, kana, Thai, Lao, Burmese and Khmer: words run on, so nothing round a name says where it ends.
_UNSPACED = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
#: An accent typed apart from its letter is no word character to `re`, and the letter without it is another name.
_ACCENTS = "\u0300-\u036f"
_APOSTROPHES = "['\u2018\u2019]"


#: A capital word straight after a first name is somebody's surname: "Sam Price" is not the one Sam you know, though
#: "Sam I owe" and "Sam Monday" say no more than Sam.
SURNAME = r"[ \t]{1,200}(?!I\b|(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b|To(?:day|morrow|night)\b)[^\W\d_a-z]"
SURNAME_NEXT = re.compile(SURNAME)


def clean(name: object) -> str:
    """A name as kept: one line, no `@` or quotes round it, at most `NAME_MAX`."""
    return " ".join(unicodedata.normalize("NFC", str(name or "")).split()).strip("@\"'“”‘’ ,;.")[:NAME_MAX].strip()


def folded(name: object) -> str:
    return clean(name).casefold().replace("’", "'").replace("‘", "'")


def runs_on(name: str) -> bool:
    """Whether the name is in a script with no spaces, so a text's words do not hold it. One such character alone is
    part of too many words to be looked for inside them."""
    return len(name) > 1 and _UNSPACED.search(name) is not None


def like_word(name: str) -> str:
    """The longest part of the name a database's own search finds however it was typed (ASCII letters alone, and "ss"
    may be written "ß"); "" when there is none, which every text holds."""
    return max(re.findall(r"[a-z0-9]+", re.sub("ss", " ", clean(name).lower())), key=len, default="")


def _letter(char: str) -> str:
    apart = unicodedata.normalize("NFD", char)
    if char in "'‘’":
        return _APOSTROPHES
    return re.escape(char) if apart == char else f"(?:{re.escape(char)}|{re.escape(apart)})"


def _word(word: str) -> str:
    return "(?:ss|[ßẞ])".join("".join(map(_letter, part)) for part in re.split("ss|[ßẞ]", word, flags=re.IGNORECASE))


@lru_cache(maxsize=4096)
def _pattern(name: str, marked: bool = False) -> re.Pattern[str]:
    """`marked`: with a bold or italic mark round some of its words, which is no place to put a link or a highlight."""
    words = (r"[*_]{0,3}\s+[*_]{0,3}" if marked else r"\s+").join(map(_word, name.split()))
    before, after = (r"(?<![^\W_])(?<!-)(?<![^\W_]_)", r"[^\W_]|_\w") if marked else (r"(?<![\w-])", r"\w")
    before = "" if runs_on(name) and _UNSPACED.match(name[0]) else before
    end = "" if runs_on(name) and _UNSPACED.match(name[-1]) else rf"(?!{after}|-\w|[{_ACCENTS}])"
    return re.compile(before + words + end, re.IGNORECASE)


@lru_cache(maxsize=2048)
def kind_of(name: str) -> str:
    """Which rule a name is read by: "family", "month", "word" (an ordinary word too), "short" or "plain"."""
    words = folded(name).split()
    if len(words) == 1 and words[0] in _FAMILY:
        return "family"
    if len(words) == 1 and words[0] in _MONTHS:
        return "month"
    if words and all((w in common_words.WORDS or w in common_words.NAME_TOO or w in _PET_WORDS) and w not in _NEVER_A_THING for w in words):
        return "word"
    return "short" if len("".join(words)) <= 3 else "plain"


def is_ordinary(name: str) -> bool:
    """Whether the name is an ordinary word as well, so a word search for it would find the word."""
    return kind_of(name) != "plain"


def _after_verb(before: str) -> bool:
    """Whether a verb done to a person stands right before."""
    return before[-1:].isspace() and _BEFORE_SURE.search(before.rstrip()) is not None


def _one_spaced(after: str) -> str:
    return (" " if after[:1].isspace() else "") + " ".join(after.split())


def _opens(before: str) -> bool:
    """Whether a sentence, a line, a quote or a bracket begins here, past a line's own marks."""
    held = before.rstrip(_LEAD_MARKS)
    marks = before[len(held):]
    if not held or "\n" in marks or held[-1] in "\"“(" or re.search(r"\.\)*\s", marks):
        return True
    closed = held.rstrip("\"'”’)")
    return bool(closed) and closed[-1] in ".!?:;" and marks.lstrip(")")[:1].isspace()


def _ends_thing(after: str) -> bool:
    """Whether a verb's object ends here: a mark, the end of the line, or a word that goes on to something else."""
    rest = _one_spaced(after)
    return not after.strip() or "\n" in after[:len(after) - len(after.lstrip())] or _ENDS_THING.match(rest) is not None or rest[:1] == " " and rest[1:2] in _MARKS


def _word_counts(text: str, start: int, end: int, said: str) -> bool:
    before, after = text[max(0, start - _NEAR):start], text[end:end + _NEAR]
    if not said[0].isupper():
        return _after_verb(before) and _ends_thing(after)
    line = text[text.rfind("\n", 0, start) + 1:(text.find("\n", end) + 1 or len(text) + 1) - 1]
    if line.strip("#>*-+ \t.!") == said:
        return True  # the line is the name
    if _opens(before) or line.lstrip().startswith("#"):
        return _AFTER.match(_one_spaced(after)) is not None or _after_verb(before)
    return True


def _counts(rule: str, text: str, start: int, end: int) -> bool:
    said = text[start:end]
    if rule == "plain" or text[max(0, start - 1):start] == "@":
        return True
    if rule == "family":
        return not _SOMEONES.search(text[max(0, start - _NEAR):start])
    if rule == "short":  # "Gen Z" and "Gen 2" are not Gen
        capital = said[0].isupper() or said[0].lower() == said[0].upper()  # or a script that has none
        return capital and re.match(r"\s(?:[A-Z]|\d+)\b(?!['’])", text[end:end + 6]) is None
    if rule == "month":
        before = text[max(0, start - _NEAR):start]
        return said[0].isupper() and bool(_AFTER_SURE.match(text[end:end + _NEAR]) or _after_verb(before) or re.search(r"\bwith\s+$", before))
    return _word_counts(text, start, end, said)


def spans(text: str | None, name: str, marked: bool = False) -> Iterator[tuple[int, int]]:
    """Each place `text` says `name` meaning somebody; `marked`, also with bold or italic on some of its words."""
    text, name = text or "", clean(name)
    if not name or like_word(name) not in text.lower():
        return
    rule = kind_of(name)
    for match in _pattern(name, marked).finditer(text):
        if _counts(rule, text, *match.span()):
            yield match.span()


def first_said(text: str | None, names: Iterable[str]) -> tuple[int, int] | None:
    """The first place the text says any of the names; the longest one where two start together."""
    found = [hit for name in names if (hit := next(spans(text, name), None))]
    return min(found, key=lambda span: (span[0], -span[1])) if found else None


def says(text: str | None, names: str | Iterable[str]) -> bool:
    names = [names] if isinstance(names, str) else list(names)
    if first_said(text, names) is not None:
        return True
    return ("*" in (text or "") or "_" in (text or "")) and any(next(spans(text, name, marked=True), None) for name in names)


class Names:
    """Every name of one entity, longest first, and where a text says one. A place or a project is found as it is
    written, any case; a person by the rules above."""

    def __init__(self, names: Iterable[str], person: bool = True) -> None:
        self.names = sorted({clean(n) for n in names if clean(n)}, key=lambda n: (-len(n), n))
        self.firsts = {n.split()[0].casefold() for n in self.names}
        self._person = person

    def first(self, text: str | None) -> tuple[int, int] | None:
        if self._person:
            return first_said(text, self.names)
        found = [hit.span() for n in self.names if (hit := _pattern(n).search(text or ""))]
        return min(found, key=lambda span: (span[0], -span[1])) if found else None


def names_of(entity: Entity) -> list[str]:
    """Its main name, then its other names."""
    return [name for name in dict.fromkeys([entity.name, *(str(a) for a in entity.aliases or [])]) if name and name.strip()]


def survivor(session: Session, entity: Entity | None) -> Entity | None:
    """The entity a chain of merges ends at (ten hops at most: a cycle is a bug elsewhere and must not hang here)."""
    for _ in range(10):
        if entity is None or entity.merged_into is None:
            return entity
        entity = session.get(Entity, entity.merged_into)
    return entity


def holders(session: Session, name: str) -> list[Entity]:
    """Everyone who goes by `name`: those whose main name it is, then those with it as an other name."""
    want = folded(name)
    if not want:
        return []
    if want.isascii() and "'" not in want:
        same = func.lower(Entity.name) == clean(name).lower()
    else:  # the database folds ASCII alone, and an apostrophe is written two ways
        same = Entity.id.in_([i for i, main in session.execute(select(Entity.id, Entity.name)) if folded(main) == want])
    main = list(session.scalars(select(Entity).where(same)))
    other = [e for e in with_other_names(session) if any(folded(alias) == want for alias in e.aliases or [])]
    live = [survivor(session, e) for e in [*sorted(main, key=lambda e: (e.merged_into is not None, e.id)), *other]]
    return list({e.id: e for e in live if e is not None and e.merged_into is None}.values())


def holder(session: Session, name: str) -> Entity | None:
    return next(iter(holders(session, name)), None)


def with_other_names(session: Session) -> list[Entity]:
    return list(session.scalars(select(Entity).where(Entity.aliases.is_not(None), Entity.merged_into.is_(None)).order_by(Entity.id)))


@dataclass(frozen=True)
class Person:
    """Somebody with more than one name. `said` is every way to say them: the names, and the first of a full main
    name when it is nobody else's."""

    id: int
    name: str
    others: tuple[str, ...]
    said: tuple[str, ...]


class Book:
    """The people who have other names, by each name. A name two of them share is neither's here."""

    def __init__(self, people: Iterable[Person]) -> None:
        self.people = list(people)
        self._by: dict[str, set[int]] = {}
        for at, person in enumerate(self.people):
            for name in person.said:
                self._by.setdefault(folded(name), set()).add(at)

    def __bool__(self) -> bool:
        return bool(self.people)

    def who(self, name: str) -> Person | None:
        found = self._by.get(folded(name), set())
        return self.people[next(iter(found))] if len(found) == 1 else None

    def named_in(self, text: str) -> list[Person]:
        """Everyone a question names, in any case: "what do i owe gen" is about Gen."""
        found = " ".join(re.findall(r"[^\W_]+", (text or "").casefold()))
        words = f" {found} "
        hits = {at for name, held in self._by.items() if len(held) == 1 and f" {name} " in words for at in held}
        return [self.people[at] for at in sorted(hits)]


def book(session: Session) -> Book:
    """Read once a turn (a question asks sixteen times), and again as soon as a name is added or changed."""
    return once(session, "people_book", writes(Entity), lambda: _book(session))


def _book(session: Session) -> Book:
    rows = [e for e in with_other_names(session) if e.kind in (None, "person") and e.name]
    if not rows:
        return Book([])
    firsts: dict[str, set[int]] = {}
    for entity_id, name in session.execute(select(Entity.id, Entity.name).where(Entity.merged_into.is_(None))):
        firsts.setdefault(folded(name).split(" ")[0], set()).add(entity_id)
    people = []
    for entity in rows:
        names, first = names_of(entity), clean(entity.name).split(" ")[0]
        alone = " " in clean(entity.name) and firsts.get(folded(first)) == {entity.id} and not is_ordinary(first)
        people.append(Person(entity.id, entity.name, tuple(names[1:]), tuple([*names, *([first] if alone else [])])))
    return Book(people)
