"""One named thing's own fields: "how big is tern-brochure.pdf", "priya's phone number", "when is the dentist"
(L-chat-3660). The thing is found by its whole title, or by the words left once the field and the kind are taken out."""

from __future__ import annotations

import re
from collections.abc import Iterable

from tessellate.ai import query_run
from tessellate.ai.toolwords import ASKS_WHAT_IS_IN
from tessellate.ai.query_kinds import KINDS, Book, Field
from tessellate.ai.query_read import _FILLER, Plan, _any_of, _word, _Words

_DETAILS = re.compile(r"\b(?:all |the |full |more )*(?:details|specs?|info(?:rmation)?|stats|facts|properties|metadata|particulars)(?: (?:of|on|about|for))?\b|\bdescribe\b")
_ASKED_WHEN, _ASKED_WHERE = ("due_at", "target_date", "birthday", "created_at"), ("location", "note", "address", "category")
#: A field asked for by the shape of the question and not by its name: (words, the fields it may be, in order).
_ASKED: tuple[tuple[str, tuple[str, ...]], ...] = (
    (r"what (?:did i|have i|is|was|are) (?:attach(?:ed)?)(?: to)?", ("files",)),
    (r"how many (?:pages|times (?:have i |did i )?(?:opened?|read|looked at|viewed))|how often (?:have i |do i )?open(?:ed)?", ("access_count",)),
    (r"how (?:long|big|large|heavy)(?: is| are| was)?|what size(?: is)?", ("size", "duration_ms", "words", "messages", "things", "notes")),
    (r"when (?:did i|was|were|is|are)? ?(?:last )?(?:edit(?:ed)?|chang(?:ed)?|updated?|modif(?:y|ied))|last (?:edited|changed|updated|modified)", ("updated_at", "edited_at")),
    (r"when (?:did i|was|were)? ?(?:last )?(?:open(?:ed)?|read|look(?:ed)? at|view(?:ed)?)|last opened", ("last_opened_at", "opened_at")),
    (r"when (?:did i|was|were|have i)? ?(?:finish(?:ed)?|complete(?:d)?|tick(?:ed)? off)", ("done_at",)),
    (r"when (?:did i|have i)(?= (?:last )?(?:write|wrote|written|make|made|create|add|save|record|attach|start|bookmark))|when (?:was|were)(?=.*\b(?:written|made|created|added|saved|recorded|attached|started|bookmarked)\b)|(?:write|wrote|make|made|create|created|add|added|save|saved|record|recorded|attach|attached)(?= )(?=.*\bwhen\b)", ("created_at",)),
    (r"when (?:is|are|was|were)|what (?:time|day|date) (?:is|are)|(?:is |are )?due", _ASKED_WHEN),
    (r"how far(?! (?:did|do|does|can|could|would|will|to|from|is it|was it)\b) (?:along|through|on|in)?(?: is| are| am i(?: with| on| through| into)?| have i got(?: with| on)?)?|(?:what|how) is (?:the |my )?progress(?: (?:on|of|with))?|progress (?:on|of|with)|how many steps (?:are |have i )?(?:done|left|finished|completed)|steps (?:left|done|to go)(?: (?:on|of|in|for))?|what is left (?:on|of|in|for)", ("steps_done", "left")),
    (r"where (?:is|are|was)", _ASKED_WHERE),
    (r"(?:which|what) notes? (?:is|are|was|were|does|do)|(?:which|what) note", ("note",)),
    (r"(?:which|what) (?:notes?|things?|ones?)? ?(?:is|are)?(?=.*\b(?:linked|connected) (?:to|with)\b)|(?:linked|connected) (?:to|with)", ("links",)),
    (r"what is (?:in|on|inside)|what does (?=.*\b(?:show|say)\b)", ("caption", "cards", "ocr_text", "steps")),
    (r"what (?:type|kind|sort|format)(?: of \w+)? is|what (?:file )?type|what language", ("mime", "file_type")),
)


def _titles(book: Book) -> list[tuple[str, str, dict]]:
    """(title, kind, row) of everything with a name of its own, the longest title first."""
    def made() -> list[tuple[str, str, dict]]:
        out = []
        for key in KINDS:
            if key in ("tag", "category", "space", "revision"):  # a revision wears its note's title
                continue
            for row in book.rows(key):
                title = str(row["_title"]).lower().strip(" .?!")
                if len(title) > 2:
                    out.append((title, key, row))
                    if key == "file" and "." in title:
                        bare = title.rsplit(".", 1)[0]
                        #: A file is asked for as it is read out: "the brake invoice" is brake-invoice.pdf.
                        out.extend((said, key, row) for said in dict.fromkeys((bare, re.sub(r"[-_]+", " ", bare))) if len(said) > 2)
        return sorted(out, key=lambda t: -len(t[0]))

    return book.once("names", made)  # type: ignore[return-value]


def _whole(text: str, book: Book, said: list[str]) -> list[tuple[str, dict, str]]:
    """The things whose whole title stands in the question, those of the kind named first."""
    low = " ".join(text.split())
    found = [(kind, row, title) for title, kind, row in _titles(book) if title in low and re.search(rf"(?<!\w){re.escape(title)}(?:'s|s')?(?!\w)", low)]
    #: A chat is named by its first question, so asking that again is no question about the chat unless it says so.
    found = [f for f in found if f[0] != "chat" or "chat" in said]
    longest = max((len(t) for _, _, t in found), default=0)
    found = [f for f in found if len(f[2]) >= longest - 5]
    return sorted(found, key=lambda f: said.index(f[0]) if f[0] in said else len(said))


#: "When is the dentist and where is it", "where is the dentist, and when": a second question of the same thing.
_AND_ASKED = re.compile(r"(?:,|\band\b)(?: (?:also|then))? (?P<asks>when|where|what (?:time|day|date))(?: (?:is|was|are|were)(?: (?:it|that|they|this))?)?\W*$")
_FIRST_ASKED = re.compile(r"\W*(?:so |and |ok )*(?P<asks>when|where|what (?:time|day|date))\b")


def _by_shape(words: _Words, fields: dict[str, Field]) -> list[str]:
    first, second = _FIRST_ASKED.match(words.text), _AND_ASKED.search(words.text)
    if first and second and (first["asks"] == "where") != (second["asks"] == "where"):
        both = [next((k for k in keys if k in fields), "") for keys in (_ASKED_WHEN, _ASKED_WHERE)]
        #: Not of a note: the day it was written and its category answer neither.
        if all(both) and both[0] != "created_at":
            words.take(_AND_ASKED)
            words.take(r"(?:when|where|what (?:time|day|date)) (?:is|are|was|were)")
            return both if second["asks"] == "where" else both[::-1]
    for pattern, keys in _ASKED:
        key = next((k for k in keys if k in fields), "")
        if key and words.take(pattern):
            return [key]
    return []


#: "Address book" is the contacts, and no thing's address.
_KIND_NAMES = frozenset(name for kind in KINDS.values() for name in kind.called)


def _fields(words: _Words, kind: str, book: Book) -> list[str] | None:
    """The fields the question asks of a thing of this kind, taken out of its words; None when it asks for none."""
    fields = book.fields(kind)
    #: "Read my goals", "open the standup note": a thing to do with it, and not how often it was done.
    if re.match(r"(?:please |can you |just )*(?:read|open|view)\b", words.text) or words.text.strip() in _KIND_NAMES:
        return None
    if words.take(_DETAILS):
        return []
    return _asked_of(words, kind, fields)


#: A reminder's document is a column of a table: "what documents do I have about harbor" asks for documents.
_COLUMN_ONLY = frozenset(("document", "documents", "doc", "docs"))


def _asked_of(words: _Words, kind: str, fields: dict[str, Field]) -> list[str] | None:
    if fields.keys() & {"due_at", "target_date"} and words.take(r"(?:is |are )?(?:overdue|late|past due)"):
        return ["late"]
    out = _by_shape(words, fields)
    if out and kind == "chat":
        words.take(r"start(?:ed)?")  # the app's own word for when a chat was made; a note's "started" is what it tells of
    called: dict[str, Field] = {name: f for f in reversed(list(fields.values())) for name in f.called}
    own = set(KINDS[kind].called)
    named = set(called) - own - _COLUMN_ONLY
    while found := words.take(rf"(?P<what>{_any_of(named)})"):
        one = called[found["what"]].key
        #: "How many words", "when is it due", "what is its phone number": the name beats what "when" alone was taken for.
        if one not in out:
            out = [one] if len(out) < 2 else [*out, one]
    return None if kind == "note" and _of_what_it_says(out, " ".join([words.text, *words.taken])) else out or None


_WRITTEN = re.compile(r"\b(?:notes?|entry|wr[io]te|written|made?|make|create[d]?|add(?:ed)?|saved?|start(?:ed)?)\b")
_A_DAY = re.compile(r"\b(?:when|date|day|time|age|old|long|creation)\b")
_FILED = re.compile(r"\b(?:notes?|entry|filed?|kept|keep|saved?|stored?|category|folder|under)\b")


def _of_what_it_says(asked: list[str], text: str) -> bool:
    """A note's own words are asked for, and not a fact of the note: "when is the exam" is not the day it was written,
    "what have I saved about running" is no day at all, and "where is the wifi password" is not its category."""
    if asked == ["created_at"]:
        return not (_WRITTEN.search(text) and _A_DAY.search(text))
    return asked == ["category"] and "where" in text.split() and not _FILED.search(text)


def _left(words: _Words) -> list[str]:
    return [w for w in words.left() if w not in ("called", "titled", "named", "tell", "exactly")]


def _of(text: str, kind: str, row: dict | None, title: str, book: Book, took: list[str] | None = None) -> tuple[list[str], list[str]] | None:
    """(the fields asked, the words not read) of the question taken as being about this thing."""
    words = _Words(text)
    if title:
        words.take(re.compile(rf"(?<!\w)(?:the |my )?{re.escape(title)}(?:'s|s')?(?!\w)"))
    asked = _fields(words, kind, book)
    if asked is None:
        return None
    if took is not None:
        took.extend(w for said in words.taken for w in said.split() if len(w) > 3 and w not in _FILLER)
    for _ in range(2):
        words.take(_any_of([*KINDS[kind].called, *(w for p in KINDS[kind].parts for w in p.called)]))
    return asked, _left(words)


def _in_name(word: str, row: dict) -> bool:
    short = re.escape(re.sub(r"(?:'s|s'|s)$", "", word))
    return bool(re.search(rf"(?<!\w)(?:{re.escape(word)}|{short})", str(row["_title"]).lower()))


def _by_words(left: list[str], kind: str, book: Book, also: Iterable[str] = ()) -> dict | None:
    """The one thing whose name holds every word left: "the dentist appointment", "priyas"."""
    if not left or len(left) > 6:
        return None
    met = [r for r in book.rows(kind) if all(_in_name(w, r) for w in left)]
    for closer in (
        lambda r: any(_in_name(w, r) for w in also),  # "the harbor checklist": a word taken for a field is in the name of one of them
        lambda r: r.get("done") is False,  # the one still open
        lambda r: len(re.findall(r"\w+", r["_title"])) == len(left),  # the only one named by just these words
    ):
        met = met if len(met) < 2 else [r for r in met if closer(r)] or met
    return met[0] if len(met) == 1 else None


_ON_A_SUBJECT = re.compile(r"^(?:and |so |ok )*(?:what|how much|anything)(?: else)? (?:have|did|do) (?:i|we) (?:ever )?(?:(?P<knows>know|have|got)|written|write|saved?|noted?|said|say|put|kept|jotted|jot) (?:down )?(?:about|on)\b")


def read(text: str, book: Book, said: list[str], before: Plan | None) -> Plan | None:
    """The question as one thing's fields, or None where it names no one thing or asks nothing of it."""
    #: "What have I written about Tom" is what the notes say of a subject, not a fact of the one so called; "what do I know
    #: about Tom" is of the person too, and of a reminder that names Lisbon it is not.
    subject = _ON_A_SUBJECT.match(text)
    if subject and not subject["knows"]:
        return None
    if ASKS_WHAT_IS_IN.match(text):
        return None
    #: "Do I have a reminder about the rent" asks whether there is one, and which.
    if re.match(r"(?:do i have|have i got|is there|are there|did i (?:set|make|add)(?: up)?) (?:an?|any)\b", text):
        return None
    #: "Find my notes about harbor" asks for the notes, and not what the reminder about harbor is about.
    if said == ["note"] and re.search(r"\b(?:notes|entries|pages) (?:about|on)\b", text):
        return None
    if re.search(r"\b(?:compare|or|versus|vs|than|how many (?:notes|reminders|files))\b", text) and not _DETAILS.search(text):
        return None
    #: "Who wrote Thinking in Systems" asks for a person, which no field of a note holds.
    only = ("contact",) if subject or re.match(r"who\b", text) else tuple(KINDS)
    told = _of_the_last(text, book, before) or _by_title(text, book, said, only)
    if told is None and not re.search(r"\b(?:not (?:in|on|under)|no|without|missing|lacking)\b", text):
        told = _by_its_words(text, book, said, only)
    return told


def _of_the_last(text: str, book: Book, before: Plan | None) -> Plan | None:
    """"When was it made": of the one thing the last answer was."""
    if before is None or not re.search(r"\b(?:it|that|this|its|that one|this one)\b", text):
        return None
    row = query_run.one(before, book)
    if row is None:
        return None
    got = _of(re.sub(r"\b(?:it|that|this|its)(?: one)?\b", " ", text), before.kind, row, "", book)
    return _plan(before.kind, row, got[0]) if got and not got[1] else None


def _in_the_plural(kind: str, text: str) -> bool:
    return bool(_word(_any_of(w for w in KINDS[kind].called if w.endswith("s"))).search(text))


def _by_title(text: str, book: Book, said: list[str], only: tuple[str, ...]) -> Plan | None:
    for kind, row, title in _whole(text, book, said):
        if kind not in only or " " not in title and _in_the_plural(kind, text):
            continue
        got = _of(text, kind, row, title, book)
        if got and not got[1]:
            return _plan(kind, row, got[0])
    return None


def _by_its_words(text: str, book: Book, said: list[str], only: tuple[str, ...]) -> Plan | None:
    #: "What's left on the harbor checklist" is asked of a note as readily as of a goal.
    ticked = bool(re.search(r"\b(?:what is left|left to do|still to do|checklist|unticked)\b", text))
    kinds = [*said, *(["note"] if ticked else []), "contact", "reminder", "goal", "bookmark"]
    for kind in dict.fromkeys(kinds):
        #: "The notes tagged bread" is of several: one thing is not asked for in the plural.
        if kind not in only or kind in ("tag", "category", "space") or _in_the_plural(kind, text):
            continue
        took: list[str] = []
        got = _of(text, kind, None, "", book, took)
        if not got or any(w in _FILLER for w in got[1]):
            continue
        row = _by_words(got[1], kind, book, took)
        if row is not None and (kind != "note" or "note" in said or row["left"]):
            return _plan(kind, row, got[0])
    return None


def _plan(kind: str, row: dict, asked: list[str]) -> Plan:
    return Plan(kind, agg="tell", tells=tuple(asked), name=row["_open"])
