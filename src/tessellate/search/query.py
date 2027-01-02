"""Reading the question before searching for it.

A question is not a query. *"What have I written in the last week about the
allotment?"* is three separate instructions, a time range, a subject, and a
verb that means nothing at all, and until now every word of it went straight
into an embedding and a `LIKE`. Two things went wrong with that, and both are
things a person notices immediately:

- **"in the last week" matched nothing and filtered nothing.** It is not a
  subject, so it dilutes the embedding; it is not a keyword anyone wrote in a
  note, so it drags the keyword search off course. Meanwhile the thing it
  actually meant, only show me notes from the last seven days, was never
  applied, so the answer came back full of notes from March.
- **The question words dominate a short query.** An embedding of "what did I
  write about beans" is meaningfully different from an embedding of "beans",
  and for a three-word subject the scaffolding is most of the sentence. The
  model is matching your phrasing rather than your subject.

So: lift the time range out and apply it as a filter, strip the scaffolding
before embedding, and leave everything else alone. Deliberately no model call, 
this runs on every question, and a round trip to *decide how to search* would
cost more than the search.

The time vocabulary is `ai/recognise.py`'s, the one reader (CHAT_PLAN
decision 46): a phrase that meant one thing in a note, another in a reminder
and a third in a question was worse than one that understood none.
"""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta

from tessellate.ai import recognise
from tessellate.ai import recognise_questions
from tessellate.core import clock
from tessellate.core.calendar_words import MONTH_ALT_LOWER
from tessellate.core.lazyre import lazy_compile
from tessellate.search.query_habits import IS_DERIVED, names_a_number, private_notice, read_shouted

#: **How much of a question anything reads** (audit 1031 AI9, HR7): the one
#: number the search, the warm, the finder routes, the next-question route and the
#: page's `QUESTION_CAP` (chat.js, a test holds them equal) all use. A 20,000
#: character query took 2,233 ms to search over 160 notes; the rest of a long
#: question is context for the model, which still gets all of it.
QUESTION_CAP = 4000

#: The filter keys `understand()` always returns, so every caller can index
#: the dict rather than `.get()` it. Named here rather than inline because
#: `search/engine.py` iterates the same list to decide which filters it knows
#: how to apply, and two copies of this list would drift.
FILTER_KEYS = ("tag", "kind", "space", "has", "is", "title")


def _empty_filters() -> dict[str, list[str]]:
    return {key: [] for key in FILTER_KEYS}


@dataclass(frozen=True)
class Understood:
    """What a question turned out to be asking for."""

    #: The question with the time phrase and the scaffolding removed, what to
    #: embed and what to match words against.
    subject: str
    #: Inclusive date bounds, or None for "whenever".
    since: date | None = None
    until: date | None = None
    #: The phrase the range came from, so the UI can say *why* it filtered.
    when_phrase: str = ""
    #: True when the question was **entirely** about time ("what did I write
    #: last week?"). There is no subject to search for, so the honest answer is
    #: every note in the range rather than a similarity ranking of noise.
    time_only: bool = False
    #: True when the time word was **vague** rather than stated, "recently",
    #: "recent". Reported, and it is a real distinction rather than a nicety:
    #:
    #:   *"I have a note with a joke in it … when I go into the ask section and
    #:   say 'jokes I have saved recently', it doesn't show. Granted I did make
    #:   it 2 weeks ago but that is still kinda recent."*
    #:
    #: "Last Tuesday" is a **constraint**: the person knows when, and a note
    #: from Wednesday is not what they asked for. "Recently" is a **lean**:
    #: nobody saying it has a boundary in mind, and whatever number this file
    #: picks for it will be wrong for somebody by a day. Turning a lean into a
    #: hard filter is how a notebook tells you it has no jokes when it has two.
    #:
    #: So a soft range still orders and still labels; it just does not exclude.
    soft: bool = False
    #: The operators of WORLD_CLASS_PLAN 5.1, as `{"tag": ["work"], …}`.
    #: Keys: `tag`, `kind`, `space`, `has`, `is`. Always present, always a
    #: list, empty when the query used no operators, so a caller can read
    #: `u.filters["tag"]` without guarding first. `before:`/`after:` are not
    #: in here: they mean the same thing as a time phrase and go to
    #: `since`/`until`, or a caller would have to apply dates two ways.
    filters: dict[str, list[str]] = field(default_factory=_empty_filters)
    #: Quoted runs, `"exact phrase"`, in the order typed. The words stay in `subject` as well: the phrase is a
    #: *requirement* on top of the words, not a replacement, and the embedding still wants the text.
    phrases: list[str] = field(default_factory=list)
    #: Words after a leading `-`. A hit containing any of these is dropped: the whole of the promise.
    excluded: list[str] = field(default_factory=list)
    any_word: bool = False  # `OR` or `|` joined the words: any of them will do (L-general-2064)
    #: Operators after a leading `-` (`-tag:work`, `-kind:document`): a hit carrying any is dropped, as `excluded`
    #: drops a word. Same keys as `filters`, always present (shell audit S50 left them out).
    without: dict[str, list[str]] = field(default_factory=_empty_filters)
    #: Sentences about what the query asked for that nothing answers: a flag or `has:` word the search does not
    #: know, or `name:` that is no operator. Reported beside the results (audit 1029 N16: `has:attachment` said nothing).
    notices: list[str] = field(default_factory=list)
    #: `cat:Work` and `category:"Home office"`, the notes filed under any of
    #: these (audit 1031 N1). Not in `filters` because the index has no
    #: category column: the engine reads them from the things themselves.
    categories: list[str] = field(default_factory=list)
    #: `-cat:Work`: notes filed under any of these are dropped, and `tags:<2`,
    #: `tags:0`, `tags:>=3`: how many tags a note carries, as `(operator, number)`.
    without_categories: list[str] = field(default_factory=list)
    tag_count: tuple[str, int] | None = None
    groups: list[str] = field(default_factory=list)  # `group:"Trip plan"`: in every group named (L-world-class-693)
    only: frozenset[int] | None = None  # the index rows its categories and properties leave, and
    drop: frozenset[int] = frozenset()  # rule out: filled in by the engine (`filed_rows.narrowed`)
    kind_said: str = ""  # "reminders" of "reminders about the boiler" typed in a box: what `filters["kind"]` was read from
    unsure: bool = False  # a bare month that may be a name or a verb ("theresa may"): a date only if no thing says the words
    inside: tuple[str, ...] = ()  # letters each title must hold, words or not: "flow" of "Workflow", when no word was found
    rest: str = ""  # what is left of the query as typed, once its operators and its days are read
    texts: bool = True  # False when only which rows match is asked, so none brings its text (`engine.matches`)

    def of_any_kind(self) -> Understood:
        """The same query without the kind its first words named."""
        tags = [tag for tag in self.filters["tag"] if not (self.kind_said.startswith("meeting") and tag == "meeting")]
        return replace(self, kind_said="", filters={**self.filters, "kind": [], "tag": tags})

    @property
    def has_range(self) -> bool:
        return self.since is not None or self.until is not None

    def names(self, kind: str, tags: str | None) -> bool:
        """Whether a thing is of the kind its first words named: a meeting is a note tagged so."""
        if not self.kind_said or kind not in self.filters["kind"]:
            return False
        return not self.kind_said.startswith("meeting") or "meeting" in (tags or "").lower()

    @property
    def letters(self) -> str:
        """What was typed, where it holds no word the index keeps ("c++", "5", "the"): looked for as it stands. Beside
        a filter or a day, words that say nothing ("notes from last week") are only the way it was put."""
        if not self.rest or search_terms(self.rest, numbers=True):
            return ""
        alone = not (self.phrases or any(self.filters.values()) or self.categories or self.groups or self.has_range or self.tag_count)
        return self.rest if alone or any(word not in STOPWORDS for word in self.rest.lower().split()) else ""

    @property
    def only_leaves_out(self) -> bool:
        """Whether there are words to leave out and nothing to look for: "-boiler", "-tag:work"."""
        out = bool(self.excluded or any(self.without.values()) or self.without_categories)
        wanted = self.subject or self.letters or self.phrases or any(self.filters.values()) or self.categories or self.groups
        return out and not (wanted or self.has_range or self.tag_count is not None)

    @property
    def has_operators(self) -> bool:
        return (
            any(self.filters.values())
            or bool(self.phrases)
            or bool(self.excluded)
            or any(self.without.values())
            or bool(self.categories)
            or bool(self.without_categories)
            or bool(self.groups)
            or self.tag_count is not None
        )


#: What "recently" means when nobody says (the rule lives with the reader).
RECENT_DAYS = recognise_questions.RECENT_DAYS


# The words a question is *made of* rather than about. Stripped before
# embedding, because for a short subject they are most of the sentence and the
# vector ends up describing the phrasing.
#
# Only ever removed from the ends of the query, never the middle: "notes on how
# to prove bread" must keep its "how", that one is the subject. A leading
# "what did I write about" is scaffolding; the same words inside a sentence may
# not be.
_SCAFFOLD = lazy_compile(
    r"^\s*(?:"
    r"what(?:'s| is| are| did| have| was| were)?|"
    r"which|show me|pull up|bring up|find( me)?|list|tell me( about)?|remind me( about)?|"
    r"can you (?:show|find|tell|list)( me)?|do i have|do i know(?: about| on| of)?|did i (?:write|save|note|say)|"
    r"have i (?:written|saved|noted|said)|i (?:wrote|saved|noted|write|save|note)|"
    r"any(?:thing)?|all (?:my|the)|my|the|about|any notes|notes|note|"
    # Pronouns and auxiliaries left behind once the phrase around them goes:
    # lifting "in the last week" out of "what notes have I saved in the last
    # week" leaves "have I saved", which is not a subject and must not become
    # one. Each is only ever stripped from the *front*, so a note about "I,
    # Claudius" keeps its words.
    r"i|have|has|had|did|do|does|was|were|been|get|got|save[ds]?|written|wrote|"
    # Connectives that a lifted phrase can leave stranded mid-sentence:
    # "anything from this month about the garden" → "from  about the garden".
    r"from|in|on|at|for|of|with|"
    # "what else do my notes say about uni": "else" and the saying verb are
    # the question's frame, never its subject (L-chat-37: the reason "by the
    # word notes").
    r"else|says?|said"
    r")\b[\s,]*",
    re.IGNORECASE,
)

#: Punctuation a question can end with, dropped along with trailing space.
_TRAILING_CHARS = " \t\r\n,.?!"


def _tidy(text: str) -> str:
    """Collapse whitespace and drop trailing punctuation. No regex, on purpose.

    This was `re.sub(r"[\\s,.?!]+$", "", re.sub(r"\\s{2,}", " ", text).strip())`
    and CodeQL was right to flag it (`py/polynomial-redos`, high): an anchored
    `[…]+$` makes the engine retry the quantifier from every position, so a
    query of many tabs costs O(n²): and this runs on text that arrives
    straight from a search box, which is as uncontrolled as input gets in this
    app.

    `str.split` and `str.rstrip` are linear, do the same job, and are easier to
    read than the pattern they replace. `split()` with no argument also folds
    newlines and tabs into the single spaces the front-anchored matcher below
    expects, which the old `\\s{2,}` did not do for a *single* stray tab.
    """
    return " ".join(text.split()).rstrip(_TRAILING_CHARS)


#: The same idea from the other end, and it was a real gap. Front-stripping
#: alone assumes the time phrase is at the end of the sentence, and it usually
#: is not: lifting "recently" out of "jokes I have saved recently" leaves
#: "jokes I have saved", and lifting "the last month" out of "jokes from the
#: last month" leaves a dangling "jokes from". Both then went to the keyword
#: search as *two* required terms and to the embedder as a sentence about
#: saving rather than about jokes.
#:
#: Only filler is taken, and only from the very end, so a real subject can
#: never be eaten: "notes about my day" keeps "day" because "day" is not in the
#: list, while "jokes I have saved" loses three words that are.
#: A set and a `split()`, not a pattern: and for the same reason `_tidy`
#: above is not one. The regex this replaces was
#: `[\s,]*\b(?:i|me|my|…)\s*$`, and CodeQL flagged it as a second
#: `py/polynomial-redos` (high, alert #112) within a session of the first: an
#: unanchored `[\s,]*` in front of an alternation that must reach `$` makes the
#: engine retry from every position, so a query of many tabs costs O(n²). This
#: runs on whatever is typed into the search box, so "uncontrolled data" is
#: exactly right.
#:
#: The lesson is worth writing down because the same shape has now been written
#: twice in this one file: **a character class with `*` or `+` next to an
#: anchor is the shape to avoid**, and in both cases the linear replacement was
#: also the more readable one.
_TRAILING_SCAFFOLD_WORDS = frozenset(
    """
    i me my have has had did do does was were been get got
    save saved saves note noted notes wrote written write say said about
    from in on at for of with any all the a an
    """.split()
)


def _strip_trailing_scaffold(text: str) -> str:
    """Drop one filler word from the end, or return the text unchanged.

    One word per call, because the caller loops, the same contract the
    `count=1` on the old pattern had.
    """
    words = text.split()
    if not words:
        return text
    if words[-1].strip(",").lower() not in _TRAILING_SCAFFOLD_WORDS:
        return text
    return " ".join(words[:-1])


def _strip_scaffolding(text: str) -> str:
    """Peel question words off both ends, repeatedly.

    Repeatedly, because they stack: "what did I write about…" is three of these
    in a row. It stops as soon as nothing matches, and it never empties the
    string: a query that is *entirely* scaffolding ("what did I write?") keeps
    its last form, since searching for "" would match everything.

    Whitespace is collapsed first: lifting a time phrase out of the middle
    leaves a double space, and a double space stops the front-anchored pattern
    matching the word that is now at the front.
    """
    cleaned = _tidy(text)
    for _ in range(8):
        stripped = _tidy(_SCAFFOLD.sub("", cleaned, count=1))
        stripped = _tidy(_strip_trailing_scaffold(stripped))
        if not stripped or stripped == cleaned:
            break
        cleaned = stripped
    return cleaned


# --- the operators (WORLD_CLASS_PLAN 5.1) -------------------------------------
#
# One parser, used by Notes, Library, Timeline, the Chat scope and the palette,
# which is the point of §5.1: the alternative is five half-parsers that agree
# about `tag:` and disagree about everything else. They are *pure code*: the
# section they come from exists because the app has to be excellent with the
# model switched off, and an operator that needed a model to read would be the
# opposite of that.
#
# The names people type, mapped to the filter key they fill. Aliases are here
# because a person typing `type:` and a person typing `kind:` mean the same
# thing and the app knowing only one of them is a papercut nobody reports; they
# just conclude the feature does not work.
_OPERATOR_NAMES = {
    "tag": "tag",
    "tags": "tag",
    "kind": "kind",
    "type": "kind",
    "in": "space",
    "space": "space",
    "has": "has",
    "is": "is",
    "title": "title",
}

#: The words `is:` and `has:` are answered from the index row's flags and the
#: attachment, link and reminder tables (`search/engine.py`). Aliases are what
#: the app calls things elsewhere ("Favourites" is the pin; a file is an
#: attachment), so the name a person reads in the app works as typed.
IS_VALUES = ("pinned", "archived", "done", "open", "urgent", "draft", "clipped", "deleted")
HAS_VALUES = ("file", "image", "link", "reminder", "task", "highlight")
_VALUE_ALIASES = {
    "is": {
        "favourite": "pinned", "favorite": "pinned", "favourites": "pinned", "starred": "pinned", "drafts": "draft",
        "bin": "deleted", "binned": "deleted", "trashed": "deleted",
    },
    "has": {
        "attachment": "file", "attachments": "file", "files": "file", "images": "image",
        "picture": "image", "photo": "image", "links": "link", "reminders": "reminder",
        "highlights": "highlight", "tasks": "task", "todo": "task", "checkbox": "task",
    },
}
_KNOWN_VALUES = {"is": (*IS_VALUES, *IS_DERIVED), "has": HAS_VALUES}
#: Prefixes that look like `name:value` and are not filters.
_NOT_OPERATORS = frozenset({"http", "https", "mailto", "ftp", "file", "www", "tel", "sms", "re", "fwd"})
_UNKNOWN_OPERATOR = lazy_compile(r'(?<!\S)([A-Za-z][A-Za-z-]{1,24}):(?=[A-Za-z0-9"])\S*')

#: `before:` and `after:` are dates rather than filters: see `Understood.filters`.
_ON = ("on", "created", "date")  #: Made on that day or span (L-general-4640).
_DATE_OPERATORS = ("before", "after", "since", "until", *_ON)
RESERVED = (*_OPERATOR_NAMES, "cat", "category", "group", *_DATE_OPERATORS)  # never a property's name
#: Whether `before:` counts its own day (Q25: Settings, Search and index, Search boxes; off by
#: default). Kept here, set from Settings and at start (`configure_before`),
#: because `understand` is called from a dozen places with no config in hand.
_BEFORE = {"includes_day": False}


def configure_before(includes_day: bool) -> None:
    _BEFORE["includes_day"] = bool(includes_day)

# `name:value`, where the value may be quoted so `tag:"two words"` works, and
# where the name must start the token so a bare URL ("http://example.com") is
# never read as an operator. The lookbehind is on whitespace rather than `\b`
# for exactly that reason.
_OPERATOR = lazy_compile(
    r'(?<!\S)(' + "|".join([*_OPERATOR_NAMES, *_DATE_OPERATORS]) + r'):(?:"([^"]*)"|(\S+))',
    re.IGNORECASE,
)

#: An operator with no value yet (`tag:` or `tag:#` as the box is being typed)
#: narrows nothing, as the Notes filter reads it; left in, it was searched as
#: the word "tag" (L-ui-modernisation-433).
#: A date filter with its value, for `undated`.
_DATED = lazy_compile(r'(?<!\S)(?:' + "|".join(_DATE_OPERATORS) + r'):(?:"[^"]*"|\S+)', re.IGNORECASE)
_BARE_OPERATOR = lazy_compile(r"(?<!\S)(?:" + "|".join(_OPERATOR_NAMES) + r"):#?(?!\S)", re.IGNORECASE)

#: A quoted run. Non-greedy would be wrong here: `"a" and "b"` is two phrases,
#: and `[^"]+` gets that right without backtracking, which matters because this
#: runs on search-box text (see `_tidy` on the two ReDoS alerts this file has
#: already collected).
_PHRASE = lazy_compile(r'"([^"]+)"')

#: A word the person does not want. Leading `-`, and only at the start of a
#: token, so "state-of-the-art" and a negative number keep their hyphens.
_EXCLUDED = lazy_compile(r"(?<!\S)-([\w][\w'-]*)")

#: `-tag:work`: an operator the person does not want. Read before the
#: positive operators and before `_EXCLUDED`, which would otherwise take
#: `-tag` as an unwanted word and leave `:work` behind as text.
_NEGATED = lazy_compile(r'(?<!\S)-(' + "|".join(_OPERATOR_NAMES) + r'):(?:"([^"]*)"|(\S+))', re.IGNORECASE)


_CATEGORY = lazy_compile(r'(?<!\S)(-?)(?:cat|category):(?:"([^"]*)"|(\S+))', re.IGNORECASE)
#: `tags:<2`, `tags:0`, `tags:>=3`: a count of tags, never a tag name (`tag:` is that).
_TAG_COUNT = lazy_compile(r"(?<!\S)tags:(<=|>=|<|>|=)?(\d+)(?!\S)", re.IGNORECASE)


def _take_categories(text: str) -> tuple[str, list[str], list[str]]:
    """Lift `cat:`, `category:` and their `-` forms out of a query: the rest,
    the names wanted and the names ruled out."""
    wanted: list[str] = []
    ruled_out: list[str] = []

    def take(match: re.Match) -> str:
        raw = match.group(2) if match.group(2) is not None else match.group(3)
        into = ruled_out if match.group(1) else wanted
        into.extend(name for name in _split_values(raw) if name not in into)
        return " "

    return _CATEGORY.sub(take, text), wanted, ruled_out


_GROUP = lazy_compile(r'(?<!\S)group:(?:"([^"]*)"|(\S+))', re.IGNORECASE)


def _take_groups(text: str) -> tuple[str, list[str]]:
    """Lift `group:Name` and `group:"Two words"` out of a query: the rest and the names."""
    wanted: list[str] = []

    def take(match: re.Match) -> str:
        named = _split_values(match.group(2)) if match.group(2) else [match.group(1).strip()]  # a quoted comma is the name's
        wanted.extend(name for name in named if name and name not in wanted)
        return " "

    return _GROUP.sub(take, text), wanted


def _take_tag_count(text: str) -> tuple[str, tuple[str, int] | None]:
    """Lift `tags:<2` out of a query: the rest and the (operator, number)."""
    found: list[tuple[str, int]] = []

    def take(match: re.Match) -> str:
        found.append((match.group(1) or "=", int(match.group(2))))
        return " "

    return _TAG_COUNT.sub(take, text), (found[-1] if found else None)


def _take_negated(text: str) -> tuple[str, dict[str, list[str]]]:
    """Lift `-name:value` operators out of a query: the rest and what to drop."""
    without = _empty_filters()

    def take(match: re.Match) -> str:
        key = _OPERATOR_NAMES[match.group(1).lower()]
        raw = match.group(2) if match.group(2) is not None else (match.group(3) or "")
        for value in _split_values(raw):
            value = _VALUE_ALIASES.get(key, {}).get(value.lower(), value)
            if value not in without[key]:
                without[key].append(value)
        return " "

    return _NEGATED.sub(take, text), without


def _date_operator_span(value: str, today: date, locale: str | None) -> tuple[date, date] | None:
    """The first and last day a `before:` or `after:` value names.

    An ISO date is one day, and `2026-09` or `2026` all of it; anything else goes to the same reader the rest of
    the search box uses (`recognise.span`: `tuesday`, `yesterday`, `march`,
    `"last week"`), so a spoken bound means what the phrase means anywhere
    else (owner decision Q25). What neither reads is None, and stays in the
    text as typed rather than becoming a date it made up.
    """
    when = _parse_date_operator(value)
    if when is not None:
        return when, _end_of(value, when)
    got = recognise.span(value, today, locale=locale)
    return (got[0], got[1]) if got else None


def _end_of(value: str, first: date) -> date:
    """The last day of what `_parse_date_operator` read: a day, a month (`2026-09`) or a year (`2026`)."""
    parts = value.strip().count("-") + 1
    if parts == 1:
        return date(first.year, 12, 31)
    return first.replace(day=monthrange(first.year, first.month)[1]) if parts == 2 else first


def _parse_date_operator(value: str) -> date | None:
    """`2026-01-01`, `2026-01` or `2026` as a date. Anything else is None."""
    parts = value.strip().split("-")
    try:
        if len(parts) == 1:
            return date(int(parts[0]), 1, 1)
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (TypeError, ValueError):
        return None


def _split_values(raw: str) -> list[str]:
    """`work`, `work,home` and `"two words"` as a list of values.

    Commas split because `tag:work,home` is what people type when they mean
    "either", and the alternative (repeating the operator) is the one they
    reach for second.
    """
    return [part.strip() for part in raw.split(",") if part.strip()]


def _parse_operators(
    text: str, today: date | None = None, locale: str | None = None
) -> tuple[str, dict[str, list[str]], list[str], list[str], date | None, date | None]:
    """Lift the operators out of a query and hand back what is left.

    The remainder goes on to the time and scaffolding passes exactly as an
    unoperatored query always did, which is why this runs first: `before:`
    holds a date, and letting the time reader see it would resolve the same
    constraint twice, once as a filter and once as a phrase.
    """
    filters = _empty_filters()
    since: date | None = None
    until: date | None = None
    remainder = text

    def take_operator(match: re.Match) -> str:
        nonlocal since, until
        name = match.group(1).lower()
        value = match.group(2) if match.group(2) is not None else (match.group(3) or "")
        if name in _DATE_OPERATORS:
            named = _date_operator_span(value, today or clock.today(), locale)
            if named is None:
                # Not a date this parser reads: leave the text in place so the
                # free-text path can try, rather than swallowing it silently.
                return match.group(0)
            first, last = named
            if name in ("before", "until"):
                # Exclusive, as mail search is (Q25): `before:tuesday` leaves
                # Tuesday out. `until:` is the inclusive spelling.
                until = last if name == "until" or _BEFORE["includes_day"] else first - timedelta(days=1)
            elif name in _ON:
                since, until = first, last
            else:
                #: `after:2026-01` is from the second of January, as it always was; `after:march` is past March.
                since = (_parse_date_operator(value) or last) + timedelta(days=1) if name == "after" else first
            return " "
        key = _OPERATOR_NAMES[name]
        for value_part in _split_values(value):
            value_part = _VALUE_ALIASES.get(key, {}).get(value_part.lower(), value_part)
            if value_part not in filters[key]:
                filters[key].append(value_part)
        return " "

    remainder = _OPERATOR.sub(take_operator, _BARE_OPERATOR.sub(" ", remainder))

    phrases = [m.group(1).strip() for m in _PHRASE.finditer(remainder) if m.group(1).strip()]
    # The quotes come off but the words stay: see `Understood.phrases`.
    remainder = _PHRASE.sub(lambda m: " " + m.group(1) + " ", remainder)

    excluded = [m.group(1).lower() for m in _EXCLUDED.finditer(remainder)]
    remainder = _EXCLUDED.sub(" ", remainder)

    return remainder, filters, phrases, excluded, since, until


_GAP = lazy_compile(r"\s{3,}")


def _closed_up(text: str) -> str:
    """`text` without its long gaps: a space, or a blank line where the gap held one. Three dozen patterns below and in
    `ai/recognise.py` start with an optional word and `\\s*`, and each looked again from every space of a gap: 9,000 of
    them took 15 seconds."""
    return _GAP.sub(lambda gap: "\n\n" if "\n" in gap[0] else " ", text).strip()


def date_operators(question: str) -> list[str]:
    """The date operators typed in the query, as they stand (`after:2026-03-01`)."""
    return _DATED.findall(question or "")


def undated(question: str, asked: Understood) -> str:
    """The query with its dates taken out, or "" when it named none or nothing else: what an empty dated search offers."""
    if asked.since is None and asked.until is None:
        return ""
    text = _DATED.sub(" ", _closed_up(question or ""))
    if asked.when_phrase:
        text = re.sub(r"(?<!\w)" + re.escape(asked.when_phrase) + r"(?!\w)", " ", text, flags=re.IGNORECASE)
    text = " ".join(text.split())
    return text if text and _has_content(_strip_scaffolding(text)) else ""


def operator_notices(remainder: str, filters: dict[str, list[str]]) -> list[str]:
    """What the query asked for that no filter answers, in words.

    `remainder` is the text with the known operators already taken out, so a
    `name:` still in it is one the parser does not know. Reported, and left in
    the text as words, which is what searching it always did.
    """
    from tessellate.ai import close_names  # noqa: PLC0415

    notices: list[str] = []
    for key, known in _KNOWN_VALUES.items():
        for value in filters.get(key, []):
            if value.lower() in known:
                continue
            near = close_names.closest(value, list(known))
            hint = f"Did you mean {key}:{near}?" if near else f"Try {', '.join(f'{key}:{word}' for word in known[:4])}."
            notices.append(f"No filter called {key}:{value}. {hint}")
    notices.extend(private_notice(filters))
    for match in _UNKNOWN_OPERATOR.finditer(remainder):
        name = match.group(1).lower()
        if name not in _NOT_OPERATORS:
            notices.append(f"No filter called {name}:, so it was searched as words. Filters: tag, kind, in, cat, is, has, title, before, after, on.")
    return notices


def _read_window(remainder: str, today: date, locale: str | None, operator_dates: bool, since: date | None, until: date | None) -> tuple:
    """The time phrase in `remainder`, taken out: (remainder, since, until,
    phrase, soft). A stated `before:`/`after:` is the more precise of the two,
    so a phrase pass that could overwrite it does not run at all. The phrases
    are read by `ai/recognise.py` (CHAT_PLAN decision 46): first a stretch
    ending now ("the last two weeks"), then a day or span ("on tuesday", "in
    March", "two weeks ago", widened to what its phrasing meant)."""
    phrase = ""
    soft = False
    if operator_dates:
        return remainder, since, until, phrase, soft
    #: "March 20th last year" and "since last spring" before the rules that
    #: would take a "last year" off them.
    dated = recognise.class_window(remainder, today)
    if dated is not None:
        since, until, phrase, start, end = dated
        return (remainder[:start] + " " + remainder[end:]).strip(), since, until, phrase, soft
    found = recognise_questions.question_range(remainder, today)
    if found is not None:
        since, until, phrase, start, end, soft = found
        remainder = (remainder[:start] + " " + remainder[end:]).strip()
        return remainder, since, until, phrase, soft
    day = recognise_questions.question_day(remainder, today, locale)
    if day is not None:
        since, until, phrase, start, end = day
        remainder = (remainder[:start] + " " + remainder[end:]).strip()
    return remainder, since, until, phrase, soft


#: `#pottery` is a tag, as the Notes filter reads it (L-general-480); a bare `#` or `#1` stays a word.
_HASHTAG = lazy_compile(r"(?<!\S)#([^\W\d_][\w-]*)(?!\S)")


def _day_of(now: datetime | date | None) -> date:
    return (now.date() if isinstance(now, datetime) else now) or clock.today()


def _is_the_topic(text: str, phrase: str, quoted: list[str]) -> bool:
    """Whether a time phrase is searched for, not read as a day of writing: "about Christmas", or words in quotes."""
    return recognise.a_topic_phrase(text, phrase) or any(phrase.lower() in said.lower() for said in quoted)


#: What a kind is called at the front of a search box, by the name the index or `search/extras.py` gives it.
_KIND_CALLED = {
    "note": "notes?", "document": "documents?|docs?", "board": "(?:white)?boards?", "map": "(?:mind ?)?maps?", "file": "files?|attachments?|pdfs?",
    "bookmark": "bookmarks?|saved links?", "reminder": "reminders?", "chat": "chats?|conversations?", "recording": "recordings?|voice (?:notes?|memos?)",
    "image": "images?|pictures?|photos?", "diagram": "diagrams?", "code": "code files?", "goal": "goals?", "meeting": "meetings?",
}
_KIND_LED = lazy_compile(
    r"^\s*(?:(?:show me|find(?: me)?|list|all|any|my|the)\s+)*(?P<said>" + "|".join(f"(?P<{kind}>{called})" for kind, called in _KIND_CALLED.items())
    + r")\s+(?:about|on|for|with|of|mentioning|called|named)\s+(?=\S)", re.I)
#: A month by name beside other words, and the ones that are as often a verb or a person.
_BARE_MONTH = lazy_compile(r"\b(?:" + MONTH_ALT_LOWER + r"|sept|oct|nov|dec|feb)\b", re.I)
_SURE_AT_END = lazy_compile(r"\b(?!march|may)(?:" + MONTH_ALT_LOWER + r"|sept|oct|nov|dec|feb)\W*$", re.I)


def kind_lead(text: str) -> str:
    """The words at the front that only name a kind: "reminders about " of "reminders about the boiler"."""
    led = _KIND_LED.match(text)
    return led[0] if led and "kind:" not in text.lower() else ""


def typed(question: str, now: datetime | date | None = None, locale: str | None = None, dates: bool = True) -> Understood:
    """What a search box's words ask for: `understand`, and two readings only a box makes, where nobody writes a
    sentence. A kind at the front narrows to it ("reminders about the boiler", L-general-10650), and a bare month beside
    other words is that month ("lisbon september" is "lisbon in september", L-general-10651)."""
    text, kind, said = _closed_up(question or ""), "", ""
    if lead := kind_lead(text):
        led = _KIND_LED.match(text)
        kind, said = next(name for name in _KIND_CALLED if led[name]), led["said"].lower()
        text = text[len(lead):]
    asked = understand(text, now, locale, dates)
    if dates and not asked.has_range and (month := _BARE_MONTH.search(asked.subject)) and '"' not in text:
        in_month = understand(text[: (at := text.lower().find(month[0].lower()))] + "in " + text[at:], now, locale)
        if in_month.has_range and in_month.subject:
            asked = replace(in_month, unsure=not _SURE_AT_END.search(text))
    if kind:
        asked = _to_its_kind(asked, kind, said)
    if asked.only_leaves_out:
        asked = replace(asked, notices=[*asked.notices, "Add a word to look for: a minus sign only leaves things out."])
    return asked


def _to_its_kind(asked: Understood, kind: str, said: str) -> Understood:
    """The reading narrowed to the kind said at the front, where more than the kind is asked for."""
    if asked.time_only or not _asks_beyond_kind(asked):
        return asked
    #: A meeting is a note tagged so, as the Library's Meetings chip reads it.
    narrowed = {"kind": ["note"], "tag": [*asked.filters["tag"], "meeting"]} if kind == "meeting" else {"kind": [kind]}
    return replace(asked, kind_said=said, filters={**asked.filters, **narrowed})


def _asks_beyond_kind(asked: Understood) -> bool:
    return bool(asked.subject or asked.phrases or asked.has_operators)


def understand(question: str, now: datetime | date | None = None, locale: str | None = None, dates: bool = True, ahead: bool = False) -> Understood:
    """Read a question for a time range and a subject.

    Never raises and never returns nothing: a question it cannot read comes
    back as its own subject with no range, which is exactly what searching did
    before this existed. `locale` (a browser tag such as "en-US") orders a
    numeric date: "3/4" is 3 April, or 4 March where the month is written first.
    `dates=False` leaves a day or month in the text as the word it is. `ahead`: what is asked has days to come (the
    Timeline), so a window that has not happened yet is kept.
    """
    text = _closed_up(question or "")
    if not text:
        return Understood(subject="")
    today = _day_of(now)

    # Operators first: they carry their own dates, and a `before:2026-01-01`
    # left in the text would be read a second time by the time pass below.
    text = _HASHTAG.sub(r"tag:\1", text)
    text, without = _take_negated(text)
    text, categories, without_categories = _take_categories(text)
    text, groups = _take_groups(text)
    text, tag_count = _take_tag_count(text)
    text, any_word = read_shouted(text)
    remainder, filters, phrases, excluded, since, until = _parse_operators(text, today, locale)
    operator_dates = since is not None or until is not None
    kept = remainder
    remainder, since, until, phrase, soft = _read_window(remainder, today, locale, operator_dates or not dates, since, until)
    if phrase and _is_the_topic(text, phrase, phrases):
        remainder, since, until, phrase, soft = kept, None, None, "", False

    subject = _strip_scaffolding(_OWN_THOUGHT.sub(" ", remainder))
    #: **A window that has not happened yet filters nothing** (1324): no note was written next month, so "my running
    #: plan for next month" searches for its subject; the date stays in the question for the composer to read.
    if not ahead and since is not None and since > today and not operator_dates and _has_content(subject):
        since = until = None
        phrase = ""
    # Only filler left once the date came out: the question was *only* about time ("what did I save last week"),
    # so the caller lists the range instead of ranking noise. An operator query is never that, even one that names
    # nothing but a range: "every note in the window" would drop the constraint the person typed.
    time_only = since is not None and not _has_content(subject) and not _constrained(filters, without, phrases, excluded, categories + without_categories + groups, tag_count)
    return Understood(
        subject=subject if _has_content(subject) else "",
        since=since,
        until=until,
        when_phrase=phrase,
        time_only=time_only,
        soft=soft,
        filters=filters,
        phrases=phrases,
        excluded=excluded, any_word=any_word,
        without=without,
        notices=operator_notices(kept, filters),
        categories=categories,
        without_categories=without_categories,
        tag_count=tag_count,
        groups=groups,
        rest=" ".join(remainder.split()),
    )


#: Words left behind after stripping that do not amount to a subject. Without
#: this, "what did I write last week" leaves "write" and searches for it.
_FILLER = frozenset(
    """write wrote written save saved saves note notes noted say said anything
    something stuff things thing about down i me my have has had did do does
    was were been get got all any show find list tell""".split()
)


def _constrained(filters: dict, without: dict, phrases: list, excluded: list, categories: list, tag_count: tuple | None = None) -> bool:
    """Whether the query named any operator, phrase or unwanted word."""
    return any(filters.values()) or any(without.values()) or bool(phrases) or bool(excluded) or bool(categories) or tag_count is not None


def _has_content(subject: str) -> bool:
    words = [w for w in re.split(r"\W+", subject.lower()) if w]
    return any(word not in _FILLER for word in words)


# --- the words worth matching on ----------------------------------------------
#
# Here rather than in `search_manager`, where these lived, because both the
# fusion search and the retrieval engine need them and the engine importing
# `search_manager` for one private helper drew an import edge that closed a
# cycle (`search.engine -> search.search_manager -> ai.embeddings ->
# ai.model_manager -> entry.manager -> search.engine`, caught by
# `tests/test_no_import_cycles.py`). This module imports nothing but
# `ai.recognise`, which imports nothing at all, so it is the right floor
# for anything both searches share. `search_manager._meaningful_terms` is
# still the name its own callers use; it passes through to this.

#: Words that carry no signal in a search. Matching on them is worse than
#: useless: "a" appears in nearly every note ever written, so a broad question
#: would return the whole notebook ranked by noise.
#: What an apostrophe leaves behind in a contraction, and the contractions
#: written without one: "I've" splits to "i" and "ve", "dont" never splits at
#: all. None names anything, so none is ever a subject (INBOX 1590: "recent
#: notes I've made" was searched, answered and offered as "about ve").
CONTRACTION_PIECES = frozenset(
    """ve re ll s t d m ive im youre theyre weve dont doesnt didnt isnt arent wasnt werent cant couldnt
    shouldnt wouldnt wont havent hasnt hadnt thats whats whos theres""".split()
)

STOPWORDS = (
    frozenset(
        """a an and are as at be been but by can did do does for from had has have
        how i if in into is it its me my of on or our so than that the their them
        then there these they this to was we were what when where which who why
        will with would you your""".split()
    )
    | CONTRACTION_PIECES
)

#: Words a chip's subject is never made of beyond `STOPWORDS`: the pronouns
#: and owners a person says instead of naming something.
_PRONOUNS = frozenset(
    """he she him her his hers us ours mine yours theirs myself yourself himself herself itself ourselves
    themselves one someone anyone everyone nobody""".split()
)

#: A word with an apostrophe in it, either mark: "I've", "you’re", "don't", "Alice's".
_APOSTROPHE_WORD = lazy_compile(r"\b([^\W\d_]+)['\u2019]([^\W\d_]+)\b")
#: The bases whose "'s", "'d" or "'ll" is a pronoun or an auxiliary, never a possessive.
_SPEAKER_BASES = frozenset(
    """i you we they he she it that this there here who what where when why how which would could should might must
    let""".split()
)


def without_contractions(text: str) -> str:
    """`text` with each contraction taken out: "I've", "don't" and "it's" go
    whole, a possessive keeps its owner ("Alice's notes" is "Alice notes"),
    either apostrophe. Words that only look like contractions are left alone."""

    def keep(m: re.Match) -> str:
        base, tail = m.group(1), m.group(2).lower()
        if tail == "t" and base.lower().endswith("n"):
            return " "
        if tail in ("ve", "re", "ll", "d", "m", "s", "t"):
            return " " if base.lower() in _SPEAKER_BASES else base
        return m.group(0)

    return _APOSTROPHE_WORD.sub(keep, text or "")


def is_chip_subject(subject: str) -> bool:
    """Whether `subject` can be what a follow-on chip asks about: at least one
    word of three letters or more that is no stop word, pronoun, function word
    or piece of a contraction. "ve", "I've", "they" and "it" make no chip. A
    two-letter word counts only typed in capitals ("AI", "UK"): an acronym, not
    a fragment."""
    for word in (w for w in re.split(r"[\W\d_]+", without_contractions(subject or "")) if w):
        low = word.lower()
        if low in STOPWORDS or low in FUNCTION_WORDS or low in _PRONOUNS:
            continue
        if len(low) >= 3 or (len(low) == 2 and word.isupper()):
            return True
    return False


#: Words that join a sentence and name nothing, beyond `STOPWORDS` (which
#: search needs to stay narrow: "about" still matches a note that says it).
#: A word the composer offers as what a note or a question was ABOUT is never
#: one of these ("touched on about"); every topic taken from text goes through
#: `is_topic_word`, so a new caller cannot forget the list.
FUNCTION_WORDS = frozenset(
    """about above across after again against all along also although always among another any around
    because before behind below beside besides between beyond both during each either else enough even
    ever every few further here however indeed instead just least less like maybe might more most much
    must neither never none nor not now off often once only onto other others otherwise ought over own
    perhaps quite rather really same several shall should similar since some somehow someone something
    sometimes still such than though through throughout thus too toward towards under unless until upon very via
    whenever whereas whether whichever while whom whose within without yet""".split()
)


def is_topic_word(term: str) -> bool:
    """Whether `term` can be what something is about: not a stop word and not
    a function word."""
    word = (term or "").lower()
    return bool(word) and word not in STOPWORDS and word not in FUNCTION_WORDS


_LEADING_COMMAND = lazy_compile(r"^\s*(?:please\s+)?(?:pull|bring)\s+up\b")


_TODO_NAME = re.compile(r"\bto[- ]dos?(?= (?:list|lists|note|notes|items?)\b)")

#: The asker's own thinking is how a question is put, not its subject: "what was I thinking" and
#: "what do I think" quoted the "Thinking, Fast and Slow" note (L-chat-338). "Notes on thinking" keeps it.
_OWN_THOUGHT = lazy_compile(
    r"\b(?:(?:i|we)\s+(?:(?:was|were|am|are|do|did|have been|had been|keep|kept|still)\s+)?|(?:do|did|was|were|am|are)\s+(?:i|we)\s+(?:\w+\s+)?)"
    r"(?:think|thinks|thinking|thought)\b",
    re.I,
)


_PARTICLES = frozenset({"up", "out"})
#: "Back up", "check up", "set up": the two words are one thing's name.
_KEEPS_UP = frozenset({"back", "backed", "backing", "check", "set", "setting", "sign", "log"})


def _without_introducers(terms: list[str], plain: str) -> list[str]:
    """The words that are of the subject.

    "what do I know about Lisbon": "about" introduces the subject and is not
    part of it, so it matched every note that merely says "about" (audit
    1030 Z41). Alone, it is still a word to look for.
    "Where do I pick up the bib": "up" is the verb's, and matched every "check-up" and "set up" in the notebook. The "up" of a "check-up" is the check-up's, and of "back up" the backup's.
    """
    return [w for at, w in enumerate(terms) if w != "about" and not (w in _PARTICLES and at and terms[at - 1] not in _KEEPS_UP)]


def search_terms(text: str, *, numbers: bool = False, prose: bool = False) -> list[str]:
    """The words worth matching on, in the order they were typed.

    Single characters and stopwords are dropped, and an empty list is never a
    match against everything. `numbers` keeps the digit of "week 2": only the
    search asks, since the composer scores and picks sentences by these words. `prose` is an answer or a note read
    against another, not a question: "the trip up Snowdon" keeps its "up".
    """
    #: "pull up my uni notes": the command is not a word to find ("up" is in a
    #: dozen notes); only at the start, so "look up" inside a subject stays.
    plain = without_contractions(_LEADING_COMMAND.sub("", (text or "").lower()))
    #: "to-do list" is the note called Todo, not the stop words "to" and "do" (L103).
    plain = _TODO_NAME.sub("todo", plain)
    plain = _OWN_THOUGHT.sub(" ", plain)
    plain = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", plain) if numbers else plain  # "18,500" is one number
    #: A piece before a hyphen is a prefix, not half a contraction: "re-measured" keeps its "re" (test_select_score_paths).
    words = [(m.group(), plain[m.end():m.end() + 1] == "-") for m in re.finditer(r"\w+", plain)]
    #: "Note 7" names a note by its title: the digit after "note" is a term though it is one character (L-general-469).
    said = [word for word, _prefix in words]
    terms = [
        w
        for at, (w, prefix) in enumerate(words)
        if (len(w) > 1 or names_a_number(said, at, STOPWORDS, numbers))
        and (w not in STOPWORDS or (prefix and w in CONTRACTION_PIECES))
    ]
    return terms if prose else _without_introducers(terms, plain) or terms
