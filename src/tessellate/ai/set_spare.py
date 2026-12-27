"""What "except ..." leaves out of a set an act is on, or what "but only ..." keeps it to (L-chat-7401).

An exception is what a person asked to be kept, so it is read at its widest: "except garden" spares what is tagged,
filed or titled garden, and "the pinned ones and the work ones" spares both. A part nobody can read stops the act: the
question back costs a line, a note taken by mistake costs the note.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from tessellate.ai import query_kinds, query_run, recognise_windows, set_limits
from tessellate.ai.query_read import Cond, Plan
from tessellate.core.listing import listed
from tessellate.core.lazyre import lazy_compile

Planned = Callable[[str, query_kinds.Book], Plan | None]

_AND = lazy_compile(r"\s*[,;]\s*(?:(?:and|or|nor|plus)\s+)?|\s+(?:and|or|nor|plus|&|but not|except)\s+", re.IGNORECASE)
_BETWEEN = lazy_compile(r"\b(between \S+(?: \S+)?) and (?=\S)", re.IGNORECASE)
_AGAIN = lazy_compile(r"^(?:(?:also|not|except|excluding|even|maybe|for|from|please|they'?re|they are|it'?s|it is|if|that|which|are|aren'?t|isn'?t|do|does|don'?t|doesn'?t)\s+)+(?=\S)", re.IGNORECASE)
_ANY_END = lazy_compile(r"\b(?:newest|oldest|latest|longest|shortest|last|first|most recent)\b", re.IGNORECASE)
_LEADS = lazy_compile(r"^(?:(?:the|my|our|a|an|any|all|every|each|those|that|these|one|of|notes?|ones?|about|called|named|titled|anything|everything|stuff|with|tagged)\s+)+", re.IGNORECASE)
_NOUN = lazy_compile(r"(?:^|\s+)(?:notes?|ones?|entry|entries|stuff|things?)$", re.IGNORECASE)
#: "Tagged garden", "in Travel": the field was said, so only it is meant.
_FIELD_SAID = lazy_compile(r"#|\b(?:tag(?:ged|s)?|label(?:l?ed|s)?|categor(?:y|ies)|filed|in|under|space)\b", re.IGNORECASE)
#: "The one that mentions snacks": what the note says, asked for in those words.
_SAYS = lazy_compile(r"\b(?:about|mention(?:s|ing)?|that says?|saying|containing?|with the words?)\b", re.IGNORECASE)
_WORD = lazy_compile(r"[^\W_]+")
_QUOTED = lazy_compile(r"[\"“][^\"“”]*[\"”]")
#: A part that is a name in quotes and nothing that narrows it ("the “wifi” one").
_QUOTED_NAME = lazy_compile(r"^(?:(?:the|my|our|a|an|that|those|these|one|notes?|ones?|called|named|titled)\s+)*"
                            r"[\"“](?P<name>[^\"“”]+)[\"”](?:\s+(?:notes?|ones?|entry|entries))?$", re.IGNORECASE)
#: Words that name no note by themselves.
#: "The second newest" is one note along, which no reader here counts to.
_ONE_ALONG = lazy_compile(r"\b\w*(?:nd|rd|th)[ -](?:to )?(?:newest|oldest|latest|last|longest|shortest|most recent)\b|\blast but \w+\b|\bpenultimate\b", re.IGNORECASE)
_EMPTY = frozenset("the a an my our it its them this that these those one ones few some couple several any all most many other others rest good best bad worst important useful interesting nice big small old new recent mine and or not to of in on".split())
_FIELDS = ("tags", "category", "space")
#: What a note is or when it was made: none like that is an answer, where a name nobody has is a slip.
_STATES = ("pinned", "created_at")
#: Where a name may stand on a note: its tags, where it is filed, its title.
_NAMES = (lambda r: r.get("tags") or (), lambda r: (r.get("category") or "", r.get("space") or ""), lambda r: (r.get("title") or "",))


@dataclass
class Spared:
    ids: set[int] = field(default_factory=set)
    said: list[str] = field(default_factory=list)
    unread: str = ""
    """The part no reader knew: nothing is planned then."""
    several: str = ""
    """The word "only ..." was said with, where it is more than one thing."""


def stems(text: str) -> set[str]:
    return {w.lower().removesuffix("s") for w in _WORD.findall(text)}


def _a_word(cond: Cond, said: str) -> bool:
    """Whether a condition is only a word that may be a tag, a category or a title ("the garden ones")."""
    return cond.op in ("says", "silent") or cond.key in _FIELDS and cond.op in ("is", "any") and not _FIELD_SAID.search(said)


def meanings(name: str, book: query_kinds.Book) -> list[set[int]]:
    """The notes with the name for a tag, for a category or space, and in the title: one set each."""
    wanted = stems(name)
    if not wanted - _EMPTY or all(w.isdigit() for w in wanted):
        return []
    found = [{r["id"] for r in book.rows("note") if any(wanted <= stems(str(t)) for t in names(r))} for names in _NAMES]
    return [ids for ids in found if ids]


_KIND = lazy_compile(r"\b(?:my|the|our)\s+(?P<name>(?:[\w'-]+\s+){1,3}?)(?:notes|ones|entries)\b", re.IGNORECASE)
_KIND_OF = lazy_compile(r"\bof\s+(?:all\s+)?(?:my|the|our)\s+(?P<name>(?:[\w'-]+\s+){1,3}?)(?:notes|ones|entries)\b", re.IGNORECASE)


def outside(phrase: str, planned: set[int], book: query_kinds.Book) -> str:
    """The kind the words name ("work") where a planned note is not of it, or "". It looks at the notes and never at how
    the sentence was read, so a misreading cannot reach past the kind it names (L-chat-7401)."""
    left = set_limits.first(phrase)
    before = phrase[: phrase.find(left)] if left and left in phrase else phrase
    said = [m["name"].strip() for m in _KIND_OF.finditer(phrase)] + ([] if _AND.search(before) else [m["name"].strip() for m in _KIND.finditer(before)])
    return next((name for name in said if (kind := _of_kind(name, book)) and not planned <= kind), "")


def _of_kind(name: str, book: query_kinds.Book) -> set[int]:
    """The notes a tag, a category or a space of that name has, with those that say it; none when nothing is called so."""
    wanted, rows = stems(name), book.rows("note")
    if not wanted - _EMPTY or not any(wanted <= stems(str(n)) for row in rows for names in _NAMES[:2] for n in names(row)):
        return set()
    return {row["id"] for row in rows if wanted <= stems(f"{row.get('content') or ''} {' '.join(map(str, row.get('tags') or ()))} {row.get('category') or ''} {row.get('space') or ''}")}


def _bare(part: str) -> str:
    return _NOUN.sub("", _LEADS.sub("", _NOUN.sub("", part.strip()) + " ").strip()).strip(" '\"“”")


def _in_the_words(part: str, name: str, session, helpers: dict) -> set[int]:  # noqa: ANN001
    """One note named by what it says ("the one about snacks")."""
    if not (_SAYS.search(part) or re.search(r"\b(?:one|note|entry)$", part, re.I)) or not stems(name) - _EMPTY:
        return set()
    return {e.id for e in helpers["notes_about"](session, name, False)}


def _titles(ids: set[int], rows: list[dict]) -> list[str]:
    return [f"“{r['_title']}”" for r in rows if r["id"] in ids]


def shown(rows: list[dict]) -> str:
    return listed(_titles({r["id"] for r in rows}, rows)) if len(rows) <= 3 else f"{len(rows)} others with that name"


def count_in(words: str) -> int | None:
    """The first number said ("the last three")."""
    return next((n for w in words.lower().split() if (n := int(w) if w.isdigit() else 2 if w == "couple" else recognise_windows.number_word_value(w))), None)


#: "One of my work notes", "some travel ones", "a garden note": how many, and never which.
_NOT_WHICH = lazy_compile(r"^(?:(?:one|two|three|four|five|six|seven|eight|nine|ten|\d{1,3}(?! (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))|some|a few|few|several|half|most|a couple|another|either|both|enough|whichever|whatever)\b(?!\s+(?:newest|oldest|latest|longest|shortest|last|first|most recent)\b)(?!\s*:\d))", re.IGNORECASE)
_PART_OF = lazy_compile(r"^(?P<some>\S.*?)\s+(?:of|from|out of)\s+(?:all\s+)?(?:the|my|our|these|those)\s+(?P<of>\S.*)$", re.IGNORECASE)


def part_of(but: str) -> tuple[str, str] | None:
    """("the newest", "work notes") of "the newest of my work notes": what is kept, and the set it is one of."""
    found = _PART_OF.match(but)
    return (found["some"], found["of"]) if found and re.search(r"\bof\b", but[: found.start("of")], re.I) else None


def not_which(part: str) -> bool:
    """Whether a part says how many and not which ("one of them", "two")."""
    return bool(_NOT_WHICH.match(part)) and not _ANY_END.search(part)


def from_the_top(phrase: str) -> str:
    """"The top 3", "the bottom one" as the newest and the oldest: a list of notes is shown newest first."""
    def end(said: re.Match) -> str:
        return f"{said[1]}{'newest' if said[2].lower() == 'top' else 'oldest'}" if said[3] in ("", "one", "ones", "note", "notes") or count_in(said[3]) else said[0]

    return re.sub(r"\b((?:the |my )(?:very )?)(top|bottom)\b(?=\s*(\S*))", end, phrase, flags=re.I)


def named_not(plan: Plan, phrase: str, book: query_kinds.Book) -> set[int]:
    """The notes "that aren't about travel" names: said without a field, so a tag or a title of that name counts."""
    words = [c for c in plan.conds if c.op in ("silent", "not") and (c.op == "silent" or c.key in _FIELDS and not _FIELD_SAID.search(phrase))]
    values = [v for c in words for v in cond_values(c)]
    return set().union(*(m for v in values for m in meanings(v, book))) if values else set()


class Reader:
    def __init__(self, rows: list[dict], book: query_kinds.Book, session, helpers: dict, planned: Planned, noun: Callable[[Plan, list[dict]], str]) -> None:  # noqa: ANN001
        self.rows, self.book, self.session, self.helpers, self.planned, self.noun = rows, book, session, helpers, planned, noun
        self.here = {r["id"] for r in rows}

    def read(self, but: str, only: bool) -> Spared:
        """Every part of `but`; joined parts add up."""
        out = Spared()
        whole = _bare(but).casefold()
        titled = {r["id"] for r in self.book.rows("note") if whole and str(r.get("title") or "").strip().casefold() == whole}
        parts = [but] if titled else _parts(but)
        for part in parts:
            part = _AGAIN.sub("", part.strip())
            found = (titled | set().union(*meanings(_bare(part), self.book)), "") if titled else self._read_part(part, only, out)
            if found is None:
                out.unread = part
                return out
            ids, label = found
            out.ids |= ids
            out.said += [one for one in self._label(part, ids, label) if one not in out.said]
        return out

    def _quoted(self, part: str) -> tuple[set[int], str] | None:
        """Notes titled exactly so, else every note the name may mean; none asks."""
        name = _QUOTED_NAME.match(part)["name"].strip()
        ids = {r["id"] for r in self.book.rows("note") if str(r.get("title") or "").strip().casefold() == name.casefold()}
        ids = ids or set().union(*meanings(name, self.book))
        return (ids, "") if ids else None

    def _read_part(self, part: str, only: bool, out: Spared) -> tuple[set[int], str] | None:
        if _QUOTED_NAME.match(part):
            return self._quoted(part)
        if _QUOTED.search(part) and not _FIELD_SAID.search(_QUOTED.sub(" ", part)):
            return None  # quotes with more said about them: not read for certain
        found = None if self._unread(part) else self._part(part, only, out)
        #: "A garden note" is one of several and never which, unless there is just one.
        return None if found and len(found[0]) > 1 and re.match(r"an?\s", part, re.I) else found

    def _unread(self, part: str) -> bool:
        """A part with a limit of its own, a set inside it, or a number of notes and no word for which."""
        return bool(_ONE_ALONG.search(part) or not_which(part) or part_of(part) or set_limits.first(part))

    def _label(self, part: str, ids: set[int], label: str) -> list[str]:
        shown = ids & self.here
        if label:
            return [label]
        if not shown:
            return [f"“{_bare(part)}” (none of these)"]
        return _titles(shown, self.rows) if len(shown) <= 3 else [f"the {len(shown)} notes under “{_bare(part)}”"]

    def of_a_kind(self, but: str) -> Plan | None:
        """The set "all but the newest 2 garden notes" is of: the garden notes, not the notebook."""
        plan = None if _ONE_ALONG.search(but) or _AND.search(but) else self._plan_of(but)
        return replace(plan, limit=None) if plan is not None and plan.limit and plan.conds else None

    def _part(self, part: str, only: bool, out: Spared) -> tuple[set[int], str] | None:
        if ends := self._from_an_end(part):
            return ends
        plan = self._plan_of(part)
        if plan is not None and plan.limit:
            return None if self._no_number(part) else self._first_of(plan, part)
        words = [c for c in plan.conds if _a_word(c, part)] if plan else []
        if plan is not None and not words:
            found = query_run.run(plan, self.book).rows
            if not found and any(c.key not in _STATES for c in plan.conds):
                return None  # "tagged gardn": a name with nothing under it may be a slip
            ids = {r["id"] for r in found}
            return ids, f"the {self.noun(plan, found)}{'' if ids & self.here else ' (none of these)'}"
        return self._by_name(plan, words, part, only, out)

    def _plan_of(self, part: str) -> Plan | None:
        """The part as a set of notes in the query reader's words ("pinned ones", "from march")."""
        many = part if re.search(r"\b(?:notes?|entries|entry|ones?|stuff|anything|everything)\b", part, re.I) else f"{part} notes"
        many = re.sub(r"\b(?:ones|those|anything|everything)\b", "notes", many, count=1, flags=re.I)
        return next((p for said in (many, f"notes {part}") if (p := self.planned(said, self.book)) and (p.conds or p.limit)), None)

    def _by_name(self, plan: Plan | None, words: list[Cond], part: str, only: bool, out: Spared) -> tuple[set[int], str] | None:
        if any(c.op == "silent" for c in words):
            return self._found(plan), ""
        name, rest = _bare(part), tuple(c for c in plan.conds if c not in words) if plan else ()
        means = self._means(words, name, bool(rest))
        if only and self._differ(means):
            out.several = name
        ids = set().union(*means) if means else _in_the_words(part, name, self.session, self.helpers)
        ids = ids & self._found(replace(plan, conds=rest)) if rest else ids
        return (ids, "") if ids else None

    def _means(self, words: list[Cond], name: str, more: bool) -> list[set[int]]:
        named = [v for c in words for v in cond_values(c)] if more else [name]
        return [m for v in named for m in meanings(v, self.book)]

    def _differ(self, means: list[set[int]]) -> bool:
        return len({frozenset(m & self.here) for m in means if m & self.here}) > 1

    def _found(self, plan: Plan) -> set[int]:
        return {r["id"] for r in query_run.run(plan, self.book).rows}

    def _no_number(self, part: str) -> bool:
        """"The last ones": how many was not said."""
        return bool(re.search(r"\b(?:ones|notes|entries|stuff)$", part, re.I)) and count_in(part) is None

    def _from_an_end(self, part: str) -> tuple[set[int], str] | None:
        """"The last", "the last 3", "the two newest": of the set itself, not of the notebook."""
        said = re.sub(r"\b(?:ones?|entry|entries)$", "", part, flags=re.I).strip()
        if not re.fullmatch(r"(?:the |my )?(?:very )?(?:\S+ )?(?:first|last|oldest|newest|latest|most recent|longest|shortest)(?: \S+)?(?: notes?)?", said, re.I) or self._no_number(part):
            return None
        count = count_in(said)
        said = re.sub(r"\bvery ", "", re.sub(r" notes?$", "", said, flags=re.I), flags=re.I)
        plan = self.planned(f"{said if said.lower().startswith('the') else 'the ' + said} {'note' if count in (None, 1) else 'notes'}", self.book)
        return self._first_of(plan, part) if plan is not None and plan.limit and not plan.conds and plan.limit == (count or 1) else None

    def _first_of(self, plan: Plan, part: str) -> tuple[set[int], str]:
        inside = [r for r in query_run.run(replace(plan, limit=None), self.book).rows if r["id"] in self.here][: plan.limit]
        ids = {r["id"] for r in inside}
        name = re.sub(r"^(?:the |my )", "", part, flags=re.I)
        return ids, f"the {name} ({listed(_titles(ids, self.rows))})" if 0 < len(ids) <= 3 else f"the {name}"


def _parts(but: str) -> list[str]:
    """What is left out, part by part; "and" inside quotes or "between ... and" joins no parts."""
    held: list[str] = []

    def hide(found: re.Match) -> str:
        held.append(found[0])
        return f"\x01{len(held) - 1}\x01"

    split = _AND.split(_BETWEEN.sub("\\1\0", _QUOTED.sub(hide, but)))
    return [re.sub("\x01(\\d+)\x01", lambda m: held[int(m[1])], p.replace("\0", " and ")) for p in split if p and p.strip()]


def not_one(name: str) -> str:
    return f"“{name}” is a tag, a category or a word in some titles, and they are not the same notes, so nothing is planned. Say which, like “tagged {name}”."


def cond_values(cond: Cond) -> list[str]:
    return [str(v) for v in cond.value] if isinstance(cond.value, (tuple, list, set)) else [str(cond.value)]
