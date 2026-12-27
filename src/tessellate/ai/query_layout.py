"""How the rows asked for are put: the order said as an end to start from ("oldest first", "from most words to fewest"),
a run of them ("skip the first 2 and show the next 3", "show me 12 notes"), and a table with the columns named (L-chat-7400).

`query_read` calls `read` before it looks for conditions, so the words of the order are not taken for one."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Protocol

from tessellate.ai import recognise_windows
from tessellate.core import text_memo


class _Reading(Protocol):
    """What is used here of `query_read._Reading`, said and not imported: that module imports this one."""

    kind: Any
    fields: dict[str, Any]
    words: Any
    plan: Any

    def _called(self, *types: str) -> dict[str, Any]: ...

    def _due(self) -> str: ...

    def add(self, key: str, op: str, value: object = None, said: str = "") -> None: ...

    def _sorted(self, key: str, down: bool, limit: int | None = 1) -> bool: ...

_NUM = rf"(?:\d{{1,4}}|{recognise_windows.NUMBER_WORD_PATTERN}|(?:a )?dozen)"
_NEW, _OLD = "newest|latest|most recent", "oldest|earliest"
_MUCH, _LITTLE = "most|highest|biggest|largest|longest", "fewest|least|lowest|smallest|shortest"
_VERB = r"(?:(?:and )?(?:sort(?:ed)?|order(?:ed)?|ranked?|arranged?|listed)(?: them)? )?"

_TABLE = re.compile(r"\btabulate\b|\b(?:(?:and )?(?:show|put|draw|lay|give) (?:it|them|me|that) )?(?:as|in|into) (?:a |an )?(?:table|grid|spreadsheet)(?: form(?:at)?| view)?\b"
                    r"|(?:(?:make|draw|build|create|give|show|list)(?: me)? )?\b(?:a |the )?(?:table|grid) (?:of|with|showing)\b")
#: "with their status", "with when I made them", ": name, due date, status": what each row shows, where a table is asked for.
_LEAD = r"(?:(?:with|showing|including|having) (?:the |their |its |a |an )?|, |: |\| )(?:columns? (?:for |of )?)?"
_WHEN = {r"(?:when|the (?:date|day)|date|day) i (?:did|finished|completed|ticked) (?:them|it|each)(?: off)?": "done_at",
         r"(?:when|the (?:date|day)|date|day) i (?:made|added|created|set|wrote) (?:them|it|each)": "created_at",
         r"due dates?": "due_at"}

_NEWEST_FIRST = re.compile(rf"\b{_VERB}(?:from |the )*(?:{_NEW})(?: ones?)? (?:first|to (?:the )?(?:{_OLD}))\b|\b{_VERB}(?:in )?(?:reverse (?:(?:chronological|date) )?order|descending(?: order)?)\b")
_OLDEST_FIRST = re.compile(rf"\b{_VERB}(?:from |the )*(?:{_OLD})(?: ones?)? (?:first|to (?:the )?(?:{_NEW}))\b|\b{_VERB}(?:in )?(?:chronological(?:ly)?(?: order)?|(?:date )?order|ascending(?: order)?)(?=\W*$)")
_EDITED = re.compile(rf"\b{_VERB}(?:by )?(?:most )?recently (?:edited|changed|updated)(?: first)?(?=\W*$)")
#: "Sort my documents by words": the asking itself.
_PUT = re.compile(r"^\W*(?:(?:can|could) you )?(?:sort|order|rank|arrange)\b")
_SKIP = re.compile(rf"\b(?:skip(?:ping)?|leave out|leaving out|ignore|ignoring|after) the (?:first|top|newest|latest) (?P<n>{_NUM})(?: (?:ones?|notes?))?\b")
_RUN = re.compile(rf"\b(?:(?:and|then) )*(?:show|give|list)(?: me)? (?:the )?(?:next )?(?P<n>{_NUM})\b(?! (?:newest|latest|oldest|earliest|most|longest|biggest|days?|weeks?|months?))")


#: "My twelve most recent notes", "the last 12 I wrote".
_SO_MANY = re.compile(rf"\b(?:(?:{_NUM}) (?:most recent|newest|latest|oldest)|(?:last|latest|newest|first) (?:{_NUM})) (?!days?|weeks?|months?|years?|hours?)\w", re.I)
_FINISH = "finish|complete|tick off|achieve|reach"
_FINISHED = "finished|completed|ticked off|achieved|reached|done"
_EDITS = "edited|changed|updated"


@text_memo.lru(maxsize=4096)
def kept(text: str) -> re.Pattern[str]:
    """A pattern made of what one kind is called, made once: `re` keeps 512 for the whole app, and with eighteen kinds read
    for each question they pushed each other out (40 ms of an answer went on making them again)."""
    return re.compile(text)


def _count(said: str) -> int:
    return 12 if said.endswith("dozen") else int(said) if said.isdigit() else int(recognise_windows.count_of(said) or 1)


def read(one: _Reading) -> None:
    """The order, the run of rows and the table, taken out of the question's words and put in its plan."""
    one.words.text = re.sub(r"\b(?:a )?dozen(?= \w)", "12", one.words.text)
    _by_what_was_done(one)
    if one.words.take(_TABLE):
        one.plan = replace(one.plan, table=_columns(one) or ("",))
    elif re.search(r"\bwith (?:their|its)\b", one.words.text):
        one.plan = replace(one.plan, beside=_columns(one))
    _run_of_them(one)
    if not (_by_a_measure(one) or _by_a_field(one)):
        _by_a_day(one)


def counted_sentence(question: str) -> str:
    """The one sentence that asks for so many of a thing, or all of it: "What have I been writing lately? Show me my twelve
    most recent notes" is twelve, and not the eight "lately" holds (L-general-720)."""
    asks = [one for one in re.split(r"(?<=[.?!]) ", question or "") if _SO_MANY.search(one)]
    return asks[0] if len(asks) == 1 else question


def _by_what_was_done(one: _Reading) -> None:
    """ "The last board I edited", "which reminders did I finish", "my next two reminders": the day each is of."""
    words = one.words
    if one.kind.key in ("reminder", "goal"):
        words.text = re.sub(rf"\b(?:did|have|do) i (?P<last>last )?(?:{_FINISH})\b", lambda m: f"{m['last'] or ''}i finished", words.text)
        words.text = re.sub(r"\b(?:comes?|coming|is) (?:up )?next\b", "next", words.text)
    nouns = "|".join(sorted(map(re.escape, one.kind.called), key=len, reverse=True))
    if _done_last(one):
        return
    verbs = "|".join(verb for key, verb in (("updated_at", _EDITS), ("done_at", _FINISHED)) if key in one.fields)
    if not verbs:
        return
    last = kept(rf"\b(?:the |my )*(?:last|latest|most recent(?:ly)?) (?:(?P<n>{_NUM}) )?(?:(?:i )?(?P<v>{verbs}) (?:an? |my )?(?P<k>{nouns})|(?P<k2>{nouns}) (?:that )?(?:i |i have |was |to be )?(?:last )?(?P<v2>{verbs}))\b|\b(?:the |my )?(?P<k3>{nouns}) (?:that )?i (?:last|most recently) (?P<v3>{verbs})\b")
    if found := last.search(words.text):
        _the_last_done(one, found)
    elif one._due() and (ahead := words.take(rf"(?:the |my )?next (?P<n>{_NUM})(?= (?:{nouns})\b)")):  # noqa: SLF001
        one.add(one._due(), "ahead", None, "still to come")  # noqa: SLF001
        one.plan = replace(one.plan, sort=one._due(), down=False, limit=_count(ahead["n"]))  # noqa: SLF001


def _done_last(one: _Reading) -> bool:
    """ "Which document did I edit last", "which goal did I finish first": one, by the day of that."""
    for key, verb in (("updated_at", _EDITS), ("done_at", _FINISHED)):
        if key in one.fields and (found := one.words.take(rf"i (?:{verb}) (?P<end>last|first|most recently|latest)(?=\W*$)")):
            return one._sorted(key, found["end"] != "first")  # noqa: SLF001
    return False


def _the_last_done(one: _Reading, found: re.Match[str]) -> None:
    words = one.words
    verb, noun = found["v"] or found["v2"] or found["v3"], found["k"] or found["k2"] or found["k3"]
    done = not re.fullmatch(_EDITS, verb)
    words.taken.append(found[0])
    words.text = f"{words.text[:found.start()]} | {'finished ' if done else ''}{noun} | {words.text[found.end():]}"
    every = None if noun == one.kind.many else 1
    one._sorted("done_at" if done else "updated_at", True, _count(found["n"]) if found["n"] else every)  # noqa: SLF001


def _columns(one: _Reading) -> tuple[str, ...]:
    called = {"name": "title", "title": "title", one.kind.one: "title", **{name: field.key for name, field in one._called().items()}}  # noqa: SLF001
    name = "|".join(sorted((*_WHEN, *map(re.escape, called)), key=len, reverse=True))
    found = one.words.take(kept(rf"{_LEAD}(?P<what>(?:{name})(?:(?: ,|,)?(?: and)?(?: with)?(?: the| their)? (?:{name}))*)(?: columns?)?(?=\W*$|\W+(?:{_NEW}|{_OLD}|sorted|ordered)\b)"))
    if not found:
        return ()
    said = [m.group(0) for m in kept(rf"\b(?:{name})\b").finditer(found["what"])]
    return tuple(dict.fromkeys(_key(one, word, called) for word in said))


def _key(one: _Reading, word: str, called: dict[str, str]) -> str:
    worked = next((key for said, key in _WHEN.items() if re.fullmatch(said, word)), "")
    if worked in one.fields:
        return worked
    #: "With the date" of a thing that is done is the day it was done, and of a reminder the day it is due.
    key = called.get(word, "")
    return "updated_at" if key == "edited_at" and "updated_at" in one.fields else key


def _run_of_them(one: _Reading) -> None:
    skipped = one.words.take(_SKIP)
    shown = one.words.take(_RUN) if skipped or one.kind.key == "note" else None
    if shown or skipped:
        one.plan = replace(one.plan, sort="created_at", down=True, skip=_count(skipped["n"]) if skipped else 0, limit=_count(shown["n"]) if shown else None)


def _by_a_measure(one: _Reading) -> bool:
    """ "By number of words, highest to lowest", "from most words to fewest", "my smallest boards first"."""
    measures = one._called("number", "bytes", "ms", "names")  # noqa: SLF001
    what = "|".join(sorted(map(re.escape, measures), key=len, reverse=True)) or "(?!)"
    by = rf"(?:(?:in|by|on) (?:the )?(?:(?:number|amount) of )?(?P<{{}}>{what})(?: ,)? ?)"
    if one.kind.size == "notes" and one.words.take(r"by (?:(?:the )?number of )?notes"):
        return one._sorted("notes", True, None)  # noqa: SLF001
    ways = rf"(?:from )?(?:the )?(?P<hi>{_MUCH})(?: (?P<c>{what}))? (?:first|to (?:the )?(?:{_LITTLE}))|(?:from )?(?:the )?(?P<lo>{_LITTLE})(?: (?P<d>{what}))? (?:first|to (?:the )?(?:{_MUCH}))"
    found = one.words.take(kept(rf"\b{_VERB}{by.format('a')}?(?:{ways})\b"))
    if found:
        one.words.take(_PUT)
        key = next((measures[w].key for w in (found["a"], found["c"], found["d"]) if w), one.kind.size)
        return bool(key) and one._sorted(key, bool(found["hi"]), None)  # noqa: SLF001
    end = one.words.take(kept(rf"\b(?:(?P<hi>{_MUCH})|(?P<lo>{_LITTLE}))(?= (?:\w+ )?(?:{re.escape(one.kind.many)}) first\W*$)"))
    if end and one.kind.size:
        one.words.take(r"first(?=\W*$)")
        return one._sorted(one.kind.size, bool(end["hi"]), None)  # noqa: SLF001
    plain = kept(rf"\b{by.format('b')}\W*$").search(one.words.text) and one.words.take(_PUT)
    if plain and (sorted_by := one.words.take(kept(rf"\b{by.format('b')}(?=\W*$)"))):
        return one._sorted(measures[sorted_by["b"]].key, True, None)  # noqa: SLF001
    return False


#: "Date edited", "last edited", "edited date", "when I edited them": each is the day it was edited.
_A_DATE = "(?:(?:the )?(?:last |date |day |when i (?:last )?)?(?P<{}>{})(?: date| them| it)?)"
#: Words a date answers to that say too little after "by": "by date" is the day it was made (`query_read._in_order`).
_LOOSE = {"date", "when", "time", "age", "due", "long", "end", "read"}


def _sorts(one: _Reading) -> dict[str, str]:
    """Every word this kind can be put in order by, and the field it names."""
    dates = {name: "updated_at" if f.key == "edited_at" and "updated_at" in one.fields else f.key for name, f in one._called("date").items()}  # noqa: SLF001
    dates.update({"set": "created_at", "due": one._due()} if one._due() else {})  # noqa: SLF001
    sizes = {name: f.key for name, f in one._called("number", "bytes", "ms").items()}  # noqa: SLF001
    if one.kind.size:
        sizes.update({name: one.kind.size for name in ("size", "length", *one.fields[one.kind.size].called) if name not in sizes})
    return {name: key for name, key in {**sizes, **dates}.items() if name not in _LOOSE or name == "due" and key == one._due()}  # noqa: SLF001


def _by_a_field(one: _Reading) -> bool:
    """ "List my goals by target date", "documents sorted by last edited", "boards by items": any verb or none."""
    if re.search(r"\b(?:how many|number of|count|total|average|top)\b", one.words.text):
        return False
    known = _sorts(one)
    names = "|".join(sorted(map(re.escape, known), key=len, reverse=True)) or "(?!)"
    turn = rf"(?: ,)? ?(?:(?P<up>(?:{_OLD}|soonest|earliest|{_LITTLE}) first|ascending)|(?P<down>(?:{_NEW}|{_MUCH}) first|descending))?"
    found = one.words.take(kept(rf"\b{_VERB}by {_A_DATE.format('what', names)}{turn}(?=\W*$)"))
    if not found:
        return False
    one.words.take(_PUT)
    key = known[found["what"]]
    #: What is still to come is read soonest first, and anything else newest or most first.
    return one._sorted(key, not found["up"] if found["up"] or found["down"] else key != one._due(), None)  # noqa: SLF001


def _by_a_day(one: _Reading) -> None:
    if "updated_at" in one.fields and one.words.take(_EDITED):
        one.words.take(_PUT)
        one._sorted("updated_at", True, None)  # noqa: SLF001
    elif one.words.take(_NEWEST_FIRST):
        one._sorted(one._due() if one._due() and "due_at" in one.plan.table else one.kind.when, True, None)  # noqa: SLF001
    elif one.words.take(_OLDEST_FIRST):
        one._sorted(one.kind.when, False, None)  # noqa: SLF001
