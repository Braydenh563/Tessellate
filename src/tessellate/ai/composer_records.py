"""Every question over records, read as a query (L-chat-627 and L-chat-631, the owner 2026-12-13:
"like an sql database where I can ask for details in whatever wording and exact specifications";
"from any table, in any order, sort, join, like %, and more. search by meaning as well").

The reader knows no record kind. A kind plugs in as a `Source`; `parse` turns the wording into a
plain `Query` over one source; `composer_query.run` answers it as structured rows (`Result`) plus a
short sentence. Dates are read by `recognise_windows` only (tests/test_one_reader.py).

Interface for a record source (money, runs and reminders lanes plug in here):

    Source(
        name="notes", noun=("note", "notes"),
        names=re.compile(r"\\bnotes?\\b"),        # words that pick this table; never part of a subject
        columns={"date": Column("Date", ("date", "when"), "date"),
                 "title": Column("Title", ("title", "name"), "text"),
                 "words": Column("Words", ("words", "length"), "number"),
                 "tags": Column("Tags", ("tags",), "list")},
        default=("date", "title"),               # a table's columns when none are named
        label="title",                           # the column a list line names
        link="title",                            # the column shown as the link to the note (`_link`)
        when="date",                             # the date column periods, first and last, oldest first read
        measure="words",                         # the number column "biggest", "total", "over 300" read
        text=("title", "body"),                  # columns "about X", "containing X" match (and meaning)
        flags={"open": re.compile(r"\\bopen\\b")},   # only-filters: a row passes when row[flag] is true
        rows=lambda fetch, today: [...],         # list[dict]: one dict per record, keyed by column
        say=None,                                # optional: (query, fetch, today) -> str | None, the kind's own words
        leaves=None)                             # optional: (query) -> bool, the queries the kind's own readers answer

A row is a dict keyed by column: `date` values are `datetime.date`, `number` int or float, `list` a
list of str, `text` and `word` str. Two keys are reserved: `_note` (the note id the record came from,
for joins and meaning) and `_link` (the markdown link to it, `[**name**](#/notes/id)`). A row's `_unit`
("$", "£") is said before its number cells, which then need no header after them (money, L-chat-628).

`Fetch` carries the session's data as lazy callables (`notes`, `reminders`, `goals`, `documents`,
`links`, `boards`, `stats`, `runs`, `meaning`); a source reads only what it needs. `meaning(text)` returns
the ids of notes near the text by meaning (the app's own meaning search), or None without one.

The query object (`Query`): `table`, `subject` (matched as words and by meaning), `where`
(`Where(column, op, value)`, op one of = != like starts ends > < >= <=), `start`/`end`/`period`,
`order` ("oldest" or "newest", on the source's `when`), `sort` and `direction` (any column, "asc" or
"desc"), `limit`, `offset`, `pick` ("first" or "last"), `count`, `agg` ("sum", "avg", "min", "max"
on `measure` or a named column), `group` (a column, or "month", "year", "day"), `join` (other
sources sharing `_note`), `only` (flags), `source` ("meeting"), `shape` ("list" or "table"),
`columns` (as named, in the order said).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from tessellate.ai import recognise_windows
from tessellate.ai.note_recency import NUMBER_WORDS, order_first

#: The column words every record kind shares; a kind adds its own.
COLUMNS: dict[str, tuple[str, ...]] = {
    "date": ("date", "dates", "day", "days", "when"),
    "subject": ("subject", "subjects", "topic", "topics", "what about", "about what", "thing"),
    "replaced": ("replaced", "what it replaced", "previous", "before", "old choice", "instead of", "was"),
    "note": ("note", "notes", "source", "sources", "link", "links"),
}

_OLDEST = re.compile(r"\b(?:oldest|earliest)(?: ones?)? (?:first|to (?:the )?(?:newest|latest))\b|\bchronological(?:ly)?\b|\bin (?:date )?order\b|\bfrom the (?:start|beginning)\b|\bascending\b", re.I)
_NEWEST = re.compile(r"\b(?:newest|latest|most recent)(?: ones?)? (?:first|to (?:the )?(?:oldest|earliest))\b|\breverse (?:chronological|date) order\b|\bdescending\b", re.I)
_FIRST = re.compile(r"\b(?:first|earliest|original|initial|very first|oldest)\b", re.I)
_LAST = re.compile(r"\b(?:last|latest|most recent|newest|current)\b", re.I)
_COUNT = re.compile(r"\bhow (?:many|often)\b|\bnumber of\b|\bcount\b|\bhow much did i\b", re.I)
_CHANGES = re.compile(r"\bchang(?:e|ed|ing) (?:my|our) (?:mind|minds|decision|decisions)\b|\bchanges? of mind\b|\bu-?turns?\b|\bswitch(?:ed)? back\b|\bflip-?flop\w*\b", re.I)
_REVERSED = re.compile(r"\b(?:revers(?:e|ed|al|als)|overturn(?:ed)?|undo|undid|went back on|go back on|gone back on|backtrack(?:ed)?(?: on)?|walk(?:ed)? back)\b", re.I)
#: Meetings as a source: plural, or "only"; "in the project sync" names one note, not every meeting.
_MEETING = re.compile(r"\b(?:meetings|syncs|stand-?ups|1:1s|one-on-ones)\b|\b(?:meeting|sync|stand-?up)s? only\b|\bonly (?:from |in )?(?:a )?(?:meeting|sync)\b", re.I)
_TABLE = re.compile(r"\btable\b|\btabulate\b|\bcolumns?\b|\bspreadsheet\b|\bgrid\b", re.I)
_LIST = re.compile(r"\b(?:list|all|every|each|show|history|log|timeline)\b", re.I)
#: Where a subject starts, and the words after it that are the query's, not the subject's.
_ABOUT = re.compile(r"\b(?:about|regarding|concerning|on|for|over)\s+(?P<s>.+)$", re.I)
_TAIL = re.compile(
    r"\s*(?:,|\bas a\b|\bas an?\b|\bin a\b|\binto a\b|\bwith\b|\bsorted\b|\bordered\b|\boldest\b|\bnewest\b|\blatest\b|\bearliest\b|"
    r"\bfrom\b|\bonly\b|\bplease\b|\bin (?:my |the )?notes\b|\bso far\b|\bever\b|\bin order\b|\bchronological\w*\b|\bdid i\b|\bhave i\b|\bi (?:made|took|have|wrote)\b|"
    r"\bby\b|\bper\b|\bgrouped\b|\btagged\b|\bcontaining\b|\bthat (?:mention|contain|say)\w*\b|\blimit\b|\bskip\w*\b|\bbiggest\b|\blongest\b|\bshortest\b).*$", re.I)
_FILLER = re.compile(r"^(?:my|our)\s+", re.I)
#: "the database decision": a subject named before the kind's noun (L-chat-635), never an order word.
_NAMED = re.compile(r"\b(?P<s>the (?!(?:first|last|latest|newest|oldest|earliest|most|only|same|final|next|previous|other)\b)[a-z][\w' -]{1,30}?) (?:decision|choice)\b", re.I)

_NUMBER_WORDS = NUMBER_WORDS | {"a dozen": 12, "dozen": 12, "a couple of": 2, "a couple": 2, "a few": 3}
_NUM = r"\d{1,4}|" + "|".join(sorted(map(re.escape, _NUMBER_WORDS), key=len, reverse=True))
#: "the last 12", "my 5 newest", "top 3", "first ten": a limit, with its end of the order.
#: "In the next 3 days", "the last two weeks": a window, never a limit of 3 (tests/test_fact_check_1027.py).
_LIMIT = re.compile(rf"\b(?P<end>next|last|latest|newest|most recent|recent|first|oldest|earliest|top|bottom|biggest|largest|longest|smallest|shortest)\s+(?P<n>{_NUM})\b"
                    + recognise_windows.NOT_A_SPAN +
                    rf"|\b(?P<n2>{_NUM})\s+(?P<end2>most recent|newest|latest|recent|oldest|earliest|biggest|largest|longest|shortest|smallest)\b"
                    rf"|\blimit(?: to| it to)?\s+(?P<n3>{_NUM})\b|\b(?:show|list|give) me\s+(?P<n4>{_NUM})\b(?!\s+(?:of|in)\b)", re.I)
_OFFSET = re.compile(rf"\b(?:skip(?:ping)?|after|ignoring|leave out|leaving out) the (?:first|top) (?P<n>{_NUM})\b|\boffset (?P<n2>{_NUM})\b", re.I)
#: "most" is the high end of a measure, never the "most" of "most recent" (the twelve most recent notes are the newest, not the longest).
_HIGH = re.compile(r"\b(?:biggest|largest|longest|highest|most(?! recent)|maximum|max|top|heaviest|greatest)\b", re.I)
_LOW = re.compile(r"\b(?:smallest|shortest|lowest|least|minimum|min|fewest|bottom|lightest)\b", re.I)
_SUM = re.compile(r"\b(?:in total|total(?:led)?|sum(?! up)(?: of)?|altogether|combined)\b", re.I)  # "sum up" is a summary
_AVG = re.compile(r"\b(?:average|mean|on average|typical)\b", re.I)
#: How a sort is said as a range ("from highest to lowest", "most to fewest"): the first end leads (L-chat-708).
_RANGE = r"(?:from\s+)?(?:(?:the\s+)?(?:high|most|big|large|long)\w*\s+(?:\w+\s+)?to\s+(?:the\s+)?(?:low|least|fewest|small|short)\w*|(?:the\s+)?(?:low|least|fewest|small|short)\w*\s+(?:\w+\s+)?to\s+(?:the\s+)?(?:high|most|big|large|long)\w*)"
_SORT = re.compile(r"\b(?:(?:sort(?:ed)?|order(?:ed)?|rank(?:ed)?|arrange[d]?|list)\s+(?:them\s+)?(?:(?:my|the|all|all my|all the)\s+)?(?:[a-z]+\s+)?(?:by|on|in))\s+(?:the\s+)?(?:number of\s+)?(?P<c>[\w ]{2,30}?)(?:[\s,]+(?P<d>asc\w*|desc\w*|a to z|z to a|low(?:est)? first|high(?:est)? first|small(?:est)? first|big(?:gest)? first|" + _RANGE + r"))?(?=$|[,.?]|\s+(?:and|as|with|in|from|then)\b)", re.I)
#: "my documents from most words to fewest": a sort said as a range with its measure inside and no verb (L-chat-1604).
_FROM_RANGE = re.compile(r"\bfrom\s+(?:the\s+)?(?P<a>most|highest|biggest|largest|longest|fewest|least|lowest|smallest|shortest)\s+(?P<c>[a-z]+)\s+to\s+(?:the\s+)?(?:most|highest|biggest|largest|longest|fewest|least|lowest|smallest|shortest)\b", re.I)
_GROUP = re.compile(r"\b(?:group(?:ed)? by|by|per|for each|for every|each|every|broken down by|split by)\s+(?P<g>month|year|day|week|[\w ]{2,20}?)(?=$|[,.?]|\s+(?:and|as|with|in|from|then|sorted|oldest|newest)\b)", re.I)
_JOIN = re.compile(r"\b(?:with|and|plus|including|alongside) (?:their|its|the|each one's|each note's) (?P<j>[\w ,]+?)(?=$|[.?]|\s+(?:as|sorted|in|from|oldest|newest)\b)", re.I)
_LIKE = re.compile(r"\b(?P<how>containing|contain|contains|that (?:mention|mentions|contain|contains|say|says|include|includes)|mentioning|with the (?:word|words|phrase)|matching|(?<!'d )(?<!’d )(?<!would )(?<!\bi )like(?! to\b)|starting with|that start with|beginning with|ending with|that end with)\s+"
                   r"(?:the (?:word|words|phrase) )?(?P<q>\"[^\"]+\"|'[^']+'|[\w%.+-]+(?: [\w%.+-]+){0,3}?)(?=$|[,.?]|\s+(?:as|sorted|in|from|oldest|newest|with|and|by|say|says|said)\b)", re.I)
_CMP = re.compile(rf"\b(?P<op>more than|longer than|farther than|further than|bigger than|larger than|over|above|greater than|at least|less than|shorter than|smaller than|under|below|fewer than|at most|exactly)\s+[$£€]?(?P<v>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?|\d+(?:\.\d+)?|{_NUM})\s*(?P<c>[a-z]+)?", re.I)
_TAGGED = re.compile(r"\b(?:tagged|with the tag|labelled|labeled)\s+#?(?P<t>[\w-]+)", re.I)
_FILED = re.compile(r"\b(?:in|filed (?:under|in)|from) (?:the )?(?:category|folder) (?P<c>[\w &-]{2,30}?)(?=$|[,.?]|\s+(?:as|sorted|oldest|newest|with|and|by)\b)"
                    r"|\b(?:in|filed under) (?!(?:each|every|all|any|which|what|this|that|a|the)\b)(?P<c2>[\w&-]+) (?:category|folder)\b", re.I)
_MEANING = re.compile(r"\bby meaning\b|\bsimilar to\b|\brelated to\b|\blike (?:the one|ones) about\b", re.I)


@dataclass(frozen=True)
class Column:
    header: str
    words: tuple[str, ...] = ()
    type: str = "text"  # text, word, date, number or list
    #: Said after a figure in a filter ("runs over 10 km", not "with over 10 km"); "" says the header ("with over 300 words").
    unit: str = ""


@dataclass(frozen=True)
class Where:
    column: str  # "" for the source's text columns
    op: str  # = != like starts ends > < >= <=
    value: object


@dataclass(frozen=True)
class Fetch:
    notes: Callable[[], list[dict]] = list
    reminders: Callable[[], list[dict]] = list
    goals: Callable[[], list[dict]] = list
    documents: Callable[[], list[dict]] = list
    links: Callable[[], list[dict]] = list
    boards: Callable[[], list[dict]] = list
    stats: Callable[[], dict] = dict
    #: Runs as rows, read outside the composer (`run_query.rows`, L-chat-629).
    runs: Callable[[], list[dict]] = list
    meaning: Callable[[str], list[int] | None] = lambda _text: None


@dataclass(frozen=True)
class Source:
    name: str
    noun: tuple[str, str]
    names: re.Pattern[str]
    columns: dict[str, Column]
    rows: Callable[[Fetch, date], list[dict]]
    default: tuple[str, ...] = ()
    label: str = ""
    #: The number column a list is ranked by, most first, when no order is asked (tags: by notes).
    rank: str = ""
    #: The column whose cell is the link to the record's note (`_link`); a list line ends with it when not shown.
    link: str = ""
    when: str = "date"
    measure: str = ""
    text: tuple[str, ...] = ()
    #: Where a question of this kind says its subject (group "s") before the verb: "which database did we choose".
    leading: re.Pattern[str] | None = None
    flags: dict[str, re.Pattern[str]] = field(default_factory=dict)
    say: Callable[..., str | None] | None = None
    #: Optional: (query) -> True for the queries the kind's own readers answer, not the engine ("total spending" is
    #: `composer_money`'s sum over the notes' sentences, L-chat-628).
    leaves: Callable[[Query], bool] | None = None
    #: The engine answers a plain listing, count or period too ("my boards", "how many mind maps do I have"): a kind with
    #: no `say` and no older reader of its own that says it better (boards, L-chat-636).
    plain: bool = False
    #: The nouns a flag says instead of `noun` ("mind maps" for the boards flagged `map`).
    flag_nouns: dict[str, tuple[str, str]] = field(default_factory=dict)

    def words(self) -> dict[str, tuple[str, ...]]:
        return {k: (k, *c.words) for k, c in self.columns.items()}


@dataclass(frozen=True)
class Query:
    subject: str = ""
    start: date | None = None
    end: date | None = None
    #: The period as asked ("in December", "this month"), for the answer's lead.
    period: str = ""
    order: str = ""  # "oldest", "newest" or "" (the kind's default)
    pick: str = ""  # "first", "last" or ""
    count: bool = False
    #: "" for every record, "changes" for those that replaced an earlier one, "reversed" for those later replaced; a source's flag name.
    only: str = ""
    source: str = ""  # "meeting" or ""
    shape: str = "list"  # "list" or "table"
    columns: tuple[str, ...] = ()
    listed: bool = False
    table: str = ""
    where: tuple[Where, ...] = ()
    meaning: bool = False
    sort: str = ""
    direction: str = ""  # "asc" or "desc"
    limit: int | None = None
    offset: int = 0
    agg: str = ""  # "sum", "avg", "min", "max"
    group: str = ""
    join: tuple[str, ...] = ()
    #: The wording the query was read from, for a source's own `say` (reminders read "next" and "made first").
    text: str = ""

    @property
    def structured(self) -> bool:
        """Whether the wording asks for more than one plain answer: a list, a count, an order, a period."""
        return bool(self.listed or self.count or self.pick or self.only or self.source or self.order or self.period or self.shape != "list")

    @property
    def exacting(self) -> bool:
        """Whether the wording asks what only a query answers: a number of rows, a sort, a group, a sum, a filter, columns."""
        return bool(self.limit or self.offset or self.sort or self.group or self.agg or self.where or self.join or self.shape == "table"
                    or self.order or self.columns)


def number(said: str) -> int | None:
    said = said.lower().strip()
    return int(said) if said.isdigit() else _NUMBER_WORDS.get(said)


def _period(text: str, today: date) -> tuple[date | None, date | None, str, str]:
    """The first time phrase that names a past span, and the text without it."""
    for start, end, phrase in recognise_windows.find(text):
        found = recognise_windows.span(phrase, today, "past")
        if found:
            return found[0], min(found[1], today), phrase, (text[:start] + " " + text[end:])
    return None, None, "", text


def _order(text: str) -> str:
    return "oldest" if _OLDEST.search(text) else "newest" if _NEWEST.search(text) else ""


def _pick(text: str, order: str) -> str:
    if order:
        return ""
    return "first" if _FIRST.search(text) else "last" if _LAST.search(text) else ""


def _named(said: str, words: dict[str, tuple[str, ...]]) -> str:
    """The column a phrase names ("due date" -> "due"), or ""."""
    said = said.lower().strip()
    for name, names in words.items():
        if said in names or said.rstrip("s") in names:
            return name
    return next((name for name, names in words.items() if any(re.search(rf"\b{re.escape(w)}\b", said) for w in names)), "")


def columns(text: str, words: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    """The columns named after "table" or "with", in the order they were said."""
    cut = re.search(r"\b(?:table|columns?|spreadsheet|grid|with|showing|including)\b(?P<rest>.*)$", text, re.I)
    rest = cut.group("rest") if cut else ""
    found: list[tuple[int, str]] = []
    for name, said in {**COLUMNS, **words}.items():
        at = [m.start() for w in said for m in re.finditer(rf"\b{re.escape(w)}\b", rest, re.I)]
        if at:
            found.append((min(at), name))
    return tuple(name for _at, name in sorted(found))


def subject(text: str, kind: re.Pattern[str]) -> str:
    """The thing asked about: the words after "about" (or "on", "for"), up to the query's own words."""
    found = _ABOUT.search(kind.sub(" ", text)) or _NAMED.search(text)
    if not found:
        return ""
    said = _TAIL.sub("", found.group("s")).strip(" ?.!")
    said = _FILLER.sub("", said).strip()
    return "" if not said or _MEETING.fullmatch(said) else said


def read(question: str, today: date, *, kind: re.Pattern[str], words: dict[str, tuple[str, ...]] | None = None) -> Query:
    """`question` as a query over records whose kind `kind` names (its words are never the subject)."""
    text = " ".join((question or "").split())
    start, end, period, rest = _period(text, today)
    order = _order(rest)
    table = bool(_TABLE.search(rest))
    only = "changes" if _CHANGES.search(rest) else "reversed" if _REVERSED.search(rest) else ""
    return Query(
        subject=subject(rest, kind), start=start, end=end, period=period, order=order, pick=_pick(rest, order),
        count=bool(_COUNT.search(_SORT.sub(" ", rest))), only=only, source="meeting" if _MEETING.search(rest) else "",
        shape="table" if table else "list", columns=columns(rest, words or {}) if table else (), listed=bool(_LIST.search(rest)),
    )


# The general reader: one source, every clause.

def table_of(text: str, sources: list[Source]) -> tuple[Source | None, list[Source]]:
    """The source the question is over (the first named) and the others it names (joins)."""
    named = sorted((m.start(), s.name, s) for s in sources for m in [s.names.search(text)] if m)
    if not named:
        return None, []
    return named[0][2], [s for _at, _n, s in named[1:]]


def _limit(text: str) -> tuple[int | None, str]:
    found = _LIMIT.search(_OFFSET.sub(" ", text))
    if not found:
        return None, ""
    n = number(next(g for g in found.group("n", "n2", "n3", "n4") if g))
    end = (found.group("end") or found.group("end2") or "").lower()
    return n, "" if end == "next" else end


def _offset(text: str) -> int:
    found = _OFFSET.search(text)
    return (number(found.group("n") or found.group("n2")) or 0) if found else 0


def _sort(text: str, src: Source) -> tuple[str, str]:
    found = _SORT.search(text)
    if found:
        col = _named(found.group("c"), src.words())
        said = (found.group("d") or "").lower()
        #: A range leads with the end it starts at ("from highest to lowest" is descending).
        way = "desc" if said.startswith(("desc", "z to", "high", "big")) or _HIGH.match(said.removeprefix("from ").removeprefix("the ")) else "asc" if said else ""
        if col:
            #: A sort with no direction reads a name or a date from the start (a-z, oldest first, as "list my notes by date" does
            #: in `composer_lists`) and a count from the top; the widening of `_SORT` (L-chat-708) had sent "sort my notes by date" here, newest first.
            return col, way or ("asc" if src.columns[col].type in ("text", "word", "date") else "desc")
    if found := _FROM_RANGE.search(text):
        col = _named(found.group("c"), src.words())
        if col:
            return col, "desc" if _HIGH.match(found.group("a")) else "asc"
    return "", ""


def _extreme(text: str, src: Source, end: str) -> tuple[str, str]:
    """ "biggest", "longest first", "top 5": the measure, high or low first."""
    if not src.measure:
        return "", ""
    if (end and _HIGH.search(end)) or (not end and _HIGH.search(text) and not _COUNT.search(text)):
        return src.measure, "desc"
    if (end and _LOW.search(end)) or (not end and _LOW.search(text)):
        return src.measure, "asc"
    return "", ""


def _group(text: str, src: Source) -> str:
    for found in _GROUP.finditer(_SORT.sub(" ", text)):
        said = found.group("g").lower().strip()
        if said in ("month", "year", "day", "week"):
            return said
        #: "every decision I made" names the rows themselves, never a grouping by one of their columns.
        if said.split()[0] in src.noun:
            continue
        col = _named(said, src.words())
        if col and src.columns[col].type in ("word", "list", "text"):
            return col
    return ""


def _joins(text: str, src: Source, others: list[Source]) -> tuple[str, ...]:
    found = _JOIN.search(text)
    if not found:
        return ()
    asked = found.group("j")
    return tuple(o.name for o in others if o.name != src.name and o.names.search(asked))


def _wheres(text: str, src: Source) -> list[Where]:
    out: list[Where] = []
    for found in _LIKE.finditer(text):
        how, said = found.group("how").lower(), found.group("q").strip("\"'")
        op = "starts" if "start" in how or "begin" in how else "ends" if "end" in how else "like"
        out.append(Where("", op, said.replace("%", "")))
    if (tag := _TAGGED.search(text)) and "tags" in src.columns:
        out.append(Where("tags", "=", tag.group("t")))
    if (filed := _FILED.search(text)) and "category" in src.columns:
        out.append(Where("category", "=", (filed.group("c") or filed.group("c2")).strip()))
    out += _compares(text, src)
    return out


_OPS = {"more than": ">", "longer than": ">", "farther than": ">", "further than": ">", "bigger than": ">", "larger than": ">",
        "shorter than": "<", "smaller than": "<", "over": ">", "above": ">", "greater than": ">", "at least": ">=", "less than": "<", "under": "<",
        "below": "<", "fewer than": "<", "at most": "<=", "exactly": "="}


def _compares(text: str, src: Source) -> list[Where]:
    out = []
    for found in _CMP.finditer(text):
        col = _named(found.group("c") or "", src.words()) if found.group("c") else src.measure
        col = col if col and src.columns[col].type == "number" else src.measure
        said = found.group("v").replace(",", "")
        value = float(said) if re.fullmatch(r"\d+(?:\.\d+)?", said) else number(said)
        if col and value is not None:
            out.append(Where(col, _OPS[found.group("op").lower()], value))
    return out


def _agg(text: str) -> str:
    return "avg" if _AVG.search(text) else "sum" if _SUM.search(text) else ""


def _only(text: str, src: Source) -> str:
    return next((name for name, said in src.flags.items() if said.search(text)), "")


#: "my biggest boards first", "smallest notes first": an order by the measure, not the first one.
_SUPER_FIRST = re.compile(r"\b(?P<s>biggest|largest|longest|highest|most|smallest|shortest|lowest|least|fewest)\b[\w ]{0,25}?\bfirst\b", re.I)


def _one_by_measure(rest: str, src: Source) -> str:
    """ "the biggest board", "which board has the most items": one row of a plain source picked by its measure ("most" or "fewest")."""
    named = src.names.search(rest)
    if not (src.plain and src.measure and named) or named.group(0).lower().endswith("s") or _COUNT.search(rest):
        return ""
    return "most" if _HIGH.search(rest) else "fewest" if _LOW.search(rest) else ""


def _ordered(rest: str, src: Source, limit: int | None, end: str) -> tuple[str, str, str]:
    """The sort, its direction and whether one row is picked by it ("most" or "fewest")."""
    one_by = "" if (limit or _SORT.search(rest)) else _one_by_measure(rest, src)
    if one_by:
        return src.measure, "desc" if one_by == "most" else "asc", one_by
    return (*_sorting(rest, src, limit, end), "")


def _sorting(rest: str, src: Source, limit: int | None, end: str) -> tuple[str, str]:
    sort, direction = _sort(rest, src)
    if not sort and src.measure and (said := _SUPER_FIRST.search(rest)):
        return src.measure, "desc" if _HIGH.search(said.group("s")) else "asc"
    if not sort and (limit or src.plain or _TABLE.search(rest)):
        #: "biggest" alone is the notebook's own answer (`notebook_stats`); with a number or a table it is a sort.
        sort, direction = _extreme(rest, src, end)
    return sort, direction


def _leading(text: str, src: Source) -> str:
    """The subject said before the verb, for a source that reads one there."""
    found = src.leading.match(text) if src.leading else None
    return found.group("s") if found else ""


def _subject(said: str, wheres: list[Where], rest: str) -> str:
    """The subject, unless a like filter or a compare said it ("amounts over $200" is about nothing, L-chat-628)."""
    if wheres and (any(w.op in ("like", "starts", "ends") for w in wheres) or any(said in m.group(0) for m in _CMP.finditer(rest))):
        return ""
    return said


def _counted_sentence(text: str, sources: list[Source]) -> str:
    """The one sentence that asks for a counted list, or all of it: "What have I been writing lately? Show me my twelve
    most recent notes" is twelve, not the eight "lately" holds (L-general-720)."""
    asks = [one for one in re.split(r"(?<=[.?!]) ", text) if _limit(one)[0] and table_of(one, sources)[0]]
    return asks[0] if len(asks) == 1 else text


def parse(question: str, today: date, sources: list[Source]) -> Query | None:
    """The question as one query over the source it names, or None when it names none."""
    said = " ".join((question or "").split())
    text = _counted_sentence(order_first(said), sources)
    src, others = table_of(text, sources)
    if src is None:
        return None
    base = read(text, today, kind=src.names, words=src.words())
    rest = _period(text, today)[3]
    limit, end = _limit(rest)
    sort, direction, one_by = _ordered(rest, src, limit, end)
    only = base.only or _only(rest, src)
    #: "my next two reminders": the ones still to come, soonest first, not the newest made.
    order = base.order or ("oldest" if end in ("first", "oldest", "earliest") or (limit and only == "upcoming") else "newest" if end else "")
    pick = one_by or ("" if (limit or sort) else base.pick)
    agg = _agg(rest)
    wheres = _wheres(rest, src)
    subject_said = _subject(base.subject or _leading(text, src), wheres, rest)
    listed = base.listed or bool(re.search(rf"\b{src.noun[1]}\b", rest, re.I))
    return Query(**{**base.__dict__, "table": src.name, "listed": listed, "order": order, "pick": pick, "limit": limit, "offset": _offset(rest),
                    "sort": sort, "direction": direction, "agg": agg, "group": _group(rest, src), "join": _joins(rest, src, others),
                    "where": tuple(wheres), "subject": _clean(subject_said), "meaning": bool(_MEANING.search(rest)) or bool(subject_said),
                    "only": only, "text": said})


def _clean(said: str) -> str:
    said = re.sub(r"^(?:the )?(?:word|words|phrase)\s+", "", said, flags=re.I)
    return said.strip("\"' ")
