"""One question, or a string of them, answered from the notebook as tables: read, run and said (L-chat-3660). The Chat,
the Ask box and the Statistics page's ask box all call `answer`, so they give one figure."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime
from functools import cache

from sqlalchemy.orm import Session

from tessellate.ai import intent, note_order, query_follow, query_kinds, query_layout, query_read, query_run, query_say, query_tell
from tessellate.ai.query_read import Cond, Plan, Unread
from tessellate.ai.query_say import Said


#: What a plan answers with one figure.
FIGURES = frozenset({"count", "days", "sum", "average", "median"})


#: What is asked of the app or of one thing, not of a table's rows, one asking to a line.
_NOT_ROWS = re.compile("|".join((
    r"^(?:please |can you |could you )*(?:make|create|write|draft|compose|generate) (?:me |up )?(?:an?|another|some|new)\b(?! (?:list|table|count) of\b)",
    r"^what (?:i )?(?:have|do|did) (?:i )?(?:not|never) (?:been )?us(?:ed?|ing)\b",
    r"^how (?:do|can|could|would|should) (?:i|you)\b",
    r"^how to\b",
    r"^how long(?: is (?:it|that))? (?:altogether|in (?:total|all))$",
    r"\bhow many (?:new|old|recent|latest|total) notes\b",
    r"\bpages (?:did|have) i read\b",
    r"^how much (?:is|was|are|were|does|do|did|will) (?!.*\b(?:space|storage|room|audio|time)\b)",
    r"\bhow many times (?:have|did|do) i (?:ever )?(?:mention|write|wr[io]te|say|talk)\w*\b",
    r"\b(?:in a row|consecutive(?:ly)?|streaks?)\b",
    r"^(?:open|show|read|close)(?: me)? (?:it|this|that|them)$",
    #: How the app behaves is the help's, not a count of the rows: "how do reminders work", "can a note be shared".
    r"\bhow (?:do|does) .+ work\b",
    r"^what (?:does|do) (?:\w+ ){1,3}do\b",
    r"^how \w+(?: \w+)? can\b",
    r"^(?:can|could) (?:a|an)\b.* be\b",
)))


#: "And for how long" names no thing: it goes on from the note just told of.
_BARE_HOW_LONG = re.compile(r"^(?:(?:and|so|but) )*(?:for )?how long")


#: The thing on the screen, which the caller knows and this reader does not.
_THE_OPEN_ONE = re.compile(r"\b(?:in|on|about|of|is) (?:this|that) (?:note|page|document|doc|board|map|one)\b")
#: "How many is that" after an answer these tables did not give counts what it showed, and not every note.
_HOW_MANY_THAT = re.compile(r"^(?:(?:and|so|but|ok) )*how many (?:is|are|was|were) (?:that|those|these|they)\b")


#: A question to be told yes or no first: "any lacking tags", "do i have files over 5 mb".
_YES_OR_NO = re.compile(r"(?:so |and |ok |are |is |have |has |got |do |did |there |i |we |my |you )*(?:any\b|(?<=have )(?!to\b)|(?<=there )(?=\w)|(?<=got )(?=\w))")


@cache
def _ordered() -> re.Pattern[str]:
    """ "Tag all of them", "link these", "note this down": a kind's own name said as a verb is an order, and no list of that kind."""
    named = "|".join(sorted({re.escape(kind.one) for kind in query_kinds.KINDS.values()}))
    return re.compile(rf"^(?:(?:please|now|and|then|ok|okay|just|can you|could you) )*(?:{named}) (?:(?:down|up) )?(?:(?:all|both|each|any|some|most)(?: of)? )?"
                      r"(?:(?:them|it|these|those|everything|(?:my|the) \w+ (?:as|with))\b|(?:this|that)(?: (?:down|as|with|one|note|too|for me|please)\b.*)?$)")


@cache
def _what_it_is() -> re.Pattern[str]:
    """ "What is a board", the word explained, and "where is the map", the open one: neither is a list of them all."""
    named = "|".join(sorted({re.escape(name) for kind in query_kinds.KINDS.values() for name in (kind.one, *(called for part in kind.parts for called in part.called))}, key=len, reverse=True))
    return re.compile(rf"what(?: is|'s|s| are) an? (?:{named})|(?:what|where)(?: is|'s|s)(?: on)? the (?:mind ?map|map|board|whiteboard)")


def asks_what_it_is(question: str) -> bool:
    """Chat has a word for each ("a board is a pannable canvas"); Statistics, which has none, says which there are."""
    return bool(_what_it_is().fullmatch(query_read.plain(question).strip(" ?.")))


def _another_readers(text: str, before: Plan | None) -> bool:
    """How to do a thing, a run of days, an order, and what "it" or "that" is with nothing here before it."""
    if _NOT_ROWS.search(text) or _ordered().match(text) or intent.asks_the_kind(text):
        return True
    if _HOW_MANY_THAT.match(text):
        return before is None or before.agg == "tell"
    return before is None and bool(_THE_OPEN_ONE.search(text) or _BARE_HOW_LONG.fullmatch(text.strip(" ?.")))


def understood(question: str, book: query_kinds.Book, before: Plan | None = None) -> Plan | Unread | None:
    """The question as a plan, what stopped it when it is plainly one of these, or None when it is not."""
    text = query_read.plain(query_layout.counted_sentence(question))
    #: "How many words in “the quick brown fox”" is of the words in the question, not of the notebook.
    if _another_readers(text, before):
        return None
    if not text or len(text) > 300 or re.search(r"\b(?:words|letters|characters)(?: are)?(?: there)? in \"", text):
        return None
    for tried in dict.fromkeys((text, query_read._respelled(text, book))):
        if (got := _read_plain(tried, book, before)) is not None and not isinstance(got, Unread):
            return replace(got, asks_any=bool(_YES_OR_NO.match(tried)) and not got.sides)
    return _read_plain(text, book, before)


def _read_plain(text: str, book: query_kinds.Book, before: Plan | None) -> Plan | Unread | None:
    said = query_read._in_turn(text, [key for _, key in query_read._kinds_said(text)])
    if (told := query_tell.read(text, book, said, before)) is not None:
        return told
    if (against := query_follow.against(text, book, before)) is not None:
        return against
    if before is not None and (on := query_follow.go_on(text, book, before, said)) is not None:
        return on
    best, tried = query_read._best(text, book, said or tuple(query_kinds.KINDS))
    if best is not None and query_read._enough(best, text, bool(said)):
        return query_read._settled(best, text)
    if said:
        return query_read._unread(text, tried)
    if hit := re.search(r"\bhow many (?P<what>[a-z][\w-]*(?: [\w-]+)?) (?:do|have|has|are|did|does)\b|\bhow many (?P<bare>[a-z][\w-]*)$", text):
        return Unread(((hit["what"] or hit["bare"]),), "kind")
    return None


def plan_of(earlier: Iterable[str], book: query_kinds.Book) -> Plan | None:
    """The last question's plan, each read after the one before it; a question that is none of these ends the string."""
    plan: Plan | None = None
    for asked in earlier:
        got = understood(asked, book, plan)
        plan = got if isinstance(got, Plan) else None
    return plan


def read(question: str, session: Session, now: datetime, earlier: Iterable[str] = ()) -> tuple[Plan | Unread | None, query_kinds.Book]:
    book = query_kinds.book(session, now)
    return understood(question, book, plan_of(earlier, book)), book


def by_its_place(question: str) -> bool:
    """ "My 5th note", "the first note I wrote": the reader of a note's place (`note_order`) says it, the day and the year."""
    placed = note_order.read(question.strip().lower())
    return placed is not None and (placed.n > 1 or not placed.newest)


def answer(question: str, session: Session, now: datetime, earlier: Iterable[str] = ()) -> Said | Unread | None:
    got, book = read(question, session, now, earlier)
    return query_say.say(_as_written(got, question, book), book) if isinstance(got, Plan) else got


def _as_written(plan: Plan, question: str, book: query_kinds.Book) -> Plan:
    """The plan with each word looked for in the capitals it was asked in, or the notes write it in: "about lisbon" is "about Lisbon"."""
    def spelt(word: str) -> str:
        typed = re.search(re.escape(word), question, re.I)
        if typed and typed[0] != word:
            return typed[0]
        held = [note["content"] for note in book.rows("note") if word in note["content"].lower()]
        inside = re.compile(rf"(?<=[a-z,;] ){re.escape(word)}\b", re.I)
        found = Counter(hit for content in held for hit in inside.findall(content))
        #: Only ever at the start of a line, and never small: "Lisbon itinerary", "Lisbon first ideas".
        if not found and len(held) > 1:
            found = Counter(hit for content in held for hit in re.findall(rf"\b{re.escape(word)}\b", content, re.I))
        return word if found[word] >= found.total() / 2 else found.most_common(1)[0][0]

    said = lambda c: replace(c, said=c.said.replace(c.value, spelt(c.value))) if c.op in ("says", "silent") and isinstance(c.value, str) else c  # noqa: E731
    return replace(plan, conds=tuple(map(said, plan.conds)), sides=tuple(_as_written(side, question, book) for side in plan.sides))


def nearest(question: str, book: query_kinds.Book) -> Said | None:
    """How many notes there are of what a question names ("summarise my garden notes"), where the question itself is
    none a table answers: a category, tag or space in it, else the word of it the fewest notes say."""
    words = [w.strip("'").removesuffix("'s") for w in re.findall(r"[\w'&-]+", question.lower())]
    for key, said in (("category", "in {}"), ("tags", "tagged {}"), ("space", "in {}")):
        held = book.values("note", key)
        runs = (" ".join(words[at:at + size]) for size in (3, 2, 1) for at in range(len(words) - size + 1))
        if name := next((held[run] for run in runs if run in held and len(run) > 2), None):
            return query_say.say(Plan("note", conds=(Cond(key, "is", name, said.format(name)),), agg="count"), book)
    counts = [query_say.say(Plan("note", conds=(Cond("", "says", w, f"that mention {w}"),), agg="count"), book) for w in dict.fromkeys(words) if len(w) > 2 and not query_read.says_little(w)]
    return min((one for one in counts if one.value), key=lambda one: one.value, default=None)


#: What a note's card says of it already; a list of notes asked for by anything else keeps its words.
_ON_A_CARD = {"title", "created_at", "category", "words", "tags", "space"}


def _plain(value: object) -> object:
    return value.isoformat() if isinstance(value, datetime) else value


#: The day a thing was made is the table's own date column.
_KEY = {"created_at": "date"}


def _columns(plan: Plan, kind: query_kinds.Kind, fields: dict[str, query_kinds.Field]) -> list[str]:
    """What is shown beside each name: what was asked about, then what this kind shows by itself."""
    asked = [*plan.table, plan.sort, *(c.key for c in plan.conds if c.op != "lacks"), *plan.tells]
    keys = [*(["created_at"] if kind.key == "note" else []), *(k for k in asked if k not in ("title", "name")), *kind.shows]
    return [k for k in dict.fromkeys(keys) if k in fields and fields[k].type != "dates"]


def result(said: Said, book: query_kinds.Book) -> dict:
    """The answer's rows as plain JSON, in the shape the chat's layouts and the model's `read_records` read."""
    plan, found = said.plan, said.found
    kind = query_kinds.KINDS[plan.kind]
    fields = book.fields(plan.kind)
    out = {"table": f"{kind.key}s", "noun": [kind.one, kind.many], "sentence": said.plain.partition("\n")[0], "total": found.total if found else None, "value": said.value, "agg": plan.agg, "group": plan.group, "groups": [], "columns": [], "rows": []}
    if found is None:
        return out
    if plan.group:
        return {**out, "groups": [{"key": name or "None", "count": int(n) if plan.agg == "count" else n} for name, n, _ in found.groups]}
    keys = _columns(plan, kind, fields)
    headers = {"date": "date", "number": "number", "bytes": "number", "ms": "number"}
    out["columns"] = [{"key": "title", "header": "Name", "type": "text"}, *({"key": _KEY.get(k, k), "header": fields[k].called[0].capitalize(), "type": headers.get(fields[k].type, "text")} for k in keys)]
    out["ranked"] = _KEY.get(plan.sort, plan.sort) if plan.sort in keys and headers.get(fields[plan.sort].type) == "number" else ""
    listed = found.rows if not plan.agg or plan.agg == "tell" else []
    out["rows"] = [{"title": r["_title"], **{_KEY.get(k, k): _plain(r.get(k)) for k in keys}, "_note": r["id"] if kind.key == "note" else None, "_link": r["_open"]} for r in listed]
    return out


def on_cards(said: Said) -> bool:
    """Whether the notes of a list are better drawn as their cards: nothing was asked of them that a card leaves out."""
    plan, found = said.plan, said.found
    return bool(found and plan.kind == "note" and not plan.agg and not plan.group and len(found.rows) > 1 and {k for k in (plan.sort, *plan.tells, *(c.key for c in plan.conds if c.op != "lacks")) if k} <= _ON_A_CARD)


def these(phrase: str, session: Session, now: datetime) -> tuple[list[int], str] | None:
    """The ids of the notes a phrase describes by their fields ("untagged notes") and how that is said ("with no tag"), None where it
    names them by their words alone, which the search reads better."""
    plan, book = read(phrase, session, now)
    if not isinstance(plan, Plan) or plan.kind != "note" or plan.agg or plan.group or not plan.conds or any(c.op in ("says", "silent") or c.key == "tags" and c.op == "is" for c in plan.conds):
        return None
    return [row["id"] for row in query_run.run(plan, book).rows], " and ".join(c.said for c in plan.conds)
