"""What a "latest ... about X" request asks for (audit 1029 C31): how many
notes and the subject. Pure words, no imports from the composer, so search
can read it without the composer cycle (`tests/test_no_import_cycles.py`)."""

from __future__ import annotations

import re

from tessellate.core.calendar_words import WEEKDAYS_LOWER
from tessellate.core.lazyre import lazy_compile

_NEWEST = frozenset({"last", "latest", "newest", "recent"})
#: The other end of the order: "my 3 oldest baking notes". "first" is one only
#: beside a count ("my first 2 baking notes"); alone it names a note's place.
_OLDEST = frozenset({"oldest", "earliest"})
_NOUNS = frozenset({"note", "notes", "entry", "entries", "thing", "things", "one", "ones", "page", "pages"})
_PLURAL = frozenset({"notes", "entries", "things", "ones", "pages"})
_MARKS = frozenset({"about", "on", "regarding", "concerning", "mentioning", "re", "for", "with", "around"})
_FILLER = frozenset({
    "i", "ive", "have", "had", "wrote", "write", "written", "saved", "save", "added", "add", "made", "make", "typed",
    "jotted", "noted", "took", "taken", "put", "me", "my", "the", "a", "an", "all", "of", "that", "which", "any", "to",
    "show", "what", "is", "was", "were", "are", "did", "do", "does", "please", "can", "you", "tell", "give", "list", "most",
})
#: Every number said in words before a kind of record, here once: `composer_records` reads the same table (L-general-720:
#: this reader stopped at ten, so "the last twelve notes" was five).
NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
_COUNTS = {**{w: n for w, n in NUMBER_WORDS.items() if n}, "few": 3, "dozen": 12}
#: "last week", "last night": a time window, not an order.
_TIME_AFTER = frozenset({
    "week", "weeks", "month", "months", "year", "years", "night", "nights", "weekend", "day", "days", "time", "times",
    *WEEKDAYS_LOWER, "summer", "winter", "spring", "autumn",
})
_DEFAULT_MANY = 5
#: "the dozen notes I wrote most recently": the order said last, which read as the window "recently" (L-general-720).
_ORDER_LAST = lazy_compile(
    r"\b(?P<n>\d{1,3}|" + "|".join(sorted(_COUNTS, key=len, reverse=True)) + r")\s+(?P<kind>[a-z]+)\s+"
    r"(?P<did>(?:(?:did|have) )?i(?:'ve| have)?\s+[a-z]+)\s+(?:most recently|last)(?=$|[,.?!]|\s+(?:about|on|as|and|with)\b)", re.IGNORECASE)
#: "My freshest dozen notes": of notes, never of bread.
_FRESHEST = lazy_compile(r"\bfreshest\b(?=(?:\s+[\w-]+){0,2}\s+(?:notes?|entries|entry)\b)", re.IGNORECASE)
_WORD = lazy_compile(r"[a-z0-9']+")
#: "i've", "you're", "don't": the person speaking, not a word of the subject
#: (INBOX 1590: "recent notes I've made" searched for "i've"). A possessive
#: ("alice's") keeps its owner, as `search.query.without_contractions` does.
_CONTRACTED = lazy_compile(r"^(?:[a-z]+n't|(?:i|you|we|they|he|she|it|that|there|who|what|let)'(?:ve|re|ll|d|m|s)|[a-z]+'(?:ve|re|ll|d|m))$")


def _tokens(text: str, limit: int = 60) -> list[str]:
    """The lower-cased words of the first 300 characters, a curly apostrophe
    read as a straight one and each contraction dropped."""
    words = _WORD.findall((text or "").lower()[:300].replace("\u2019", "'"))
    return [w.split("'")[0] if "'" in w and not _CONTRACTED.match(w) else w for w in words if not _CONTRACTED.match(w)][:limit]


def order_first(text: str) -> str:
    """The request with an order said last moved before its noun: "the dozen most recent notes I wrote"; the freshest
    notes are the newest, said here once for every reader's own list of order words."""
    return _ORDER_LAST.sub(r"\g<n> most recent \g<kind> \g<did>", _FRESHEST.sub("newest", text or ""))


#: "My last dozen notes, and tell me what they share": more is asked of them than to be listed.
_AND_THEN = lazy_compile(
    r"(?P<list>\b(?:notes|entries)\b[^?]*?)(?:[,;:.]|\band\b|\bthen\b)\s*(?:(?:and|then|please|can you)\s+)*"
    r"(?:tell me|say|explain|describe|work out|pick|suggest|compare|find|sum(?:marise|marize| up)|what|which|how|why|who|whether|where)\b", re.IGNORECASE)


def _listed_part(text: str) -> str:
    """The request up to its second job, whose words are no subject: "the last 12 notes I wrote, then pick one"."""
    then = _AND_THEN.search(text)
    return text[: then.end("list")] if then else text


class Recent:
    """What a "latest ... about X" request asks for: how many notes and the subject (may be empty)."""

    __slots__ = ("count", "oldest", "said_count", "subject")

    def __init__(self, count: int, subject: str, said_count: bool, oldest: bool = False) -> None:
        self.count, self.subject, self.said_count, self.oldest = count, subject, said_count, oldest


def _is_count(word: str) -> bool:
    return word in _COUNTS or (word.isdigit() and 0 < int(word) < 1000)


def _order_word(words: list[str]) -> int:
    """Where the word that orders the notes sits, -1 for none."""
    for i, w in enumerate(words):
        if w in _NEWEST or w in _OLDEST or (w == "first" and i + 1 < len(words) and _is_count(words[i + 1])):
            return i
    return -1


def _after_newest(words: list[str]) -> tuple[int, list[str]] | None:
    """Where the order word sits and the words after it, with a count said
    before it ("my 2 latest notes") moved after it; None for no such word or
    a time window ("last week")."""
    at = _order_word(words)
    if at < 0 or (at + 1 < len(words) and words[at + 1] in _TIME_AFTER):
        return None
    rest = words[at + 1:]
    before = words[:at - 1] if at and words[at - 1] == "most" else words[:at]
    if before and _is_count(before[-1]) and not (rest and _is_count(rest[0])):
        rest = [before[-1], *rest]
    return at, rest


def _leading_count(rest: list[str]) -> tuple[int, list[str]]:
    if rest and (rest[0] in _COUNTS or (rest[0].isdigit() and 0 < int(rest[0]) < 1000)):
        return (int(rest[0]) if rest[0].isdigit() else _COUNTS[rest[0]]), rest[1:]
    return 0, rest


def _subject_of(rest: list[str]) -> str:
    marks = [i for i, w in enumerate(rest) if w in _MARKS]
    tail = rest[marks[-1] + 1:] if marks else [w for w in rest if w not in _NOUNS and w not in _FILLER]
    return " ".join(w for w in tail if w not in {"the", "my", "a", "an", "all"} and w not in _NOUNS).strip()


def recency(text: str, *, bare: bool = False) -> Recent | None:
    """"latest notes about running", "what is the last thing I wrote about
    Atlas", "my last three notes": how many and about what. None when the
    text is no such request, or (unless `bare`) asks for the newest notes with
    no subject and no count, which the newest-notes reader already answers.
    `bare` reads the topic of a find ("latest", "last three"), whose noun the
    command parser already dropped."""
    words = _tokens(_listed_part(order_first(text)))
    found = _after_newest(words)
    if found is None:
        return None
    at, rest = found
    count, rest = _leading_count(rest)
    noun = next((w for w in rest[:3] if w in _NOUNS), "")
    if not noun and not (bare and at == 0):
        return None
    subject = _subject_of(rest)
    if not subject and not count and not bare:
        return None
    return Recent(count or (_DEFAULT_MANY if noun in _PLURAL else 1), subject, bool(count), words[at] in _OLDEST or words[at] == "first")


def counted_listing(text: str) -> bool:
    """"My last 12 notes", "the dozen notes I wrote most recently": rows to list, never one thing's name to open."""
    recent = recency(text)
    return recent is not None and recent.said_count and recent.count > 1


def more_than_a_list(text: str) -> bool:
    """A counted listing with a second job for a model: the rows alone would be half the answer."""
    return counted_listing(text) and _AND_THEN.search(text or "") is not None


#: "What's the latest on uni", "the newest about my flat", "most recent update
#: on the sync rewrite": the latest on a subject, with no noun for a note.
_LATEST_WORDS = frozenset({"latest", "newest", "recent"})
_UPDATE_NOUNS = frozenset({"news", "update", "updates", "word", "info", "information", "development", "developments"})


#: The same status ask worded without "latest": "what's new with uni", "any
#: news on Lisbon", "where am I with the thesis".
_NEWS = lazy_compile(r"\b(?:what(?:'s|s| s| is) new|news|where am i(?: at)?) (?:with|on|about) (.+)$")


def status_subject(text: str) -> str:
    """The subject of a "what's the latest on X" question; empty for any other.
    Every note on X is the pool (the newest leads the answer), so the notes
    the search happened to rank first never decide which is the latest."""
    words = _tokens(text)
    at = next((i for i, w in enumerate(words) if w in _LATEST_WORDS), -1)
    if at < 0 or "most" in words[:at - 1]:
        #: Read on every word: "what's new with X" leads with a contraction `_tokens` drops (INBOX 1590).
        found = _NEWS.search(" ".join(_WORD.findall((text or "").lower()[:300].replace("\u2019", "'"))))
        return _status_rest(["on", *found.group(1).split()]) if found else ""
    return _status_rest(words[at + 1:])


def _status_rest(rest: list[str]) -> str:
    """The subject after "latest": past any "news" or "update", after its
    "on" or "about", never a time or a lone note noun."""
    while rest and rest[0] in _UPDATE_NOUNS:
        rest = rest[1:]
    if not rest or rest[0] not in _MARKS or any(w in _NOUNS for w in rest[:1]) or (len(rest) > 1 and rest[1] in _TIME_AFTER):
        return ""
    return _status_named([w for w in rest[1:] if w not in {"the", "my", "a", "an", "all", "our"}])


def _status_named(subject: list[str]) -> str:
    if not subject or subject[0] in {"last", "this", "next", "yesterday", "today", "it", "that", "this"}:
        return ""  # a time, not a subject
    return "" if subject[0] in _NOUNS and len(subject) == 1 else " ".join(subject)


#: The notes a person made, said by their maker and not by a subject: "notes
#: I've made", "the notes I wrote" (with "lately" or "recently" it is a window,
#: the activity answer's: INBOX 1590: "recent notes I've made" was searched for the word "ve").
_MADE = r"(?:made|make|written|write|wrote|saved|save|added|add|created|create|took|taken|typed|jotted down|captured)"
_RECENCY_ASK = lazy_compile(
    r"\b(?:last|latest|newest|most recent|recent)\s+(?:\w+\s+){0,2}?(?:note|notes|entry|entries|thing i (?:wrote|saved|added))\b"
    r"|\b(?:write|wrote|written|saved|added|captured)\b[^.?!]{0,20}\b(?:last|most recently)$"
    #: "What have I saved recently?" (INBOX 441): the whole question is the
    #: verb and the time word, nothing between them to search for. A topic
    #: in between ("written about golf recently") stays a search.
    r"|^what\s+(?:have|did|had)\s+i\s+(?:been\s+)?(?:write|wrote|written|writing|save|saved|saving|add|added|adding|capture|captured|capturing|note|noted)\s+(?:down\s+)?(?:recently|lately)$"
    rf"|^(?:(?:show|list|give|get)(?:\s+me)?\s+)?(?:all\s+)?(?:(?:of\s+)?(?:my|the)\s+)?(?:notes|entries)\s+(?:that\s+)?i(?:'?ve|\s+have)?\s+{_MADE}$",
    re.IGNORECASE,
)


def is_recency_ask(query: str) -> bool:
    r"""Whether a question asks for the newest notes rather than a subject.

    The trailing whitespace and closing marks are stripped here, in code,
    so the pattern ends on a word and `$` with no quantifier before it:
    any `\s*` (or `[\s?.!]*`) ahead of `$` backtracks over a run of tabs
    on every start position `search` tries (CodeQL 443 and 445, the second
    after a 300-character slice the analysis cannot see). Read on the first
    300 characters: a recency question is short. A curly apostrophe is a
    straight one (INBOX 1590).
    """
    return bool(_RECENCY_ASK.search(query[:300].replace("\u2019", "'").strip().rstrip("?.! \t\r\n")))


#: Words that may stand before a source's noun and are the query's own ("my 2 latest notes", "every note").
BEFORE_NOUN = frozenset("""my the all every each your any which what how many latest newest oldest earliest first last recent most
least few some these those of 's""".split()) | frozenset(NUMBER_WORDS) | {"dozen"}

#: "From my shop prices note, what do the bicycle and the helmet cost": one note, named by what it is called, which is searched for;
#: a money note elsewhere is not the answer (L-chat-1540). One singular "note" after the words a reader places does not count.
_NAMED_NOTE = re.compile(r"\b(?:from|in|per|using|according to|check|read|see)\s+(?:my|the|this|that)\s+((?:[\w'&-]+\s+){1,4})notes?\b", re.I)

#: "The total of my paint costs note" is that note's figures added, never the notes of the notebook counted.
_SUMMED_NOTE = re.compile(r"\b(?:my|the|this|that)\s+((?:[\w'&-]+\s+){1,4})note\b", re.I)


def names_one_note(question: str, summed: bool = False) -> bool:
    named = [*_NAMED_NOTE.finditer(question), *(_SUMMED_NOTE.finditer(question) if summed else ())]
    return any(not (w.isdigit() or w.lower() in BEFORE_NOUN) for found in named for w in found.group(1).split())
