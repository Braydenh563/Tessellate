"""A question read as a query over any kind of thing the notebook keeps (L-chat-3660).

The reader takes out of the words what it understands, a phrase at a time (a date, a tag, a missing field, a measure),
and keeps a `Plan`. It is strict: a word left over that is not filler means it was not understood, so a question is
answered for all it says or not at all, and `Unread` names the word that stopped it. The kinds and their fields come from
`query_kinds.py`, the values ("Garden", "pricing") from the notebook itself, so nothing here is written for one phrase.

A follow-on ("and which is the longest?") is the same reader given the plan before it (`read(text, book, before)`)."""

from __future__ import annotations

import re
from calendar import month_name
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import lru_cache

from tessellate.ai import query_layout, question_noise, recognise_holidays, recognise_units, recognise_windows, spelling
from tessellate.ai.query_kinds import KINDS, Book, Field, Kind, Part
from tessellate.core import text_memo
from tessellate.core.calendar_words import DAY_PARTS, day_said


@dataclass(frozen=True)
class Cond:
    """One thing asked of a row. `op`: is, not, any (one of), lacks, has, over, under, least, most, exactly, says,
    silent, within, month, true, false, late, ahead."""

    key: str
    op: str
    value: object = None
    said: str = ""
    """How an answer says it, in words this reader reads back: "with no tag"."""
    first: bool = False
    """Said before the noun ("open reminders"), not after it."""


@dataclass(frozen=True)
class Plan:
    kind: str
    part: Part | None = None
    conds: tuple[Cond, ...] = ()
    agg: str = ""
    """"" lists the rows; count, sum and average answer with a figure; tell gives one row's own fields."""
    measure: str = ""
    group: str = ""
    """A field, or month:, year: or weekday: and a date field."""
    sort: str = ""
    down: bool = True
    limit: int | None = None
    skip: int = 0
    tells: tuple[str, ...] = ()
    name: str = ""
    """The one row a `tell` is of."""
    sides: tuple["Plan", ...] = ()
    """Two or more plans set against each other, or counted together (`agg` "both")."""
    asks_any: bool = False
    """"any untitled notes?": answered yes or no first."""
    table: tuple[str, ...] = ()
    beside: tuple[str, ...] = ()  # "with their links": told in full beside each name
    """The columns of a table asked for, beside each name; one empty string where none was named."""


@dataclass(frozen=True)
class Unread:
    """A question shaped like one of these that was not understood: the word that stopped it, and what it was taken for."""

    words: tuple[str, ...]
    why: str
    """kind, field, value or words."""
    plan: Plan | None = None
    key: str = ""


_TOUCHED = "touched|changed|edited|updated|opened|read|looked at|viewed"
_SAME = ((r"\bso far\b", " "), (r"[\u2018\u2019]", "'"), (r"[\u201c\u201d]", '"'), (r"\b(?:ive|i've)\b", "i have"), (r"\b(what|who|which|when|where|how)(?:'?s|'re)\b", r"\1 is"), (r"\bwats\b", "what is"),
         (r"\b(have|has|had|are|is|was|were|do|does|did)n'?t\b", r"\1 not"), (r"\bi'?m\b", "i am"), (r"\bcant\b|\bcan't\b", "can not"), (r"\ba(?:in|i)n?'?t\b(?=\s+(?:tagged|in))", "are not"), (r"\bthat'?s\b", "that is"), (r"\bthere'?s\b", "there is"),
         (r"\b(do|have) not i\b", r"i \1 not"), (r"\bcan not\b", "do not"), (r"\bun-(?=\w)", "un"), (r"\bnot yet\b", "not"), (rf"\bnot (been )?({_TOUCHED}) (?:for|in) (?:over |more than |at least |about )?(?:an?|one) (week|month|year)\b", r"not \1\2 in the last \3"),
         (rf"\bnot (been )?({_TOUCHED}) (?:for|in) (?:over |more than |at least |about )?(\w+ (?:day|week|month|year)s)\b", r"not \1\2 in the last \3"), (r"\bfrom ((?:\S+ ){1,3})on(?:wards?)?(?=\W*$)", r"since \1"), (r"\be-mail", "email"), (r"(?<!\w)'([^']+)'(?!\w)", r'"\1"'),
         (r"\b(?:dozen|\d+|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty)(?= [\w-]+ i (?:wrote|added|made|saved|created|took) (?:most recently|last|latest)[?.! ]*$)", r"\g<0> newest"),
         (r"(?<= newest )([\w-]+) i (?:wrote|added|made|saved|created|took) (?:most recently|last|latest)[?.! ]*$", r"\1"),
         (r"\b(?:which |what |the |my )?((?:(?:dozen|\d+|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty) )?[\w-]+) i (edited|changed|updated) (?:most recently|last|latest)[?.! ]*$", r"last \1 i \2"),
         (r"^(?:(?:please|can you|could you) )*(?:pull|bring|dig|call) up\b", "show me"), (r"\breminders? i(?:'ve| have)? set\b", "reminder i made"), (r"^((?:which|what) (?:[\w-]+ ){1,3})did i (edit|open)\b", r"\1i \2ed"), (r"^((?:which|what) (?:[\w-]+ ){1,3})did i (change|update)\b", r"\1i \2d"), (r"\bin (?:the )?category (\w+)\b", r"in the \1 category"), (r"\b(per \w+) ?, (?=(?:19|20)\d\d\W*$)", r"\1 in "),
         #: "What are my notebook statistics? Also show me my last 5 notes": the rows are the part a list answers.
         (r"^(?:what (?:is|are) |give me |show me )?(?:my |the )?(?:notebook )?(?:statistics|stats)\b[,?. ]*(?:and |also )+(?=.*\bshow\b)", ""), (r"\b(?:white)?boards? (?:and|or|&) (?:mind ?)?maps?\b", "boards"), (r"\b(?:what|which) (?:different )?(\w+) are (?:all )?(?:my |the )?(\w+) in(?=\W*$)", r"\2 by \1"), (r"\bdo i (?:open|read|look at)(?: the)? (most|least)\b", r"is \1 opened"), (r"\bgimme\b", "give me"), (r"\b(?:yep|yeah|ok|okay|so|um|hey|hi|hmm|well|then|pls|plz|please|thanks|thx)\b[, ]*", " "))
_MONTHS = "|".join(m.lower() for m in month_name[1:])
#: The counts `recognise_windows.spoken_counts` knows, as a shape and not one by one: 500 of them, ten times a pattern, took a second and a half to compile.
_NUM = rf"(?:\d[\d,]*(?:\.\d+)?|(?:a|one) hundred(?: and {recognise_windows.NUMBER_WORD_PATTERN})?|{recognise_windows.NUMBER_WORD_PATTERN})"

#: Words that carry no condition of their own: only these may be left when a question is understood.
_FILLER = frozenset(
    "a an the my mine our your i we you me us have has had having do does did is are was were be been being am there here of in on at to for from with and or as any all every each some both of "
    "what which who whom whose when where how many much list show give see find tell get got gotten look want need know let lets need like would could can will please this that those these them they it its "
    "one ones thing things ever far so right now currently still already yet just only also really actually quite very made make making wrote write written writing writes created saved save saving added keep kept "
    "stored attached upload uploaded recorded taken put total altogether number amount count counts counting names called exist existing out up down by about contain full entire whole notebook app tessellate "
    "own myself recently used use using people person persons anyone anybody anything everything something someone every single exactly across between within inside into along again too else than then "
    "work working going come coming go happened details detail info information if be get gets says say same different kind sort type new more most no".split()
)
#: Filler only in front of nothing else: a question left with one of these was about something not read.
_NOT_FILLER = frozenset("work type new kind sort no more most".split())
_FILLER = _FILLER - _NOT_FILLER
#: What a question is asked with that no table answers: nothing to look for in the notes.
_ASKED_WITH = frozenset("""summarise summarize summary rundown recap overview compare explain describe who what when where which why how whose best worst better worse
work working getting going missing longest shortest random more most less least details author title notes note give tell find make write read think know
""".split())

_COUNT = re.compile(r"\bhow many(?! (?:times|words|minutes|hours))\b|\b(?:total )?(?:number|count|amount)(?: of\b|(?=\s*\|))|\b(?:what is|give me) (?:my|the) (?:\w+ )?count\b|\bcount(?: up)?\b|\b(?:\w+ )?count\b(?=\W*$)|\btally\b|\btotal\b(?= (?:notes|reminders|documents|files)\b)")
_AVERAGE = re.compile(r"\b(?:on |the |an )?(?:average|avg|(?<!do you )(?<!you )(?<!i )mean|typical(?:ly)?|usual(?:ly)?)\b")
_SUM = re.compile(r"\b(?:in total|altogether|combined|put together|added? up|adds? up|sum(?: up)?(?: of)?|total(?:led)?|all together|overall)\b|\bhow (?:many|much)\b")
_OPEN_PART = r"\b(?:do|does|did|are|is|have|has) not\b"
_LACK = rf"(?:with ?out|with(?: absolutely)? no|(?:that |which |who )?(?:have|has) no|having no|{_OPEN_PART} (?:i |you |we |they )?(?:have|has|got|had)(?: got)?(?: an?| any| the)?|(?:is |are |that are )?(?:missing|lacking|lack|lacks|needing|needs|short of|minus)|no|not (?:with|given))(?: an?| any| the| its| their)?"
_HOLD = r"(?:with|that have|which have|who have|have|has|having|got|containing|that contain|including)(?: got)?(?: an?| any| some| the| at least one)?"
_OVER = r"(?:longer|bigger|larger|greater|more|over|above|higher|heavier|older|further)(?: in \w+)?(?: than)?|over|above|>|exceeding"
_UNDER = r"(?:shorter|smaller|less|fewer|lower|lighter)(?: than)?|under|below|<"
#: What a file's size and a recording's length are typed in, as this app's unit table has them: the field's type, and what one is worth of it.
_UNITS = {
    name: ("bytes", size) if of == "data" else ("ms", size * 1e3)
    for name, (of, size, _) in [*recognise_units.UNITS.items(), ("megs", recognise_units.UNITS["mb"])]
    if len(name) > 1 and (of == "data" and size >= 1 and "bit" not in name or of == "time" and 1 <= size <= 3600)
}
#: The end of an order: (words, which end, what they measure). "" measures the kind's own size, "when" its date.
_ENDS = (
    (r"longest|biggest|largest|heaviest|wordiest|fullest|greatest|highest", True, ""), (r"shortest|smallest|tiniest|lightest|briefest|lowest", False, ""),
    (r"newest|latest|most recent(?:ly)?|last|recent", True, "when"), (r"oldest|earliest|first|very first", False, "when"), (r"most(?: common| popular| frequent)?|top|commonest|main", True, "count"), (r"least(?: common| popular)?|fewest|rarest|bottom", False, "count"),
)
_FLAGS: tuple[tuple[str, str, str, bool], ...] = (
    #: (words, the field it needs, what is said, said before the noun)
    (r"still to do|to do still|left to do|outstanding|unfinished|incomplete|not (?:yet )?(?:done|finished|completed|complete|achieved|ticked off|reached)|still open|open|active|in progress|(?:am i |i am )?working on|working towards|pending|current|left(?=\W*$)", "done:no", "open", True),
    (r"finished|completed|complete|done|achieved|ticked off|reached|accomplished|(?:already )?hit", "done:yes", "finished", True),
    (r"overdue|past due|late|behind|gone past", "due:late", "overdue", True),
    (r"coming up|upcoming|ahead|still to come|in the future", "due:ahead", "coming up", False),
    (r"unread|not (?:yet )?(?:been )?read(?: yet)?|(?:i )?(?:have|did|do) not (?:i )?(?:yet )?(?:read|opened)(?: yet)?|still to read|to read", "is_read:no", "unread", True), (r"(?:have |has )?(?:i |been )?(?:already )?read(?: already)?", "is_read:yes", "already read", False),
    (r"not pinned|unpinned", "pinned:no", "not pinned", False), (r"pinned|starred|favou?rites?|favou?rited", "pinned:yes", "pinned", True), (r"flagged", "flagged:yes", "flagged", True),
    (r"repeating|recurring|that repeat|repeat(?:ed)?|recur|regular", "recurring:has", "repeating", True), (r"one[- ]off|not repeating|non[- ]?(?:repeating|recurring)", "recurring:lacks", "that do not repeat", False),
)
#: A missing field said as one word, or as what was never done to the thing.
_UN = (
    (r"untagged|un tagged|(?:have |are )?not (?:been )?tagged|tagless|never tagged", "tags"), (r"uncategori[sz]ed|unfiled|(?:have |are )?not (?:been )?(?:filed|categori[sz]ed)(?: yet)?|unsorted", "category"),
    (r"untitled|unnamed|nameless|(?:have |are )?not (?:been )?(?:titled|named)", "title"), (r"unlinked|un linked|orphan(?:ed|s)?|unconnected|isolated|lonely|standalone|(?:are |have )?not (?:been )?(?:linked|connected|joined)(?: (?:to|with) (?:anything|any(?: other)? notes?|other notes?|another note))?|linked to nothing", "links"),
    (r"uncaptioned|(?:have |are )?not (?:been )?captioned", "caption"), (r"ungrouped|(?:have |are )?not (?:been )?grouped", "group_name"),
    (r"(?:which |that )?never (?:been )?opened|unopened|(?:have |are )?not (?:been )?(?:opened|looked at|viewed)(?! (?:in|for|since)\b)", "access_count"), (r"unused|never used|(?:are )?not used", "notes"),
)
_EMPTY = re.compile(r"\bwith nothing in (?:them|it) (?:but|except) an? (?:title|heading|name)\b|\b(?:is |are |that are |which are )?(?:completely |totally )?(?:empty|blank|bare)\b|\bwith (?:absolutely )?nothing (?:in|on|inside)(?: (?:them|it))?\b|\bnothing (?:in|on) (?:them|it)\b|\b(?:that are |which are )?(?:just|only) (?:have )?(?:an? |the )?(?:titles?|headings?)(?: only)?\b|\btitle[- ]only\b|\bwith no (?:text|body|content|words)\b|\bhas nothing (?:in|on) it\b|\bwithout (?:any )?(?:text|body|content)\b")
_ONCE = {"once": 1, "twice": 2, "just once": 1, "only once": 1, "exactly once": 1, "one time": 1}
_TIMES = rf"(?P<n>once|twice|{_NUM} times?)"
_TIMES_BOUND = rf"(?:(?P<least>at least|no (?:less|fewer) than|a minimum of)|(?P<most>at most|no more than|up to)|(?P<over>{_OVER})|(?P<under>{_UNDER}))"
_BOUND_SAID = {"least": "at least", "most": "at most", "over": "more than", "under": "fewer than"}
#: "how many days", "the number of days", "count the days": a count of days, never of days until or since (L-chat-7411).
#: "How many days did I not write", read as "missed days" by then, and the days that are listed, all of them or a share.
_DAYS_ASKED = (r"(?:on )?(?:how many|(?:the )?number of|count(?: up)?(?: the)?) (?:different |separate |distinct )?(?:(?P<which>missed|listed|whole|share) )?days"
               r"(?! (?:since|until|till|left|ago|to|between|away|is|was|of))(?: (?:did|have|do))?(?: i)?(?: have)?")
_HOLDING = r"(?:have|with|add(?:ed)?|make|made)"
_GRAINS = {"day of the week": "weekday", "day of week": "weekday", "weekday": "weekday", "weekdays": "weekday", "month": "month", "months": "month", "monthly": "month", "year": "year", "years": "year", "yearly": "year", "week": "week", "weeks": "week", "weekly": "week", "day": "day", "days": "day", "daily": "day"}
_PER = r"(?:(?:grouped|split|broken down|broken up|divided|sorted|counted|organi[sz]ed|arranged)(?: up)? (?:by|into|per)|break(?:down)? (?:of|by)|per|by|for each|in each|on each|with each|does each|has each|each|in every|on every|for every|every)(?: my| the| each)?"
#: What is done to a kind to make one, where "made" is not said of it.
_MADE = {"contact": "added", "file": "added", "bookmark": "saved", "chat": "started", "recording": "recorded"}
_VERBS = {"created_at": r"made|created|wrote|written|write|added|saved|bookmarked|recorded|uploaded|attached|started|begun|captured|jotted|dated|from|new", "due": r"due|falling due|to be done|deadline|expected|happening|scheduled|on|for", "done_at": r"finished|completed|ticked off|done|achieved|reached",
          "updated_at": r"changed|edited|updated|modified|touched", "last_opened_at": r"opened|read|looked at|viewed", "used_on": r"used?|using"}
_DAYS = {**{name: (n,) for n, name in enumerate("monday tuesday wednesday thursday friday saturday sunday".split())}, "weekend": (5, 6), "weekday": (0, 1, 2, 3, 4)}
#: The hours each part of a day runs over, from the first up to the last.
_HOURS = {part: (first // 60, last // 60 + 1) for part, (first, last) in DAY_PARTS.items()}
#: The dates that are only ever gone by.
_PAST = frozenset({"created_at", "done_at", "updated_at", "last_opened_at", "used_on"})
#: The dates a thing can have been left alone since, and the word for it.
_IDLE = {"updated_at": "changed", "last_opened_at": "opened"}
_SAYS = re.compile(r"\b(?P<not>(?:(?:do|does|are|is|did) )?not |never )?(?:that |which |to )?(?:mention(?:s|ing|ed)?|contain(?:s|ing)? (?:the )?(?:word|phrase)s?|say(?:s|ing)?|talk(?:s|ing)? about|with the words?|about|regarding|concerning|to do with|refer(?:s|ring)? to|discuss(?:es|ing)?|related to)(?: the words?)? (?P<what>.+)$")
#: A subject, which a category of that name holds; "mention" asks for the word.
_ABOUT = re.compile(r"\b(?:about|regarding|concerning|to do with|related to|discuss\w*|refer\w*)\b")
#: The side of a day asked for, in the words `recognise_windows` holds for it: "older than June" is before it.
_SIDES = (("before", r"from before|before"), ("until", r"until|till|up until|by"), ("after", r"after"), ("since", r"since"))
_AGES = (("before", r"(?:prior|previous) to|(?:earlier|older) than"), ("until", r"no later than"), ("after", r"(?:later|newer|younger|more recent) than"))
_NAMED_DAYS = rf"(?:(?:early |late |mid |last |this |next )?(?:{_MONTHS})\b|(?:19|20)\d\d\b|(?:last|this|next) (?:week|month|year)\b|\d{{1,2}}(?:st|nd|rd|th)? (?:of )?(?:{_MONTHS})\b|yesterday\b|(?:{recognise_holidays.HOLIDAY_NAMES}))"
_SIDE = re.compile(r"\b(?<!day )(?<!days )(?<!week )(?<!weeks )(?<!month )(?<!months )(?<!year )(?<!years )(?:" + "|".join(f"(?P<{way}>{words})" for way, words in _SIDES) + r")(?: the)? $")
_BEFORE_THAT = re.compile(r"\b(?:the )?(?P<unit>day|week|month|year) (?P<way>before|after)(?: that| it)?\b|\b(?:the )?(?P<other>previous|following|next) (?P<unit2>day|week|month|year)\b")

_A_NUMBER = re.compile(rf"(?<![\w-]){_NUM}")
#: The types of field that are bigger in one thing than in another.
_MEASURED = ("number", "bytes", "ms", "names")


@text_memo.lru(maxsize=4096)  # `re` keeps 512 for the whole app: a pattern made afresh for each question cost two seconds of it
def _word(text: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w-]){text}(?![\w-])")


@lru_cache(maxsize=64)  # one for each kind, and a few where a person's own fields differ
def _shapes_compared(called: tuple[str, ...]) -> tuple[tuple[re.Pattern[str], str], ...]:
    """The ways a size is asked for, of the fields of one kind that have one, by what they are `called`."""
    of = _any_of(called)
    no_month, named = rf"(?! (?:of )?(?:{_MONTHS})\b)", rf"(?: ?(?P<unit>{_any_of(_UNITS)}))"
    tail = rf"(?: (?:of |in )?(?P<field>{of}))?(?: (?:long|big|in size|in length|or so|on (?:them|it)))?"
    #: `unit` may be left out; `must` may not: "after 20 words" is a length, "after 20 may" a date (L-chat-7409).
    unit = f"{no_month}{named}?{tail}"
    must = rf"(?= ?(?:{_any_of(_UNITS)}|{of})(?![\w-])){unit}"
    lead = rf"(?:(?:with|that have|have|has|having|which have|of)(?: got)? |(?:that |which )?(?:are|is) )?(?:an? |the )?(?:(?P<before>{of}) (?:of |is |are )?)?"
    least, most = r"(?:or (?:more|over|above|longer)|and (?:up|over|above)|up(?:wards?)?|plus)", r"(?:or (?:fewer|less|under|below)|and (?:under|below)|max(?:imum)?)"
    shapes = (
        (rf"{lead}(?:(?:that |which )?(?:exceeds?|exceeding)|after|past|beyond|in excess of) (?P<n>{_NUM}){must}", "over"), (rf"{lead}before (?P<n>{_NUM}){must}", "under"),
        (rf"{lead}within (?P<n>{_NUM}){must}", "most"), (rf"{lead}(?P<n>{_NUM}){must} {least}", "least"), (rf"{lead}(?P<n>{_NUM}){must} {most}", "most"),
        (rf"{lead}from (?P<n>{_NUM}){must}(?: {least})?", "least"),
        (rf"{lead}between (?P<n>{_NUM}) and (?P<m>{_NUM}){unit}", "between"), (rf"{lead}(?P<n>{_NUM}) (?:or more|or over|or longer|or bigger|\+|plus){unit}", "least"), (rf"{lead}(?P<n>{_NUM}) (?:or fewer|or less|or under|or shorter){unit}", "most"),
        (rf"{lead}(?:at least|no (?:less|fewer) than|a minimum of) (?P<n>{_NUM}){unit}", "least"), (rf"{lead}(?:at most|no more than|up to|a maximum of) (?P<n>{_NUM}){unit}", "most"),
        (rf"{lead}(?:{_OVER}) (?P<n>{_NUM}){unit}", "over"), (rf"{lead}(?:{_UNDER}) (?P<n>{_NUM}){unit}", "under"),
        (rf"{lead}(?:exactly|only|just|precisely) (?P<n>{_NUM})(?: ?(?P<unit>{_any_of(_UNITS)}))? (?P<field>{of})", "exactly"),
        (rf"(?:with|that have|have|has|having) (?P<before>)(?P<n>{_NUM})(?: ?(?P<unit>{_any_of(_UNITS)}))? (?P<field>{of})", "exactly"),
    )
    return tuple((_word(pattern), op) for pattern, op in shapes)


def _any_of(words: Iterable[str]) -> str:
    return "(?:" + "|".join(sorted((re.escape(w).replace(r"\ ", " ") for w in words), key=len, reverse=True)) + ")"


#: The ways of asking for days written on, each said as "how many [missed|listed|whole|share] days did i write".
_WROTE = (r"(?:write|wrote|written|writing|journal(?:ed|led|ing|ling)?|(?:take|took|taken|taking|make|made|making|add|added|adding|log|logged|jot down|jotted down)"
          r"(?: down)? (?:a note|notes?|anything|something)(?: down)?)(?: (?:a note|notes|anything|something))?(?: on)?")
_DAYS_HEADS = tuple((re.compile(pattern), said) for pattern, said in (
    (r"^(?:can you |please )?(?:(?:tell|show) me )?(?:(?:the )?number of|count(?: up)?(?: the)?) (?:different )?days\b", "how many days"),
    (r"^days (?=(?:that )?i )", "how many days "),
    (r"^(?:and )?(?:which|what) days(?: (?:were|are) (?:those|they)| was that)?$", "and how many listed days did i write"),
    (r"^(?:on )?(?:which|what) days (?=(?:did|have|was) i\b)", "how many listed days "),
    (r"\bdays ((?:did|have) i) not\b", r"missed days \1"),
    (rf"^(?:did|have) i {_WROTE} (?P<when>.*?)\b(?:every|each)(?: single)? day\b", r"how many whole days did i write \g<when>"),
    (r"^(?:what |how much of )?(?:the )?(?:percentage|percent|share|proportion|fraction) of (?:the )?days\b", "how many share days"),
))


def _days_written(text: str) -> str:
    """ "Count the days I wrote in May", "which days did I journal": in the one way the reader knows."""
    for pattern, said in _DAYS_HEADS:
        text = pattern.sub(said, text)
    if re.match(r"(?:on )?how many (?:\w+ )?days\b", text):
        text = re.sub(rf"\b(?:(?:did|have|was) i|i (?:have |was )?)(?: {_WROTE})\b", "did i write", text)
    return " ".join(text.split())


def plain(question: str) -> str:
    """The question in the words the reader knows: lower case, contractions written out, no closing marks."""
    #: "1917: what was ...", a line of a numbered list pasted with its number.
    text = re.sub(r"^\d+: (?=[a-z])", "", " ".join((question or "").lower().split()))
    for pattern, said in _SAME:
        text = query_layout.kept(pattern).sub(said, text)
    text = re.sub(r"[?!;]+", " ", text)
    text = " ".join(re.sub(r"(?<![.,])[.,]+(?=\s|$)", " ,", text).strip(" ,.").split())
    return _days_written(text) if "day" in text else text


@dataclass
class _Words:
    """The question, with what has been read taken out of it; a gap stands where it was, so no phrase is read across one."""

    text: str
    taken: list[str] = field(default_factory=list)

    def take(self, pattern: str | re.Pattern[str]) -> re.Match[str] | None:
        found = (_word(pattern) if isinstance(pattern, str) else pattern).search(self.text)
        if found:
            self.taken.append(found.group(0))
            self.text = f"{self.text[:found.start()]} | {self.text[found.end():]}"
        return found

    def left(self) -> list[str]:
        return [w for w in re.findall(r"[^\s|,:()\"]+", self.text) if w.strip("'") not in _FILLER and w not in ("'", "'s", "-", "&", "/", ".")]


def says_little(word: str) -> bool:
    """A word of asking and not of a subject ("give", "summarise", "about")."""
    return word in _FILLER or word in _ASKED_WITH


def dated(text: str) -> str:
    """A month, a year or a day standing alone ("no, I meant July"), as the date phrase it is short for."""
    return re.sub(rf"^(?P<w>\W*)(?P<what>(?:{_MONTHS}|(?:19|20)\d\d|(?:mon|tues|wednes|thurs|fri|satur|sun)day)(?: (?:19|20)\d\d)?)(?=\W*$)", lambda m: f"{m['w']}{'on' if m['what'].endswith('day') else 'in'} {m['what']}", text)


def _amount(said: str) -> float | None:
    low = said.replace(",", "")
    if re.fullmatch(r"\d+(?:\.\d+)?", low):
        return float(low)
    n = recognise_windows.count_of(said)
    return float(n) if n is not None else None


def _unit_said(unit: str | None, one: Field, single: bool) -> str:
    """What a compared number counts, as it is said back: "MB", "minutes", "words"."""
    if unit:
        return unit.upper() if one.type == "bytes" else unit
    of = one.called[0] if one.type in ("number", "names") else ""
    return of.removesuffix("s") if single else of


_NTH = {"second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "next": 1}


def _run_of_days(first: date, last: date, year: int) -> str:
    """ "from 9 November to 15 November", the year said where it is not this one."""
    shown = [day_said(day, date(year, 1, 1)) for day in (first, last)]
    return f"on {shown[0]}" if first == last else f"from {shown[0]} to {shown[1]}"


def _days_said(phrase: str, first: date, today: date, from_stays: bool = False) -> str:
    """ "this week", "on Tuesday", "last Christmas (2025)", "in December 2025": the days as an answer says them, with
    the year where a phrase that points back is of another one."""
    if sided := re.fullmatch(rf"(before|after|since|until|by) ({recognise_holidays.HOLIDAY_NAMES})", phrase):
        return f"{sided[1]} {sided[2].title()}"
    if ago := re.fullmatch(r"(before|since) (?:an? )?((?:\S+ )?\w+) ago", phrase):
        return f"more than {phrase.split(' ', 1)[1]}" if ago[1] == "before" else f"in the last {ago[2]}"
    if first.year != today.year and re.fullmatch(rf"last (?:month|{_MONTHS})", phrase):
        return f"in {first:%B %Y}"
    if pointed := re.fullmatch(rf"(last|next|this) ({recognise_holidays.HOLIDAY_NAMES})", phrase):
        return recognise_holidays.with_holiday_year(f"{pointed[1]} {pointed[2].title()}", first)
    #: "Made in June", "made last week", and never "made from June"; "you wrote 4 notes from June" reads as asked.
    phrase = phrase if from_stays else re.sub(rf"^from (?=(?:{_MONTHS})(?: \d{{4}})?$)", "in ", re.sub(r"^from (?=(?:last|this|yesterday|today)\b(?!.* (?:to|until|till)\b))", "", phrase))
    return recognise_windows.proper_days(recognise_windows.adverbial(phrase))


_A_FEW = 5


def _times_bound(found: re.Match[str]) -> str:
    """ "more than 10 times", "5 times or fewer": the bound on a number of times, "" for exactly it."""
    if found["or"]:
        return "least" if found["or"].endswith("more") else "most"
    return next((op for op in _BOUND_SAID if found[op]), "")


class _Reading:
    """One question read as being about one kind."""

    def __init__(self, text: str, kind: Kind, book: Book, before: Plan | None = None) -> None:
        self.asked, self.words, self.kind, self.book, self.before = text, _Words(text), kind, book, before
        self.fields = book.fields(kind.key)
        self.conds: list[Cond] = []
        self.plan = Plan(kind.key)
        self.named = False
        """Whether the kind's own noun was said."""
        self.unknown: tuple[str, str] | None = None
        """A value said of a field that no row has: ("tags", "pineapple")."""

    # -- what a field is called
    def _called(self, *types: str, but: Iterable[str] = ()) -> dict[str, Field]:
        return {name: f for f in reversed(list(self.fields.values())) if (not types or f.type in types) and f.key not in but for name in f.called}

    def _due(self) -> str:
        return next((k for k in ("due_at", "target_date") if k in self.fields), "")

    def add(self, key: str, op: str, value: object = None, said: str = "", *, first: bool = False) -> None:
        self.conds.append(Cond(key, op, value, said, first))

    def _ages(self) -> None:
        """ "Older than June", "newer than two weeks": the side of a day, before "older than" is read as a size."""
        for way, words in _AGES:
            lead = rf"\b(?:that (?:are|is) |which (?:are|is) )?(?:{words}) (?:the )?"
            self.words.text = re.sub(rf"{lead}(?P<many>{_NUM}|an?) (?P<unit>days?|weeks?|months?|years?)\b(?! ago)", rf"{'since' if way == 'after' else way} \g<many> \g<unit> ago", self.words.text)
            self.words.text = re.sub(rf"{lead}(?={_NAMED_DAYS})", f"{way} ", self.words.text)

    # -- the phrases, in the order they are read
    def read(self) -> Plan:
        self._ages()
        for step in (self._quoted, self._laid_out, self._linked_to, self._tagged, self._once, self._empty, self._undone, self._missing, self._compared, self._habits, self._spelt, self._dates, self._flags, self._negated, self._placed, self._says,
                     self._group, self._holding, self._average, self._ends, self._nouns, self._valued, self._figures, self._rest):
            step()
        #: "How many boards did I make this month" counts boards, as Statistics does; maps are their own figure unless said. Asked of all, both are said.
        if self.kind.key == "board" and self.plan.part is None and self.plan.agg == "count" and not self.plan.group and self.conds and "map" not in self.asked.lower():
            self.plan = replace(self.plan, part=next(part for part in self.kind.parts if part.one == "board"))
        return self.plan

    def _quoted(self) -> None:
        if found := self.words.take(query_layout.kept(r"(?:\b(?:(?:that )?(?:say|mention|contain|have|use)s?|with|containing|mentioning|about) (?:the (?:words?|phrase) )?)?\"(?P<what>[^\"]+)\"")):
            self.add("", "quotes", found["what"], f"that mention \u201c{found['what']}\u201d")
        if found := self.words.take(r"(?:(?:that |which )?(?:say|have|has|use|contain|mention|include)s?|with|containing|mentioning|using) the (?:words?|phrase) (?P<what>[\w'-]+)"):
            self.add("", "says", found["what"], f"that mention {found['what']}")
        if found := self.words.take(r"(?:without|lacking|missing|with no|(?:that |which )?(?:do|does)(?: not|n't) (?:have|use|contain|include)) (?:the (?:words?|phrase)|(?:any |a )?mention of) (?P<what>[\w'-]+)"):
            self.add("", "silent", found["what"], f"that do not mention {found['what']}")

    def _laid_out(self) -> None:
        query_layout.read(self)

    def _linked_to(self) -> None:
        if "links" not in self.fields:
            return
        names = self.book.values(self.kind.key, "links")
        found = re.search(r"\b(?:linked|connected|joined) (?:to|with) (?:the |my )?(?P<what>.+?)(?: note)?$", self.words.text)
        if found and found["what"] in names:
            self.words.take(re.compile(re.escape(found.group(0))))
            self.add("links", "is", names[found["what"]], f"linked to {names[found['what']]}")

    def _values_said(self, said: str, key: str) -> tuple[list[str], str]:
        """The values of `key` a run of words names ("running and health") and how they are joined, or none."""
        known = self.book.values(self.kind.key, key)
        joined = "or" if re.search(r"\bor\b|/", said) else "and"
        parts = [p.strip(" #'\"") for p in re.split(r"\s*(?:,|/|\band\b|\bor\b|\bplus\b)\s*", said) if p.strip(" #'\"")]
        return ([known[p] for p in parts] if parts and all(p in known for p in parts) else []), joined

    def _value_run(self, start: str, key: str) -> re.Match[str] | None:
        """`start` followed by one or more values of `key`, the longest run that is all values."""
        known = self.book.values(self.kind.key, key)
        if not known:
            return None
        one = rf"(?:the |my |#)?\"?{_any_of(known)}\"?"
        return self.words.take(rf"{start}(?P<what>{one}(?:(?: ?,| and| or|/| plus)(?: tagged| in| both)? ?{one})*)(?: {_any_of(self.fields[key].called)})?")

    def _tagged(self) -> None:
        if "tags" not in self.fields:
            return
        start = r"(?P<not>(?:(?:are |is |do |does |have |has )?not |never |un)?)(?:(?:both |either )?tagged(?: with| as)?|with (?:the |an? )?(?:tags?|hashtags?|labels?)|has the tag|have the tag|having the tag|under the tag|the tags?|tags?|hashtags?) (?:both |either )?(?=[\w#\"])"
        found = self._value_run(start, "tags") or self._value_run(r"(?P<not>)(?=#)", "tags")
        if found:
            self._valued_as("tags", found["what"], bool(found["not"].strip()), "tagged")
            if other := re.search(r"\| +(?:or|and) (?!with|in\b|from|about|that|not\b|the\b|on\b|at\b|made|written)([\w'-]+)\W*$", self.words.text):
                self.unknown = ("tags", other[1])
        elif missed := re.search(r"\b(?:tagged(?: with| as)?|(?:with|has|have|having|under) the (?:tag|label)|#)\s*#?(?!with\b|as\b|in\b|yet\b|only\b|and\b|or\b|but\b|once\b|twice\b|with\w*\b|from\b|this\b|last\b)(?P<what>[\w'-]+)", self.words.text):
            if missed["what"] not in self.kind.called and not re.search(r"\bnot (?:been )?$", self.words.text[: missed.start()]):
                self.unknown = ("tags", missed["what"])

    def _valued_as(self, key: str, said: str, refused: bool, verb: str) -> bool:
        values, joined = self._values_said(" ".join(re.sub(r"\b(?:the|my|tagged|both|in)\b", " ", said).split()), key)
        if not values:
            return False
        spoken = f" {joined if len(values) > 1 else 'and'} ".join(values)
        if refused:
            self.add(key, "not", tuple(values), f"not {verb} {spoken}")
        elif joined == "or" and len(values) > 1:
            self.add(key, "any", tuple(values), f"{verb} {spoken}")
        else:
            for value in values:
                self.add(key, "is", value, f"{verb} {value}")
        return True

    def _once(self) -> None:
        """"used only once", "opened twice", "opened more than 10 times": a number of times, or a bound on it."""
        found = self.words.take(rf"(?:(?:that |which )?(?:i |have |has |been |are |is )*(?:used|opened|on|appear(?:s|ing)?|seen|read|viewed))? ?(?:exactly |only |just |{_TIMES_BOUND} )?{_TIMES}(?P<or> or (?:more|less|fewer))?(?: only)?")
        if not found:
            return
        key = next((k for k in ("notes", "access_count") if k in self.fields), "")
        said, bound = found["n"], _times_bound(found)
        n = _ONCE.get(said) or _amount(said.split()[0])
        if key and n is not None and (n or bound):
            times = "once" if n == 1 else "twice" if n == 2 else f"{n:.0f} times"
            how = f"{_BOUND_SAID[bound]} {times}" if bound else times if key == "notes" else said
            self.add(key, bound or "exactly", n, f"{'used' if key == 'notes' else 'opened'} {how}")

    def _empty(self) -> None:
        if self.kind.holds and self.words.take(_EMPTY):
            self.add(self.kind.holds, "lacks", None, "with nothing in " + ("them" if self.kind.holds != "words" else "them but a title"))

    def _undone(self) -> None:
        for pattern, key in _UN:
            if key in self.fields and self.words.take(rf"(?:that |which )?(?:{pattern})"):
                self._lacks(key)

    def _lacks(self, key: str) -> None:
        if not any(c.key == key and c.op == "lacks" for c in self.conds):
            self.add(key, "lacks", None, {"access_count": "never opened", "links": "with no links", "note": "with no note attached"}.get(key, f"with no {self.fields[key].called[0].removesuffix('s') if self.fields[key].type == 'names' else self.fields[key].called[0]}"))

    def _missing(self) -> None:
        """"with no phone number", "missing a title", "that are not in a folder", "aren't in any category"."""
        called = self._called()
        names = _any_of(called)
        own = _any_of(self.kind.called)
        if "note" in self.fields and self.words.take(r"(?:that |which )?(?:are |is )?(?:not (?:attached|linked|connected) to (?:anything|any notes?)|unattached)"):
            self._lacks("note")
        while found := self.words.take(rf"(?P<how>{_LACK}|{_OPEN_PART}(?: been)?(?: filed| kept| put)? (?:in|on|part of|attached to|linked to|under|given)(?: an?| any| the)?|not (?:filed |kept |put )?(?:in|on|part of|attached to|under)(?: an?| any)?|(?:outside|out of) (?:an?|any)) (?:own )?(?P<what>{names})(?! (?:in the last|since) )(?: (?:at all|yet|attached|set|on (?:them|it)|attached to (?:them|it)))?(?! {own}\b)(?P<and>(?: or| and) (?:an? )?{names})?"):
            for said in (found["what"], re.sub(r"^ (?:or|and) (?:an? )?", "", found["and"] or "")):
                if said:
                    self._lacks(called[said].key)

    def _compared(self) -> None:
        """"longer than 25 words", "over 2mb", "3 or more tags", "between 10 and 20 words"."""
        if not _A_NUMBER.search(self.words.text):
            return
        measures = self._called(*_MEASURED)
        for shape, op in _shapes_compared(tuple(measures)):
            while found := shape.search(self.words.text):
                if not self._compares(found, op, measures):
                    break
                self.words.take(re.compile(re.escape(found.group(0))))

    def _compares(self, found: re.Match[str], op: str, measures: dict[str, Field]) -> bool:
        unit = _UNITS.get(found["unit"] or "")
        one = self._measure_of(found, unit, measures)
        n = _amount(found["n"])
        if one is None or n is None:
            return False
        if n == 0 and op == "exactly" and one.type == "names":
            self._lacks(one.key)
            return True
        each = unit[1] if unit else 1
        n *= each
        of = _unit_said(found["unit"], one, n == 1 and op != "between")
        shown = f"{found['n']} {of}".strip()
        if op == "between":
            m = (_amount(found["m"]) or 0) * each
            self.add(one.key, "least", n, f"with at least {shown}")
            self.add(one.key, "most", m, f"with at most {found['m']} {of}".strip())
            return True
        said = {"least": "with at least", "most": "with at most", "over": "over", "under": "under", "exactly": "with exactly"}[op]
        if one.type == "names" or not found["unit"] and one.type == "number" and one.called[0] != "words":
            said = {"over": "with more than", "under": "with fewer than"}.get(op, said)
        self.add(one.key, op, n, f"{said} {shown}")
        return True

    def _measure_of(self, found: re.Match[str], unit: tuple | None, measures: dict[str, Field]) -> Field | None:
        """The field a compared number is of: the one named, the one its unit is of, or how big the thing is."""
        one = measures.get(found["field"] or found["before"] or "")
        if unit is None:
            return one or self.fields.get(self.kind.size)
        one = one or next((f for f in self.fields.values() if f.type == unit[0]), None)
        return one if one is not None and one.type == unit[0] else None

    def _habits(self) -> None:
        """"On a Monday", "at weekends", "in the evening": a day of the week or a part of the day, whichever week it was."""
        lead = rf"(?:(?:that |which )?(?:i |are |were )?(?:{_VERBS['created_at']}) )?"
        made = "due" if self.kind.when == self._due() else _MADE.get(self.kind.key, "made")
        self._on_a_weekday(lead, made)
        self._at_an_hour(lead, made)

    def _on_a_weekday(self, lead: str, made: str) -> None:
        typed = self.words.text
        found = self.words.take(rf"{lead}(?:(?:on|at|over) (?:an? |the |my )?)?(?<!\bby )(?<!\bper )(?<!\bwhich )(?<!\bwhat )(?P<day>{'|'.join(_DAYS)})(?P<many>s)?(?! (?:the )?\d)")
        if not found:
            return
        days = _DAYS[found["day"]]
        one_weekend = re.search(r"\b(?:this|last|next|the)\s+weekend$", typed[: found.end()])
        if found["many"] or re.search(r"\ban? \w+\s*$", found.group(0)) or found["day"].startswith("week") and not one_weekend:
            self.add(self.kind.when, "weekday", days, f"{made} on { {2: 'weekends', 5: 'weekdays'}.get(len(days), found['day'].capitalize() + 's')}")
        else:
            self.words.text = typed

    def _at_an_hour(self, lead: str, made: str) -> None:
        found = self.words.take(rf"{lead}(?:late )?(?:(?:in|during) the (?P<part>morning|afternoon|evening|night)s?|at (?P<night>night)(?:time)?|(?P<after>after|before|past) (?P<hour>\d{{1,2}}) ?(?P<half>am|pm))")
        if not found:
            return
        if part := found["part"] or found["night"]:
            self.add(self.kind.when, "hours", _HOURS[part], f"{made} {'at night' if part == 'night' else f'in the {part}'}")
            return
        hour = int(found["hour"]) % 12 + (12 if found["half"] == "pm" else 0)
        self.add(self.kind.when, "hours", (0, hour) if found["after"] == "before" else (hour, 24), f"{made} {found['after']} {found['hour']}{found['half']}")

    def _spelt(self) -> None:
        """"Whose title starts with L", "ending in s"."""
        found = self.words.take(r"(?:whose |with (?:an? )?|that |which )?(?:(?:titles?|names?) )?(?:that |which )?(?P<way>start|begin|end)(?:s|ing)? (?:with|in|on) (?:the )?(?:letter |word )?\"?(?P<what>[\w'-]+)\"?")
        if found:
            ends = found["way"] == "end"
            self.add("_title", "ends" if ends else "starts", found["what"], f"that {found['way']} with {found['what'].upper() if len(found['what']) == 1 else found['what']}")

    def _dates(self) -> None:
        """Each time phrase, held against the date its verb names: "due next week", "finished in May", else the kind's own."""
        if self.before and (moved := self.words.take(_BEFORE_THAT)):
            self._moved(moved)
        for start, end, typed in reversed(recognise_windows.find(self.words.text)):
            lead = self.words.text[:start]
            key = self._dated_by(lead)
            phrase = self._ahead_of(key, typed)
            if (side := _SIDE.search(lead)) and (side.lastgroup != "until" or side[0] != "by " or key == self._due()):
                lead, phrase = f"{lead[:side.start()]}", f"{side.lastgroup} {phrase}"
            said_by = bool(side) and side[0].startswith("by ")
            if (span := self._span_of(key, phrase, lead)) is None:
                continue
            if key in _IDLE and (idle := re.search(rf"\b(?:that |which )?(?:(?:i )?(?:have|did) not |have not been |not |never )(?:i |been )?(?:{_VERBS[key]})(?: for| in)? $", lead)):
                self.words.text = f"{lead[:idle.start()]} | {self.words.text[end:]}"
                self.add(key, "idle", (self._idle_from(key, typed, phrase, span[0]), span[1]), f"not {_IDLE[key]} {_days_said(phrase, span[0], self.book.now.date())}")
                continue
            verb = re.search(rf"\b(?:(?:that |which )?(?:are |is |were |was |i |fall(?:s|ing)? )*(?:{self._verbs(key)}) (?:by |on |in |for |during |from )?|(?:from|in|on|by|for|during) )$", lead)
            self.words.text = f"{lead[:verb.start()] if verb else lead} | {self.words.text[end:]}"
            said = _days_said(phrase, span[0], self.book.now.date(), from_stays=self.kind.key == "note")
            if key == "birthday":
                self.add(key, "month", (span[0], span[1]), f"with a birthday {said}")
                continue
            told = {"due_at": "due ", "target_date": "due ", "done_at": "finished ", "updated_at": "changed ", "last_opened_at": "last opened ", "used_on": "used "}.get(key, _MADE.get(self.kind.key, "made") + " ")
            self.add(key, "within", (span[0], span[1]), told + (said.replace("until ", "by ", 1) if said_by else said))

    def _ahead_of(self, key: str, phrase: str) -> str:
        """ "Due this week" asked at its end is the seven days ahead, and said as such (L-chat-484)."""
        return "the next seven days" if phrase == "this week" and key == self._due() and self.book.now.weekday() > 4 else phrase

    def _idle_from(self, key: str, typed: str, phrase: str, first: date) -> date:
        """ "Not touched since August": last touched in August or before, so the days counted start when August ends."""
        if not phrase.startswith("since "):
            return first
        named = self._span_of(key, self._ahead_of(key, typed.removeprefix("since ")), "")
        return named[1] + timedelta(days=1) if named and named[1] < self.book.now.date() else first

    def _span_of(self, key: str, phrase: str, lead: str) -> tuple[date, date] | None:
        """The days a phrase is, of the date it is held against, or None where it says nothing of one."""
        one = self.fields.get(key)
        if one is None or one.type != "date" and key not in ("birthday", "used_on") or phrase in ("recently", "lately") and lead.endswith("most "):
            return None
        ahead = key == self._due()
        span = recognise_windows.span(phrase, self.book.now.date(), "future" if ahead else "past")
        if span is None and phrase.startswith("after "):  # nothing is, and that is the answer
            return next(((s[0], s[1]) for s in [recognise_windows.span(phrase, self.book.now.date(), "future")] if s), None)
        #: Nothing has been made on a day still to come: "how many notes will I write next month" is not a count.
        return None if span is None or key in _PAST and span[0] > self.book.now.date() else (span[0], span[1])

    def _verbs(self, key: str) -> str:
        return _VERBS.get("due" if key in ("due_at", "target_date") else key, "born|birthdays?(?: is| are)?|has a birthday")

    def _dated_by(self, lead: str) -> str:
        near = " ".join(lead.replace("|", " ").split()[-6:])
        due = self._due()
        if "birthday" in self.fields and re.search(r"\b(?:birthdays?|born)\b", self.words.text):
            self.words.take(r"(?:whose |has a |have a )?birthdays?(?: is| are| fall| falls)?")
            return "birthday"
        for key in ("done_at", "updated_at", "last_opened_at", "used_on"):
            if key in self.fields and query_layout.kept(rf"\b(?:{_VERBS[key]})\b").search(near):
                return key
        if due and re.search(r"\b(?:made?|make|created?|wrote|written|added?|set(?! for))\b", near):
            return "created_at"
        return due if due and (self.kind.when == due or re.search(r"\b(?:due|deadline|target|ends?|finish(?:es)?)\b", near)) else self.kind.when

    def _moved(self, found: re.Match[str]) -> None:
        """"And the week before": the window asked of last, moved along by one."""
        assert self.before is not None
        held = next((c for c in self.before.conds if c.op == "within"), None)
        if held is None:
            return
        unit = found["unit"] or found["unit2"]
        way = 1 if (found["way"] or found["other"]) in ("after", "following", "next") else -1
        first, last = held.value  # type: ignore[misc]
        if unit in ("day", "week"):
            by = timedelta(days=(1 if unit == "day" else 7) * way)
            first, last = (first + by, last + by) if unit == "week" or first == last else (first - timedelta(days=1), first - timedelta(days=1))
        else:
            month = first.year * 12 + first.month - 1 + (1 if unit == "month" else 12) * way
            first = date(month // 12, month % 12 + 1, 1) if unit == "month" else date(first.year + way, 1, 1)
            after = date(first.year + (first.month == 12), first.month % 12 + 1, 1) if unit == "month" else date(first.year + 1, 1, 1)
            last = after - timedelta(days=1)
        self.add(held.key, "within", (first, last), f"{held.said.split(' ')[0]} {_run_of_days(first, last, self.book.now.year)}")

    def _flags(self) -> None:
        self._finished_late()
        for pattern, need, said, first in _FLAGS:
            name, _, want = need.partition(":")
            key = self._flag_of(name)
            if not key:
                continue
            taken = self.words.take(rf"(?:that |which )?(?:are |is )?(?:{pattern})" if name == "due" else rf"(?:that |which )?(?:i )?(?:are |is |have (?:i |been )?)?(?:{pattern})")
            if taken and (key != "done" or not any(c.key == "done" for c in self.conds)):
                self.add(key, {"yes": "true", "no": "false"}.get(want, want), None, said, first=first)
        for key in ("priority", "recurring", "term"):
            if key in self.fields and (known := self.book.values(self.kind.key, key)):
                self._graded(key, known)

    def _finished_late(self) -> None:
        if "done_at" in self.fields and self._due() and (found := self.words.take(r"(?:that |which )?(?:were |was |i )?(?:done|finished|completed|ticked off|finish|complete|achieved|reached)(?: them)? (?P<how>late|on time|in time|early)")):
            late = found["how"] == "late"
            self.add("done", "true", None, "finished", first=True)
            self.add("done_at", "after" if late else "by", self._due(), "after they were due" if late else "on time")

    def _flag_of(self, name: str) -> str:
        """The field a flag is held in here, or nothing where these things have no such field."""
        if name == "due":
            return self._due()
        return name if (self.kind.key in ("reminder", "goal") if name == "done" else name in self.fields) else ""

    def _graded(self, key: str, known: dict[str, str]) -> None:
        """"High priority", "urgent", "weekly", "long term"."""
        ranked = key == "priority"
        found = self.words.take(rf"(?P<what>{_any_of({**known, 'top': 'high', 'highest': 'high', 'urgent': 'high'} if ranked else known)})(?:[- ](?:priority|term))?")
        value = known.get(found["what"], "high" if ranked else "") if found else ""
        if value:
            self.add(key, "is", value, f"{value} priority" if ranked else value, first=True)

    def _negated(self) -> None:
        """"not in Work", "outside the Garden category", "other than bread"."""
        for key in ("category", "tags", "space", "group_name", "folder"):
            if key in self.fields and (found := self._value_run(r"(?:(?:that |which )?(?:are |is )?not (?:filed )?(?:in|under|from)|outside(?: of)?|excluding|except(?: for)?|other than|apart from|but not(?: in)?) ", key)):
                self._valued_as(key, found["what"], True, "tagged" if key == "tags" else "in")

    def _placed(self) -> None:
        """"in Reading", "from the Studio space", "under Travel"."""
        for key in ("category", "group_name", "folder", "space", "tags"):
            if key not in self.fields:
                continue
            word = _any_of(self.fields[key].called)
            if found := self._value_run(rf"(?:(?:are |is )?(?:filed )?(?:in|from|under|inside|within|into|for|to|of|on)(?: the| my)?(?: {word})? )", key):
                self._valued_as(key, found["what"], False, "tagged" if key == "tags" else "in")
            elif self.unknown is None and (missed := re.search(rf"\b(?:in|from|under) (?:the |my )?(?P<what>[\w'-]+(?: [\w'-]+)?) {word}(?![\w-])", self.words.text)):
                if missed["what"].split()[-1] not in ("a", "an", "any", "each", "every", "which", "what", "the", "no", "same", "by", "per"):
                    self.unknown = (key, missed["what"])

    def _says(self) -> None:
        if not any(k in self.fields for k in ("words", "title", "description", "url")) and self.kind.key != "reminder":
            return
        if "url" in self.fields and (site := self.words.take(r"(?:saved )?(?:from|on|at) (?P<what>[\w-]+(?:\.[\w-]+)+)")):
            self.add("", "says", site["what"], f"from {site['what']}")
        if self.kind.key == "contact" and (place := self.words.take(r"(?:who |that )?work(?:s|ing)? (?:at|for|with|in|on) (?P<what>[\w'-]+(?: [\w'-]+)?)\W*$")):
            self.add("", "says", place["what"], f"at {place['what'].capitalize()}")
        if found := _SAYS.search(self.words.text):
            what = re.split(r"\s*\||\s+(?:with|in|from|that|which|and which|did i|do i|have i|i have|i wrote|made|written|by month|by category|per)\b", found["what"])[0].strip(" ,'\"")
            what = re.sub(r"^(?:the|my|a|an)\s+|\s+(?:did|do|does|have|has|had|was|were|is|are)$", "", what)
            if what in ("most", "more", "least", "the most", "more often"):
                self.words.text += " subject"  # "what do I write about most" asks for the subject: no word is said to look for
            elif not all(w in _FILLER for w in what.split()):
                self._says_word(found, what)

    def _says_word(self, found: re.Match[str], what: str) -> None:
        lead = found.group(0)[: found.start("what") - found.start()]
        on = _ABOUT.search(lead)
        self.words.take(re.compile(re.escape(lead) + r"(?:the |my |an? )?" + re.escape(what)))
        no = bool(found["not"]) or bool(re.search(r"\bnot\b\W*$", self.words.text[: found.start()]))
        if on and "category" in self.fields and what in self.book.values(self.kind.key, "category"):
            self._valued_as("category", what, no, "in")
        elif on:
            self.add("about", "silent" if no else "says", what, f"{'not ' if no else ''}about {what}")
        else:
            self.add("", "silent" if no else "says", what, f"that {'do not ' if no else ''}mention {what}")

    def _group(self) -> None:
        #: "Show me every tag I have" is all of them, and not a split by tag.
        self.words.take(_ALL_OF)
        called = self._groupable()
        kind = next((k for k in ("mime", "file_type", "link_type") if k in self.fields), "")
        if kind and self.words.take(r"(?:what|which)(?: different)? (?:kinds?|types?|sorts?|formats?) of"):
            self.plan = replace(self.plan, group=kind)
        self.words.take(query_layout.kept(r"^(?:split|group|break|sort|divide)(?: up)? (?=.* (?:by|into|per)\b)"))
        if not _AVERAGE.search(self.words.text) and self.words.take(rf"{_PER} {_any_of(self.kind.called)}(?: (?:have|has|got|hold|holds|contains?))?"):
            self.plan, self.named = replace(self.plan, group="each"), True
        if found := self.words.take(rf"(?:{_PER}|(?:which|what) (?=(?:day of the week|weekday|month|year|day)\b(?! (?:is|are)\b)))(?: |(?<= ))(?P<what>{_any_of(_GRAINS)})(?: (?:of|in|over|during) (?:the|that|this) \w+)?"):
            #: "What day do I write the most" is a day of the week; "what day did I" is one day.
            habit = found["what"] == "day" and re.search(r"\bdo i\b", self.words.text)
            self.plan = replace(self.plan, group=f"{'weekday' if habit else _GRAINS[found['what']]}:{self.kind.when}")
        elif found := self.words.take(rf"(?:which|what) (?P<what>{_any_of(called)}) (?:has|have|holds?|gets?|got|with)(?= (?:the |my )?(?:very )?(?:most|fewest|least)\b)"):
            self.plan = replace(self.plan, group=called[found["what"]].key)
        elif found := self.words.take(rf"{_PER} (?P<what>{_any_of(called)})(?: (?:do i have|have|has|is there|are there|got|hold|holds|contain))?"):
            self.plan = replace(self.plan, group=called[found["what"]].key)
        elif found := self.words.take(r"(?P<what>monthly|weekly|yearly|daily)"):
            self.plan = replace(self.plan, group=f"{_GRAINS[found['what']]}:{self.kind.when}")

    def _groupable(self) -> dict[str, Field]:
        called = {**self._called("text", "names"), **{w: self.fields[k] for k in ("mime", "file_type") if k in self.fields for w in ("type", "types", "kind", "format", "language")}}
        return {w: f for w, f in called.items() if f.key != "title" or self.kind.key == "tag"}

    def _holding(self) -> None:
        """"with attachments", "saved from the web", "which have a pdf"."""
        if "source_url" in self.fields and self.words.take(r"(?:that (?:are|were) |which (?:are|were) )?(?:saved|clipped|captured|taken|copied|came|come|coming|imported|grabbed)?(?: |(?<!\w))(?:from|off) (?:the |a )?(?:web(?:site|sites| pages?)?|internet|online)"):
            self.add("source_url", "has", None, "saved from the web")
        called = {w: f for w, f in self._called().items() if f.type != "date" or f.key in ("target_date", "end_at", "birthday")}
        homes = {w: f for w, f in called.items() if f.key in ("folder", "category", "group_name", "note")}
        if homes and (found := self.words.take(rf"(?:(?:that |which )?(?:are |is )?(?:filed |kept |put |attached )?(?:in|on|to|under) (?:an?|any|some)) (?P<what>{_any_of(homes)})")):
            one = homes[found["what"]]
            self.add(one.key, "has", None, f"{'on' if one.key == 'note' else 'in'} a {one.called[0]}")
        if found := self.words.take(rf"{_HOLD} (?P<what>{_any_of(called)})(?: (?:attached|on (?:them|it)|for|set|in (?:them|it)|attached to (?:them|it)))?(?! (?:most|least)\b)"):
            self._holds(called[found["what"]], found["what"])
        self._held_kind(called)

    def _held_kind(self, called: dict[str, Field]) -> None:
        """"todo notes", "photo notes": what they hold, said before the noun, unless it is a tag's or a category's own name."""
        own = {name for key in ("tags", "category") if key in self.fields for name in self._names_alone(key)}
        held = [w for w, f in called.items() if f.type in ("number", "names") and f.key != self.kind.size and w not in own and w not in self.kind.called]
        if held and (found := self.words.take(rf"(?<!most )(?<!least )(?<!fewest )(?<!many )(?<!many more )(?<!more )(?<!well )(?P<what>{_any_of(held)})(?= {_any_of(self.kind.called)}(?! (?:have|has|do|did|are|is|hold|per|each)\b))")):
            self._holds(called[found["what"]], found["what"])

    def _holds(self, one: Field, said: str) -> None:
        name = one.called[0]
        if one.key == self.kind.size and re.search(r"\bhow (?:many|much|long)\b", self.words.text.partition("|")[0]):
            self.words.text += f" {said}"
        elif one.type == "names" and one.key not in ("phone", "email", "address") and name.split()[0].endswith("s"):
            self.add(one.key, "has", None, f"with {name}")
        else:
            self.add(one.key, "has", None, f"with {'an' if name[0] in 'aeiou' else 'a'} {name}")

    def _average(self) -> None:
        if self.words.take(r"(?:the )?(?:median|middle)"):
            self.plan = replace(self.plan, agg="median")
        elif self.words.take(_AVERAGE):
            self.plan = replace(self.plan, agg="average")
            if found := self.words.take(rf"(?:per|a|each|for each|in (?:a|each)|for (?:a|an)) (?:{_any_of(self.kind.called)})"):
                self.named = bool(found)

    def _measured(self, said: str = "") -> Field | None:
        """The counted field the words left name ("cards", "opened", "words")."""
        called = self._called("number", "bytes", "ms", "names")
        own = {w for w in self.kind.called}
        found = self.words.take(rf"(?P<what>{_any_of(w for w in called if w not in own or w in ('words', 'steps', 'messages'))})") if called else None
        if not found:
            return None
        one = called[found["what"]]
        if one.type == "bytes":  # "how much space do my files take up"
            self.words.take(r"(?:tak(?:e|es|ing)|us(?:e|es|ing)|occup(?:y|ies|ying))(?: up)?")
        elif one.key == "messages":
            self.words.take(r"(?:have |did )?(?:i )?sen[dt]")
        self.words.take(_any_of(w for w in one.called if w not in own))  # "how many times have I opened": one measure, said twice
        return one

    def _sorted(self, key: str, down: bool, limit: int | None = 1, tells: tuple[str, ...] = ()) -> bool:
        self.plan = replace(self.plan, sort=key, down=down, limit=limit or self.plan.limit, tells=tells or self.plan.tells)
        return True

    def _ends(self) -> None:
        """"longest", "the 3 newest", "second oldest", "most linked", "least used", "due soonest"."""
        if self.plan.sort:  # "oldest first" (`_laid_out`)
            return
        for step in (self._last_time, self._next_birthday, self._ago, self._in_order, self._due_ends, self._superlative):
            if step():
                return
        if found := self.words.take(rf"(?:sort(?:ed)?|order(?:ed)?|ranked?)(?: them)? (?:by|on) (?P<what>{_any_of(self._called())})"):
            one = self._called()[found["what"]]
            self._sorted(one.key, one.counted or one.type == "date", None)

    def _last_time(self) -> bool:
        found = self.words.take(rf"(?:when did i last|when was the last time i|(?:the )?last time i) (?:{_VERBS['created_at']}|make|create|add|save|record|upload|attach|start)(?: an?| any)?")
        return bool(found) and self._sorted("created_at", True)

    def _next_birthday(self) -> bool:
        """ "Whose birthday is next" is one person; "any birthdays coming up" and "list birthdays" are all of them, the next first."""
        held = {c.op for c in self.conds if c.key == "birthday"}
        if "birthday" not in self.fields or not (held == {"has"} or not held and re.search(r"\bbirthdays?\b", self.words.text)):
            return False
        soon = self.words.take(r"(?:is |are )?(?:the )?(?P<ends>next|soonest|coming up|upcoming|closest|nearest|soon)(?: up)?")
        many = re.search(r"\bbirthdays\b", self.words.text) or soon and soon["ends"] in ("coming up", "upcoming", "soon")
        if not soon and not many:
            return False
        self.words.take(r"(?:whose |has a |have a |is it |the )?(?:anyone(?:'?s)? |any ?body(?:'?s)? )?birthdays?(?: is| are| comes?)?")
        self.named = True
        if not many:
            return self._sorted("next_birthday", False, tells=("birthday",))
        if not held:
            self.add("birthday", "has", None, "with a birthday")
        return self._sorted("next_birthday", False, None)

    def _ago(self) -> bool:
        """"How old is", "how long since": told as time gone by, of the last one where that is what is asked."""
        if not self.words.take(r"how old (?:is|are)|how (?:long|many days) (?:ago )?(?:(?:is|has) it (?:been )?since|since|ago)(?: was| is| did i| i)?(?: last)?"):
            return False
        self.plan = replace(self.plan, tells=("ago",))
        if re.search(r"\b(?:first|oldest|last|newest|latest)\b", self.words.text) or not re.search(r"\b(?:last|since)\b", self.words.taken[-1]):
            return False
        self.words.take(_VERBS["created_at"])
        return self._sorted("created_at" if self._due() else self.kind.when, True)

    def _in_order(self) -> bool:
        if self.words.take(r"(?:sort(?:ed)? |order(?:ed)? |listed )?(?:in )?(?:alphabetical(?:ly)?(?: order)?|a ?(?:to|-) ?z|by (?:name|title))(?: order)?"):
            return self._sorted("_title", False, None)
        if self.words.take(r"(?:(?:sort(?:ed)?|order(?:ed)?|listed)(?: them)? )?by date(?: (?:made|written|created))?(?: ascending)?(?=\W*$)|in (?:date|chronological) order"):
            return self._sorted("created_at", False, None)
        return False

    def _due_ends(self) -> bool:
        due = self._due()
        if not due:
            return False
        #: "Which reminder did I make first" is of the day it was made, not of the day it is due.
        nouns = _any_of(self.kind.called)
        if found := self.words.take(rf"(?:the |my )*(?:(?P<end>newest|latest|last|most recent|first|oldest|earliest)(?: (?P<n>{_NUM}))?)(?= (?:{nouns}) (?:that )?(?:i|i have) (?:{_VERBS['created_at']})\b)"):
            return self._sorted("created_at", found["end"] not in ("first", "oldest", "earliest"), int(_amount(found["n"])) if found["n"] else 1)
        if found := self.words.take(rf"(?:did i |i )?(?:{_VERBS['created_at']}|make|create|add|set)(?: up)? (?P<end>first|last)"):
            return self._sorted("created_at", found["end"] == "last")
        if self.words.take(r"(?:is |are )?(?:the )?(?:closest|nearest) to (?:its |the |their |being )?(?:deadline|due(?: date)?|end(?: date)?|finish(?:ing)?|target(?: date)?)|(?:is |are )?(?:due )?(?:the )?(?:soonest|next|first due|due first|coming up next|up next|next up)(?: (?:on|in|due))?"):
            if not self.conds:
                self.add(due, "ahead", None, "still to come")
            return self._sorted(due, False)
        late = any(c.op == "late" for c in self.conds)
        return late and bool(self.words.take(r"(?:the )?(?:most|longest)")) and self._sorted(due, False)

    def _superlative(self) -> bool:
        for words, down, what in _ENDS:
            found = self.words.take(rf"(?:the |my )?(?:(?P<nth>{'|'.join(_NTH)}) )?(?:(?P<n>{_NUM}) )?(?:{words})(?: (?P<n2>{_NUM}))?(?! (?:week|month|year|day)\b)")
            if found:
                n = _amount(found["n"] or found["n2"] or "")
                key = self._ranked_by(what) or self.kind.when
                self.plan = replace(self.plan, sort=key, down=down, limit=int(n) if n else self._how_many_first(what, found[0]), skip=_NTH.get(found["nth"] or "", 0), measure="" if what == "when" else key)
                return True
        return False

    def _how_many_first(self, what: str, end: str) -> int:
        """ "Which tags do I use most", "my newest notes", "which notes are the longest" are of a few of them, "which tag" of one."""
        many, end = re.escape(self.kind.many), re.escape(end.strip())
        if query_layout.kept(rf"\b{end} (?:\w+ )?{many}\b|\b(?:which|what) (?:\w+ )?{many} (?:are|were) {end}\b").search(self.asked):
            return _A_FEW
        return _A_FEW if what == "count" and query_layout.kept(rf"\b(?:which|what) {many}\b|\bmy (?:\w+ ){{0,2}}{many}\W*$").search(self.asked) else 1

    def _ranked_by(self, what: str) -> str:
        """The field "longest", "newest" or "most" puts the rows in order by."""
        if what == "when":
            return self.kind.when
        measures = self._called("number", "bytes", "ms", "names")
        if by := self.words.take(rf"(?:by|in|for|of) (?P<what>{_any_of(measures)})"):
            return measures[by["what"]].key
        one = self._measured() if what == "count" else None
        return one.key if one else self.kind.size

    def _nouns(self) -> None:
        for part in self.kind.parts:
            if self.words.take(_any_of(part.called)):
                self.plan, self.named = replace(self.plan, part=part), True
        #: A code file is a document, and is called a file.
        while self.words.take(_any_of([*self.kind.called, *(("file", "files") if self.kind.key == "document" else ())])):
            self.named = True

    def _valued(self) -> None:
        """A value standing by itself: "garden notes", "work", "python files"."""
        held = {c.key for c in self.conds}
        for key in ("category", "tags", "group_name", "folder", "space", "file_type", "mime", "link_type", "location"):
            if key not in self.fields or key in held:
                continue
            known = self._names_alone(key)
            #: "Tagged running or health" with no tag health: the second is no place to be in as well as the first.
            if known and self.conds and query_layout.kept(rf"\bor (?:the )?(?:{_any_of(known)})").search(self.words.text):
                continue
            if known and (found := self._value_run("", key)):
                self._valued_as(key, found["what"], False, {"tags": "tagged", "file_type": "of type", "mime": "of type", "location": "at"}.get(key, "in"))
        if self.kind.key == "document" and not any(c.key == "file_type" for c in self.conds):
            self._in_language()

    def _names_alone(self, key: str) -> dict[str, str]:
        """The values that name themselves with no word before them: not a letter, nor a tag called "the"."""
        return {k: v for k, v in self.book.values(self.kind.key, key).items() if len(k) > 1 and (k not in _FILLER or key == "category")}

    def _in_language(self) -> None:
        from tessellate.core import filetypes

        for word in self.words.left():
            if (kind := _language(word)) and filetypes.is_code(kind):
                self.words.take(re.escape(word))
                self.add("file_type", "is", kind, f"in {word.capitalize()}")

    def _figures(self) -> None:
        """What the figure is: rows counted, a measure added up or averaged, or one kept from the noun ("how long")."""
        plan = self.plan
        writing = re.search(rf"\b(?:{_VERBS['created_at']}|{_HOLDING} (?:a )?notes?)\b", self.asked)
        if writing and (days := self.words.take(_DAYS_ASKED)):
            #: "... days have notes", "... did i add a note": the notes the days are of, not words of their own.
            self.words.take(rf"{_HOLDING}(?: a)?(?: notes?)?|(?:a )?(?:notes?|something|anything)")
            which = days["which"]
            self.plan = replace(plan, agg="days", tells=(which,) if which else ())
            return
        if plan.agg in ("average", "median"):
            one = self._measured()
            self.words.take(r"(?:length|size)")
            self.words.take(r"(?:number of|how many|how much|how long|how big)")
            self.plan = replace(plan, measure=one.key if one else self.kind.size)
        elif not self._how_long():
            self._added()

    def _how_long(self) -> bool:
        if not self.kind.size or not re.search(r"\bhow (?:long|big|large)\b", self.words.text):
            return False
        self.words.take(r"how (?:long|big|large)")
        #: "How long is my note": one of them, and which was not said: each with its own length.
        one = rf"\bhow (?:long|big|large) (?:is|was) (?:the|my|that) (?:{_any_of(w for w in self.kind.called if not w.endswith('s'))})\W*$"
        if not self.plan.sort and not re.search(one, self.asked):
            self.plan = replace(self.plan, agg="sum", measure=self.kind.size)
            self.words.take(_SUM)
        return True

    def _how_many(self) -> bool:
        """Whether only the number is asked for: "what boards do I have and how many" asks for both, which the list says."""
        return bool(_COUNT.search(self.words.text)) and not re.search(r"\band how many\W*$", self.asked)

    def _added(self) -> None:
        plan, many = self.plan, self._how_many()
        ranked = bool(plan.sort) and not plan.group
        size = self.fields.get(self.kind.size)
        if (many or _SUM.search(self.words.text)) and not ranked and (one := self._measured()) is not None:
            self.plan = replace(plan, agg="sum", measure=one.key)
        elif not plan.sort and size and size.type in ("bytes", "ms") and re.search(r"\bhow much\b", self.words.text):
            self.plan = replace(plan, agg="sum", measure=self.kind.size)  # "how much audio have I recorded"
        elif many and not ranked:
            self.plan = replace(plan, agg="count", measure="" if plan.sort else plan.measure)
        self.words.take(_COUNT)
        self.words.take(_SUM)
        self.words.take(_SUM)
        if self.plan.group and not self.plan.agg:
            self._shared_out()

    def _shared_out(self) -> None:
        one = self._measured()
        self.plan = replace(self.plan, agg="sum" if one else "count", measure=one.key if one else "")

    def _rest(self) -> None:
        """What is left names no condition: a field to show beside each ("and their phone numbers")."""
        if found := self.words.take(rf"(?:and|with|including|along with|plus) (?:their|its|the|what) (?P<what>{_any_of(self._called())})"):
            self.plan = replace(self.plan, tells=(self._called()[found["what"]].key,))
        for name in ("created_at", self.kind.when, "updated_at"):
            if name in self.fields:
                self.words.take(_any_of(w for w in self.fields[name].called if w not in ("age",)))
        self.plan = replace(self.plan, conds=tuple(self.conds))


def _language(word: str) -> str:
    """The file type a language's name stands for ("python" is py)."""
    named = {"python": "py", "javascript": "js", "typescript": "ts", "markdown": "md", "ruby": "rb", "rust": "rs", "shell": "sh", "bash": "sh", "yaml": "yml", "golang": "go"}
    return named.get(word, word if word in ("js", "py", "ts", "css", "html", "json", "sql", "java", "c", "go", "rs", "sh", "rb") else "")


# --- which kind, and is it one of these at all
_PEOPLE = re.compile(r"\b(?:who|whose|whom|anyone|people|person|somebody|someone)\b")

#: "Make flashcards", "show me how to make flashcards": a set to be made or studied, and none to be counted.
_TO_BE_MADE = re.compile(r"^\W*(?:(?:can you|could you|please) )?(?:make|create|generate|write|build|study|start)\b|\bhow (?:do i|to|can i)\b")
_NAMED_IN_NOTES = re.compile(r"\b(?:my|the) notes\b|\bmention")


#: "What did I write about revision": the word after "about" is the subject of the notes, not a kind of thing kept.
_SUBJECT = re.compile(r"(\b(?:write|wrote|written|jot(?:ted)?(?: down)?|say|said|notes?|anything|something|know) about )((?:flash |review )?\w+)")


def _words_of(kind: Kind, text: str) -> list[str]:
    """The words that name this kind in this question, none where it cannot be the one asked of."""
    if kind.key == "flashcard" and _TO_BE_MADE.search(text):
        return []
    #: "People" are a contact's unless the notes are what is asked of: "how many people are in my notes".
    parts = kind.parts if kind.key != "entity" or _NAMED_IN_NOTES.search(text) else ()
    return [*kind.called, *(w for p in parts for w in p.called)]


def _kinds_said(text: str) -> list[tuple[int, str]]:
    """The kinds whose noun is said, in the order they are."""
    found = []
    text = _SUBJECT.sub(lambda hit: hit[0] if hit[2] in ("my", "the", "our") else hit[1] + "_" * len(hit[2]), text)
    for at, kind in enumerate(KINDS.values()):
        words = _words_of(kind, text)
        if words and (hit := _word(_any_of(words)).search(text)):
            found.append((hit.start() * 100 + at, kind.key))
    if re.search(r"\bfiles?\b", text):
        found.append((99_999, "document"))
    if _PEOPLE.search(text) or re.search(r"\bbirthdays\b|\b(?:next|upcoming|soonest) birthday\b|\bbirthday (?:is )?(?:next|soon|coming up)\b", text):
        found.append((99_998, "contact"))
    if re.search(r"\bbookmarked\b", text):
        found.append((99_997, "bookmark"))
    if not found and (hit := re.search(r"\b(?:write|wrote|written|jot(?:ted)?|writing)\b", text)):
        found.append((hit.start() * 100, "note"))
    if not found and (hit := re.search(r"\bdue\b", text)):
        found.append((hit.start() * 100, "reminder"))
    return sorted(found)


_EACH = re.compile(rf"\b{_PER} (?P<what>[\w -]+)$")


#: "Every tag I have", "show me each category": all of them, and not something counted per tag.
_ALL_OF = re.compile(rf"^\W*(?:(?:can you |please )?(?:show|list|give|name)(?: me)? )?(?:every|each)(?= {_any_of(w for k in KINDS.values() for w in k.called)}(?! (?:has|have|does|how|what)\b))")


def _in_turn(text: str, said: list[str]) -> list[str]:
    """The kinds to try, in order. In "tags per note" the average is of notes; "words per category" and "which are not in a
    category" name only the place of a thing, which is a note where nothing else is said."""
    text = _ALL_OF.sub("", text)
    if len(said) > 1 and _AVERAGE.search(text) and (_EACH.search(text) or re.search(r"\bnumber of \w+ (?:of|in)\b", text)):
        said = [*said[1:], said[0]]
    return ["note", *said] if said and set(said) <= {"tag", "category", "space"} and (_EACH.search(text) or query_layout.kept(rf"\b{_LACK} |\bnot in\b").search(text)) else said


def _best(text: str, book: Book, keys: Iterable[str], before: Plan | None = None) -> tuple[_Reading | None, list[_Reading]]:
    """The first kind the whole question is understood of, and every reading tried."""
    tried = []
    for key in dict.fromkeys(keys):
        one = _Reading(text, KINDS[key], book, before)
        one.read()
        tried.append(one)
        if not one.words.left() and one.unknown is None:
            return one, tried
    return None, tried


_SHAPED = re.compile(r"\bhow many\b|\bhow much\b|\baverage\b|\bavg\b|\bnumber of\b|\b(?:list|show(?: me)?|which|what|any)\b.*\b(?:with(?:out)?|no|never|not|missing|lacking|most|least|tagged|have|has|over|under|more than|fewer than)\b|^(?:\w+ ){0,2}(?:notes|files|bookmarks|reminders|documents|docs|boards|recordings|contacts|goals|chats) (?:i (?:have )?)?(?:never|not|by|per|with|without|tagged|in|over|under)\b|\b(?:longest|shortest|biggest|smallest|oldest|newest)\b")


def _respelled(text: str, book: Book) -> str:
    """Slips put right against this reader's own words and the notebook's names, only where the question as typed was not read."""
    known = _vocabulary(book)
    out = []
    for word in text.split():
        bare = word.strip(",'\"")
        if bare in known or bare in _FILLER or not bare.isalpha() or len(bare) < 2:
            out.append(word)
            continue
        #: A word as it should be is a word not understood: "at night" is not "at right".
        if bare not in question_noise.SLANG and spelling.is_word(bare, frozenset(), strict=True):
            out.append(word)
            continue
        slang = question_noise.SLANG.get(bare)
        out.append(slang if slang and all(w in known or w in _FILLER for w in slang.split()) else question_noise.nearest(bare, known, english=False) or word)
    return " ".join(out)


def _vocabulary(book: Book) -> frozenset[str]:
    def made() -> frozenset[str]:
        words = set("how many longest shortest oldest newest biggest smallest average total missing without tagged untagged untitled overdue unread pinned finished open category linked attached".split()) | (_FILLER - {"i", "a"})
        for kind in KINDS.values():
            words |= {w for said in (*kind.called, *(c for f in book.fields(kind.key).values() for c in f.called)) for w in said.split() if len(w) > 2}
        for key in ("category", "tags", "space"):
            words |= {w for name in book.known(key) for w in name.lower().split() if len(w) > 2}
        return frozenset(words)

    return book.once("vocabulary", made)  # type: ignore[return-value]


def _enough(one: _Reading, text: str, said: bool) -> bool:
    """A question in which no kind was named says something only one of these kinds has: "whats overdue", "any untitled"."""
    plan = one.plan
    if one.kind.key == "contact" and not one.named and _nobody_asked(plan, text):
        return False
    if said:
        return plan != Plan(plan.kind) or bool(re.search(r"\b(?:list|show|what|which|all|my|every|see|give|who|where|how long|how big)\b", text)) or len(text.split()) <= 3
    #: "What do I need to read" names no bookmark: "unread" does.
    if any(c.key == "is_read" for c in plan.conds) and not re.search(r"\bunread\b|\bread (?:already|yet)\b|\bnot (?:yet )?(?:been )?(?:read|opened)\b", text):
        return False
    #: "How long is it" after a trip was told is of the trip, and not of every note there is.
    measured = bool(plan.measure and plan.agg) and not re.match(r"^(?:and |so |but )*how (?:long|big)\b", text)
    return any(c.op in ("lacks", "late", "true", "false") for c in plan.conds) and len(text.split()) <= 10 or measured


def _nobody_asked(plan: Plan, text: str) -> bool:
    """"Who am I going with" names no contact and asks nothing of one; "who is coming for Christmas" gives only a day."""
    if plan.conds and all(c.op == "within" for c in plan.conds) and not query_layout.kept(rf"\b(?:{_VERBS['created_at']}|birthdays?)\b").search(text):
        return True
    return not (plan.agg or plan.sort or plan.group or plan.conds) or bool(re.search(r"\b(?:write|wrote|written|mention\w*)\b", text))


def _settled(one: _Reading, text: str) -> Plan:
    """The plan as asked, with what goes unsaid: a list of reminders or goals is of the open ones."""
    plan = one.plan
    #: How far each has come is asked of the finished ones too.
    if any(c.key == "done" for c in plan.conds) or {"progress", "status"} & {*plan.table, *plan.beside} or not _still_to_do(one.kind.key, plan, text):
        return plan
    return replace(plan, conds=(Cond("done", "false", None, "open", True), *plan.conds))


def _still_to_do(kind: str, plan: Plan, text: str) -> bool:
    said = {c.key for c in plan.conds} | {c.op for c in plan.conds}
    if "ahead" in said:
        return True
    if kind not in ("reminder", "goal") or said & {"done_at", "late"} or "status" in plan.table:
        return False
    if plan.agg and (not plan.group or _COUNT.search(text)):
        #: The reminders a person has this week are those still to do; "were due" and "did I have" are of them all.
        #: "How many reminders do I have" is of what the list of them shows.
        dated = kind == "reminder" and (plan.agg, plan.group) == ("count", "") and (not plan.conds or {"within", "due_at"} <= said)
        return dated and bool(re.search(r"\b(?:do i have|have i got|are there)\b", text))
    return plan.sort != "created_at" and not re.search(r"\b(?:every|ever|all (?:of )?(?:the )?(?:reminders|goals) (?:i|there))\b", text)


def _unread(text: str, tried: list[_Reading]) -> Unread | None:
    """What stopped the kind that came nearest."""
    near = min(tried, key=lambda r: (len(r.words.left()), tried.index(r)))
    if near.unknown is not None and len(near.words.left()) <= 2:
        key, said = near.unknown
        return Unread((said,), "value", near.plan, key)
    if not _SHAPED.search(text):
        return None
    return Unread(tuple(near.words.left()[:3]), "field", near.plan)
