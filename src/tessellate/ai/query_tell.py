"""One named thing's own fields: "how big is tern-brochure.pdf", "priya's phone number", "when is the dentist"
(L-chat-3660). The thing is found by its whole title, or by the words left once the field and the kind are taken out."""

from __future__ import annotations

import re
from collections.abc import Iterable

from tessellate.ai import query_run
from tessellate.ai.query_kinds import KINDS, Book, Field
from tessellate.ai.query_read import _FILLER, Plan, _any_of, _word, _Words

_DETAILS = re.compile(r"\b(?:all |the |full |more )*(?:details|specs?|info(?:rmation)?|stats|facts|properties|metadata|particulars)(?: (?:of|on|about|for))?\b|\bdescribe\b")
#: A field asked for by the shape of the question and not by its name: (words, the fields it may be, in order).
_ASKED: tuple[tuple[str, tuple[str, ...]], ...] = (
    (r"what (?:did i|have i|is|was|are) (?:attach(?:ed)?)(?: to)?", ("files",)),
    (r"how many (?:pages|times (?:have i |did i )?(?:opened?|read|looked at|viewed))|how often (?:have i |do i )?open(?:ed)?", ("access_count",)),
    (r"how (?:long|big|large|heavy)(?: is| are| was)?|what size(?: is)?", ("size", "duration_ms", "words", "messages", "steps", "things", "notes")),
    (r"when (?:did i|was|were|is|are)? ?(?:last )?(?:edit(?:ed)?|chang(?:ed)?|updated?|modif(?:y|ied))|last (?:edited|changed|updated|modified)", ("updated_at", "edited_at")),
    (r"when (?:did i|was|were)? ?(?:last )?(?:open(?:ed)?|read|look(?:ed)? at|view(?:ed)?)|last opened", ("last_opened_at", "opened_at")),
    (r"when (?:did i|was|were|have i)? ?(?:finish(?:ed)?|complete(?:d)?|tick(?:ed)? off)", ("done_at",)),
    (r"when (?:did i|was|were|have i)|(?:write|wrote|make|made|create|created|add|added|save|saved|record|recorded|attach|attached)(?= )(?=.*\bwhen\b)", ("created_at",)),
    (r"when (?:is|are)|what (?:time|day|date) (?:is|are)|(?:is |are )?due", ("due_at", "target_date", "birthday", "created_at")),
    (r"how far (?:along|through|on|in)?(?: is| are| am i(?: with| on| through| into)?| have i got(?: with| on)?)?|(?:what|how) is (?:the |my )?progress(?: (?:on|of|with))?|progress (?:on|of|with)|how many steps (?:are |have i )?(?:done|left|finished|completed)|steps (?:left|done|to go)(?: (?:on|of|in|for))?|what is left (?:on|of|in|for)", ("steps_done", "left")),
    (r"where (?:is|are|was)", ("location", "note", "address", "category")),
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
            if key in ("tag", "category", "space"):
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


def _owned(words: str) -> str:
    """A name with an s of its own: "priya's", "priyas"."""
    return rf"{words}(?:'s|s'|s|')?"


def _whole(text: str, book: Book, said: list[str]) -> list[tuple[str, dict, str]]:
    """The things whose whole title stands in the question, those of the kind named first."""
    low = " ".join(text.split())
    found = [(kind, row, title) for title, kind, row in _titles(book) if title in low and re.search(rf"(?<!\w){re.escape(title)}(?:'s|s')?(?!\w)", low)]
    longest = max((len(t) for _, _, t in found), default=0)
    found = [f for f in found if len(f[2]) >= longest - 5]
    return sorted(found, key=lambda f: said.index(f[0]) if f[0] in said else len(said))


def _fields(words: _Words, kind: str, book: Book) -> list[str] | None:
    """The fields the question asks of a thing of this kind, taken out of its words; None when it asks for none."""
    fields = book.fields(kind)
    if words.take(_DETAILS):
        return []
    if any(k in fields for k in ("due_at", "target_date")) and words.take(r"(?:is |are )?(?:overdue|late|past due)"):
        return ["late"]
    out: list[str] = []
    called: dict[str, Field] = {name: f for f in reversed(list(fields.values())) for name in f.called}
    own = set(KINDS[kind].called)
    for pattern, keys in _ASKED:
        key = next((k for k in keys if k in fields), "")
        if key and words.take(pattern):
            out.append(key)
            break
    named = {w for w in called if w not in own}
    while found := words.take(rf"(?P<what>{_any_of(named)})"):
        one = called[found["what"]].key
        #: "How many words", "when is it due", "what is its phone number": the name beats what "when" alone was taken for.
        if one not in out:
            out = [one] if len(out) < 2 else [*out, one]
    #: "When is the exam" is asked of what the note says, not of the day it was written.
    if kind == "note" and out == ["created_at"] and not re.search(r"\b(?:notes?|entry|wr[io]te|written|made?|make|create[d]?|add(?:ed)?|saved?|start(?:ed)?)\b", " ".join([words.text, *words.taken])):
        return None
    return out or None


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


def _by_words(left: list[str], kind: str, book: Book, also: Iterable[str] = ()) -> dict | None:
    """The one thing whose name holds every word left: "the dentist appointment", "priyas"."""
    def held(word: str, name: str) -> bool:
        stem = re.escape(word)
        short = re.escape(re.sub(r"(?:'s|s'|s)$", "", word))
        return bool(re.search(rf"(?<!\w)(?:{stem}|{short})", name))

    if not left or len(left) > 6:
        return None
    met = [r for r in book.rows(kind) if all(held(w, str(r["_title"]).lower()) for w in left)]
    if len(met) > 1 and also:  # "the harbor checklist": a word taken for a field is in the name of one of them
        met = [r for r in met if any(held(w, str(r["_title"]).lower()) for w in also)] or met
    if len(met) > 1:  # the one still open, or the only one named by just these words
        met = [r for r in met if r.get("done") is False] or met
        whole = [r for r in met if len(re.findall(r"\w+", r["_title"])) == len(left)]
        met = whole or met
    return met[0] if len(met) == 1 else None


def read(text: str, book: Book, said: list[str], before: Plan | None) -> Plan | None:
    """The question as one thing's fields, or None where it names no one thing or asks nothing of it."""
    #: "Who wrote Thinking in Systems" asks for a person, which no field of a note holds.
    who = bool(re.match(r"who\b", text))
    if re.search(r"\b(?:compare|or|versus|vs|than|how many (?:notes|reminders|files))\b", text) and not _DETAILS.search(text):
        return None
    if before is not None and re.search(r"\b(?:it|that|this|its|that one|this one)\b", text):
        row = query_run.one(before, book)
        if row is not None and (got := _of(re.sub(r"\b(?:it|that|this|its)(?: one)?\b", " ", text), before.kind, row, "", book)) and not got[1]:
            return _plan(before.kind, row, got[0])
    for kind, row, title in _whole(text, book, said):
        if who and kind != "contact":
            continue
        plural = _word(_any_of(w for w in KINDS[kind].called if w.endswith("s"))).search(text)
        if plural and " " not in title:
            continue
        got = _of(text, kind, row, title, book)
        if got and not got[1]:
            return _plan(kind, row, got[0])
    if re.search(r"\b(?:not (?:in|on|under)|no|without|missing|lacking)\b", text):
        return None
    #: "What's left on the harbor checklist" is asked of a note as readily as of a goal.
    ticked = bool(re.search(r"\b(?:what is left|left to do|still to do|checklist|unticked)\b", text))
    for kind in dict.fromkeys([*said, *(["note"] if ticked else []), "contact", "reminder", "goal", "bookmark"]):
        if who and kind != "contact" or kind in ("tag", "category", "space") or kind == "note" and "note" not in said and not ticked:
            continue
        #: "The notes tagged bread" is of several: one thing is not asked for in the plural.
        if _word(_any_of(w for w in KINDS[kind].called if w.endswith("s"))).search(text):
            continue
        took: list[str] = []
        got = _of(text, kind, None, "", book, took)
        if got and got[1] and not any(w in _FILLER for w in got[1]) and (row := _by_words(got[1], kind, book, took)) is not None and (kind != "note" or "note" in said or row["left"]):
            return _plan(kind, row, got[0])
    return None


def _plan(kind: str, row: dict, asked: list[str]) -> Plan:
    return Plan(kind, agg="tell", tells=tuple(asked), name=row["_open"])
