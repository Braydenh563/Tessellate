"""An act over the notes a phrase describes ("archive my notes from January", "delete all empty notes",
"tag everything I wrote last week as recent"), by one reader for every such act (L-chat-7401).

The phrase is read as the question it would be ("my notes from January"): `query_answer` gives the plan and the rows, so
an act reaches the very notes the same words list. Private, sealed, binned and archived notes and boards are in
none of its rows, so none is touched, named or counted. A phrase the tables do not read, or that names its notes by their
words alone, stays the older reader's (`older`). The card says how many and which; a set is one Confirm and one Undo."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import commands_targets, query_answer, query_kinds, query_run, set_limits, set_spare, set_words
from tessellate.ai.query_read import Cond, Plan
from tessellate.core import clock
from tessellate.core.calendar_words import MONTH_ALT
from tessellate.core.lazyre import lazy_compile
from tessellate.core.calendar_words import ORDINALS
from tessellate.core.listing import listed
from tessellate.core.limits import CHANGE_MAX

#: What a phrase with no condition is refused with, by name of every way to say it ("delete everything", `api/chat_service_first`).
DELETE_ALL_LINE = ("I will not delete everything in one go. Name one note instead, for example “delete the boiler note”: "
                   "it waits for your Confirm, and Undo brings it back.")

# --- which notes -------------------------------------------------------------------------------

_POSSESSIVE = lazy_compile(r"\b(yesterday|today|(?:last|this) (?:week|month|year)|(?:mon|tues|wednes|thurs|fri|satur|sun)day)'?s(?= )", re.IGNORECASE)
_NAMED = lazy_compile(rf"^{set_words.ALL_OF}(?P<mods>(?:\S+\s+){{1,3}})(?:notes|entries)(?P<rest>(?:\s+\S.*)?)$", re.IGNORECASE)
#: "The January notes", "the old January notes": a month before the noun is when they were made.
_OF_A_MONTH = lazy_compile(rf"^{set_words.ALL_OF}(?:old\s+)?(?P<when>(?:{MONTH_ALT})(?: \d{{4}})?|(?:19|20)\d\d)\s+(?:notes|entries)(?P<rest>(?:\s+\S.*)?)$", re.IGNORECASE)
#: What "in the Archive" is said as; the notes there are in no other set.
_ARCHIVED = lazy_compile(r"\s*\b(?:(?:that are |which are )?in (?:the |my )?archive|archived)\b", re.IGNORECASE)
#: Notes Chat never changes, said outright.
_PRIVATE = lazy_compile(rf"^{set_words.ALL_OF}(?:private|locked|sealed|secret)\s+(?:notes?|entries)\b", re.IGNORECASE)
PRIVATE_LINE = "I never read or change a private note from Chat. Open it from Private notes to change it there."
#: A vague word and what it is taken to mean, which the card then says.
_VAGUE = ((lazy_compile(r"^(?P<of>.*?)\b(?:short|tiny|little)\s+(?P<notes>notes|entries)\b", re.IGNORECASE), "under 20 words"),
          (lazy_compile(r"^(?P<of>.*?)\b(?:long|lengthy|big)\s+(?P<notes>notes|entries)\b", re.IGNORECASE), "over 300 words"),
          (lazy_compile(r"^(?P<of>.*?)\b(?:old|stale|ancient)\s+(?P<notes>notes|entries)\b", re.IGNORECASE), "older than a year"))
_TAG_SAID = lazy_compile(r"\b(?:tag(?:ged|s)?|label(?:l?ed|s)?)\b|#", re.IGNORECASE)


def _tried(phrase: str):  # noqa: ANN202
    """The phrase in the words a question is asked in, then "trip notes from last week" as "notes about trip from last week"."""
    said = " ".join(_POSSESSIVE.sub(r"\1's", _ARCHIVED.sub("", phrase)).split())
    said = re.sub(r"\b(?:ones|stuff)\b", "notes", said, count=1, flags=re.I)
    if one := set_words.THE_ONE.match(said):
        said = f"notes {one.group('rest')}"
    for vague, meant in _VAGUE:
        if vague.match(said):
            said = vague.sub(rf"\g<of>\g<notes> {meant}", said)
    everything = set_words.EVERYTHING.match(said)
    yield f"all notes{everything.group('rest')}" if everything else said
    if month := _OF_A_MONTH.match(said):
        yield f"notes from {month.group('when')}{month.group('rest')}"
    if named := _NAMED.match(said):
        yield f"notes about {named.group('mods').strip()}{named.group('rest')}"


def _book(session: Session, now: datetime, archived: bool) -> query_kinds.Book:
    if not archived:
        return query_kinds.book(session, now)
    held = query_kinds.Book(session, clock.on_users_zone(now))
    held.archived = True
    return held


_NOTS = ("not", "silent", "lacks", "idle", "false")


def _lost_a_not(said: str, plan: Plan) -> bool:
    """A "not" no condition took: the plan is then of the very notes meant to be kept."""
    return len(set_words.NEGATIVE.findall(said)) > sum(c.op in _NOTS for c in plan.conds)


def _planned(phrase: str, book: query_kinds.Book) -> Plan | None:
    for said in _tried(phrase):
        got = query_answer.understood(said, book)
        if isinstance(got, Plan) and got.kind == "note" and not (got.agg or got.group or got.part or got.sides) and not _lost_a_not(said, got):
            return got
    return None


def reads_as(phrase: str, book: query_kinds.Book) -> set[int] | None:
    """The ids of the notes a phrase describes, or None when it is not read."""
    plan = _planned(phrase, book) if set_words.is_a_set(phrase) else None
    return None if plan is None else {row["id"] for row in query_run.run(plan, book).rows}


def _titled(phrase: str, book: query_kinds.Book) -> tuple[Plan, str, set[int]] | None:
    """(the plan of the rest of the phrase, the words, the notes with them all in their titles), where two or more have."""
    found = set_words.TITLED.match(phrase)
    if not found:
        return None
    wanted = set_spare.stems(found.group("what"))
    held = {row["id"] for row in book.rows("note") if wanted <= set_spare.stems(str(row.get("title") or ""))}
    label = f"called “{found.group('what')}”"
    if len(held) < 2:
        #: "My recipes": what is tagged or filed so, where that is one set of notes.
        kinds = {frozenset(ids) for ids in set_spare.meanings(found.group("what"), book) if ids != held}
        if len(kinds) == 1 and held <= next(iter(kinds)):
            held, label = set(next(iter(kinds))), f"under “{found.group('what')}”"
    rest = _planned(f"all notes{found.group('rest')}", book) if found.group("rest") else Plan("note")
    return (rest, label, held) if len(held) > 1 and rest is not None else None


def _by_words(plan: Plan, phrase: str) -> bool:
    """Named by words alone ("my trip notes"): the search reads those better, a tag of that name with them."""
    return bool(plan.conds) and not plan.limit and all(c.op in ("says", "silent") or c.key == "tags" and c.op == "is" and not _TAG_SAID.search(phrase) for c in plan.conds)


def _is_a_title(phrase: str, book: query_kinds.Book) -> bool:
    """"The work notes", where one note is called "Work notes"."""
    name = re.sub(r"^(?:(?:the|my|our)\s+)+", "", phrase, flags=re.I).lower()
    return any((row.get("title") or "").strip().lower() == name for row in book.rows("note"))


def _reader(session: Session, rows: list[dict], book: query_kinds.Book, helpers: dict) -> set_spare.Reader:
    return set_spare.Reader(rows, book, session, helpers, _planned, lambda plan, found: _Set(plan, found, "").noun(2))


# --- how it is said ----------------------------------------------------------------------------

_LEADS = {("created_at", True): "newest", ("created_at", False): "oldest", ("words", True): "longest", ("words", False): "shortest", ("updated_at", True): "last edited"}


def _cond_said(cond: Cond) -> str:
    if not cond.said.startswith("made "):
        return cond.said
    when = cond.said.removeprefix("made ")
    return when if when.startswith("from ") else f"from {when}" if re.match(r"(?:last|this|yesterday|today)\b", when) else cond.said


def _lead(plan: Plan) -> str:
    """"Newest", and "third oldest" for the one that far along."""
    lead = _LEADS.get((plan.sort, plan.down), "") if plan.limit else ""
    along = next((word for word, n in ORDINALS.items() if n == plan.skip + 1 and word.isalpha()), f"number {plan.skip + 1}") if plan.skip else ""
    return f"{along} {lead}".strip() if lead else ""


class _Set:
    """The notes an act is on and the words for them: "2 notes from January"."""

    def __init__(self, plan: Plan, rows: list[dict], but: str, archived: bool = False, called: str = "", part: bool = False) -> None:
        self.rows, self.found, self.but = rows, len(rows), but
        self.first = " ".join(c.said for c in plan.conds if c.first)
        self.after = " and ".join([*([called] if called else []), *(_cond_said(c) for c in plan.conds if not c.first and c.said)])
        self.part = part
        self.lead = _lead(plan)
        self.whole = not plan.conds and not plan.limit and not called
        self.archived = archived

    def noun(self, n: int) -> str:
        return " ".join(filter(None, ["archived" if self.archived else "", self.first, "note" if n == 1 else "notes", self.after]))

    def _the_one(self, title: str) -> str:
        only = f"the {self.lead} one" if self.lead else ""
        if not (self.lead or self.but or self.whole) and self.found == 1:
            only = " ".join(filter(None, ("the only", self.first, "one", self.after)))
        return f"the note “{title}”, {only}," if only else f"the note “{title}”"

    def said(self, title: str) -> str:
        n, of = len(self.rows[:CHANGE_MAX]), len(self.rows)
        if n == 1:
            return f"{self._the_one(title).rstrip(',')}{self._apart()}" if self.but else self._the_one(title)
        count = f"{n} of {of}" if of > n else f"all {n}" if self.whole and self.found == n and not self.but else str(n)
        return f"{'the ' if self.lead else ''}{count} {self.lead + ' ' if self.lead else ''}{self.noun(n)}{self._apart()}"

    def _apart(self) -> str:
        if not self.but:
            return ""
        return f", only {self.but}," if self.part else f", leaving out {self.but},"


def _hashed(tags: list[str]) -> str:
    return " ".join(f"#{t}" for t in tags)


def _has(row: dict, tags: list[str]) -> set[str]:
    held = {str(t).casefold() for t in row.get("tags") or ()}
    return held & {t.casefold() for t in tags}


def _only_the_named_tags(parsed: dict, asked: Plan) -> dict:
    """"Untag everything tagged work" takes work off, and no other tag the notes have."""
    if not (parsed.get("bare") and parsed.get("every_tag")):
        return parsed
    tags = [v for c in asked.conds if c.key == "tags" and c.op in ("is", "any") for v in set_spare.cond_values(c)]
    return {**parsed, "every_tag": False, "tags": tags} if tags else parsed


def _still_to_tag(parsed: dict, rows: list[dict]) -> tuple[list[dict], str]:
    tags = parsed.get("tags") or []
    if parsed["intent"] == "untag":
        return [r for r in rows if (r.get("tags") if parsed.get("every_tag") else _has(r, tags))], ""
    return [r for r in rows if len(_has(r, tags)) < len({t.casefold() for t in tags})], f"tagged {_hashed(tags)}"


def _still_to_do(parsed: dict, rows: list[dict]) -> tuple[list[dict], str]:
    """(the notes the act would change, what the rest already are)."""
    intent = parsed["intent"]
    if intent in ("tag", "tag_many", "untag"):
        return _still_to_tag(parsed, rows)
    if intent in ("pin", "unpin"):
        return [r for r in rows if bool(r.get("pinned")) != (intent == "pin")], "in Favourites" if intent == "pin" else ""
    if intent == "move":
        key = "space" if parsed.get("space") else "category"
        return [r for r in rows if str(r.get(key) or "").casefold() != str(parsed[key]).casefold()], f"in {parsed[key]}"
    return rows, ""


def _tag_act(parsed: dict, rows: list[dict], what: str) -> tuple[str, list[dict]]:
    ids, tags = [r["id"] for r in rows], parsed.get("tags") or []
    if parsed["intent"] != "untag":
        return f"Tag {what} {_hashed(tags)}", [{"name": "tag_note", "arguments": {"note_ids": ids, "add": tags}}]
    if parsed.get("every_tag"):
        return f"Take every tag off {what}", [{"name": "tag_note", "arguments": {"note_ids": ids, "remove": sorted({t for r in rows for t in r["tags"]})}}]
    return f"Take {_hashed(tags)} off {what}", [{"name": "tag_note", "arguments": {"note_ids": ids, "remove": tags}}]


def _move_act(session: Session, parsed: dict, ids: list[int], what: str, existing) -> tuple[str, list[dict]]:  # noqa: ANN001
    if parsed.get("space"):
        return f"Move {what} to the {parsed['space']} space", [{"name": "move_notes", "arguments": {"ids": ids, "space": parsed["space"]}}]
    held = existing(session, parsed["category"])
    return f"Move {what} to {held or parsed['category']}{'' if held else ' (a new category)'}", [{"name": "move_notes", "arguments": {"ids": ids, "category": held or parsed["category"]}}]


def _act(session: Session, parsed: dict, rows: list[dict], what: str, existing) -> tuple[str, list[dict]]:  # noqa: ANN001
    """(the card's label, its steps)."""
    intent, ids = parsed["intent"], [r["id"] for r in rows]
    if intent in ("tag", "tag_many", "untag"):
        return _tag_act(parsed, rows, what)
    if intent in ("archive", "unarchive"):
        label = f"Archive {what}" if intent == "archive" else f"Bring back {what} from the Archive"
        return label, [{"name": "archive_note", "arguments": {"note_ids": ids, "archived": intent == "archive"}}]
    if intent in ("pin", "unpin"):
        label = f"Add {what} to Favourites" if intent == "pin" else f"Take {what} out of Favourites"
        return label, [{"name": "pin_note", "arguments": {"note_id": i, "pinned": intent == "pin"}} for i in ids]
    if intent == "delete":
        return f"Move {what} to the bin", [{"name": "delete_note", "arguments": {"note_id": i}} for i in ids]
    return _move_act(session, parsed, ids, what, existing)


def _none(parsed: dict, described: _Set, state: str) -> str:
    """What is said when the set is empty, or all of it is so already."""
    if not described.found:
        where = " in the Archive" if parsed["intent"] == "unarchive" else ""
        return f"I found no {described.noun(1)}{where}{described._apart().rstrip(',')}, so there is nothing to {_DOING[parsed['intent']]}."
    them = f"Your {described.lead or 'only'} {described.noun(1)} is" if described.found == 1 else f"All {described.found} {described.noun(2)} are"
    if state:
        return f"{them} already {state}, so there is nothing to {_DOING[parsed['intent']]}."
    held = "in Favourites" if parsed["intent"] == "unpin" else "tagged" if parsed.get("every_tag") else f"tagged {_hashed(parsed['tags'])}"
    return f"No {described.noun(1)} is {held}, so there is nothing to take {'out' if parsed['intent'] == 'unpin' else 'off'}."


_DOING = {"tag": "tag", "tag_many": "tag", "untag": "take off", "archive": "archive", "unarchive": "bring back", "pin": "add", "unpin": "take out", "delete": "delete", "move": "move"}


def older_or_not(parsed: dict, older: dict | None) -> dict:
    """The older reading's plan, unless it only looked for "notes from the zorgblat era" as if that were a title."""
    if older and (older.get("card") or not re.match(rf"^{set_words.ALL_OF}(?:notes|entries|everything)\s", parsed["phrase"], re.I) or re.search(r"\b(?:about|called|named|on)\b", parsed["phrase"], re.I)):
        return older
    return not_read(parsed)


def not_read(parsed: dict) -> dict:
    """What is said when no reader could tell which notes were meant."""
    return {"line": f"I could not tell which notes “{parsed['phrase']}” means. Name them by a time, a tag, a category or a word in them, like “my notes from last week”."}


def _the_older_readers(asked: Plan | None, named: str, book: query_kinds.Book) -> bool:
    """Whether a phrase the older reader takes too is its own: one not read here, a word to search for, or a title."""
    return asked is None or _by_words(asked, named) or _is_a_title(named, book)


_WHICH = "Which notes? Say them by a time, a tag, a category or a word in them, like “my notes from last week”, or say all my notes."


def _too_many(parsed: dict, asked: Plan, named: str) -> dict | None:
    """What is said to an act on every note there is: never a delete, and the rest only when all of them was said."""
    if asked.conds or asked.limit:
        return None
    if parsed["intent"] == "delete":
        return {"line": DELETE_ALL_LINE}
    if not set_words.EVERY.match(named):
        return {"line": _WHICH}
    return None


def _which_one(rows: list[dict], described: _Set, named: str) -> dict:
    """"The note from yesterday", where there are three."""
    titles = ", ".join(f"“{r['_title']}”" for r in rows[:5]) + (f" and {len(rows) - 5} more" if len(rows) > 5 else "")
    return {"line": f"{len(rows)} {described.noun(2)}: {titles}. Which one? Say its title, or say all of them, like “my {named.split(' ', 1)[1].replace('note', 'notes', 1)}”."}


def _cut(phrase: str) -> tuple[str, str, bool]:
    """(the set, what is left out of it or alone meant, whether it is alone meant)."""
    phrase = set_spare.from_the_top(phrase)
    only = set_words.ONLY.search(phrase)
    cut = only or set_words.EXCEPT.search(phrase)
    if not cut:
        return phrase, "", False
    named, leaving = phrase[: cut.start()].rstrip(" ,"), cut.group("but")
    #: "All but the pinned one of my work notes" is of the work notes: "all" by itself is never the notebook there.
    if not only and _BARE_ALL.fullmatch(named) and (part := set_spare.part_of(leaving)):
        return f"my {part[1]}", part[0], False
    return named, leaving, bool(only)


_BARE_ALL = lazy_compile(r"all|everything|every one|each|all of them", re.IGNORECASE)


def _unread(parsed: dict, named: str, book: query_kinds.Book) -> str:
    """The words of the act no reader took: a limit left in the set's own words, or one that ran into a place or a tag."""
    if parsed.get("dropped"):
        return parsed["dropped"]
    if (left := set_limits.first(_NO_LIMIT.sub(" ", named))):
        return left
    rows = book.rows("note")
    held = {str(r.get(key) or "") for r in rows for key in ("category", "space")} | {str(t) for r in rows for t in r.get("tags") or ()}
    names = [n for n in (parsed.get("category"), parsed.get("space"), *(parsed.get("tags") or ())) if n]
    return next((left for n in names if (left := set_limits.first(n, held) or set_limits.runs_on(n, held))), "")


#: "Without a tag", "that are not pinned": conditions the query reader takes, and counts (`_lost_a_not`).
#: "That have only a picture": what is in a note, which the reader takes as well.
_NO_LIMIT = lazy_compile(r"\b(?:without|not|never|\w+n't|nor|if (?:they|it)(?:'re|'s| are| is) not|(?:with|have|has|having|are|is) (?:only|just))\b", re.IGNORECASE)


def _not_one_set(named: str) -> str:
    """The line for words that no card can be made of: unsaid, private, or two sets in one."""
    if named.startswith(set_words.NOT_SAID):
        return _WHICH
    if _PRIVATE.match(named):
        return PRIVATE_LINE
    two = _TWO_SETS.search(named)
    return _two_sets(named, two) if two else ""


def plan(session: Session, parsed: dict, helpers: dict, now: datetime) -> dict | None:
    """The card for the set, or what there is instead; None when the phrase is the older reader's."""
    named, leaving, only = _cut(parsed["phrase"])
    if line := _not_one_set(named):
        return {"line": line}
    archived = parsed["intent"] == "unarchive" or bool(_ARCHIVED.search(named))
    book = _book(session, now, archived)
    if titled_so := set_words.TITLED_SO.match(named):
        return _titled_so(session, parsed, titled_so["x"], book, helpers, leaving, archived=archived, only=only)
    if left := _unread(parsed, named, book):
        return {"line": set_limits.asks(left)}
    #: "All but the last of the reading logs": the set is said inside what is left out of it.
    if parsed.get("counted") and not (leaving or archived) and (got := _by_count(session, parsed, book, helpers, named)):
        return got
    titled = parsed.get("titled") or bool(leaving) and not parsed["phrase"].startswith(named) and not set_words.is_a_set(named)
    called = _titled(named, book) if titled else None
    if titled:
        return _over(session, parsed, called[0], book, helpers, named, leaving, archived=archived, only=only, called=called[1:]) if called else None
    return _by_fields(session, parsed, book, helpers, (named, leaving, only), archived=archived)


#: "My gym notes or my work notes": two sets, and reading them as one (tagged gym and in Work) is neither.
_TWO_SETS = lazy_compile(r"\s*,?\s+(?:and|or|nor|plus)\s+(?P<second>(?:all )?(?:my|the|our) (?:\S+ ){0,3}?(?:notes|entries|ones)\b.*)$", re.IGNORECASE)


def _two_sets(named: str, two) -> str:  # noqa: ANN001
    first = named[: two.start()].strip(" ,")
    return f"That names two sets of notes, “{first}” and “{two['second']}”, so nothing is planned. Say them one at a time."


def _titled_so(session: Session, parsed: dict, said: str, book: query_kinds.Book, helpers: dict, leaving: str, *, archived: bool, only: bool) -> dict:
    title = said.strip(" \"'“”")
    ids = {r["id"] for r in book.rows("note") if str(r.get("title") or "").strip().casefold() == title.casefold()}
    if not ids:
        return {"line": f"I found no note titled “{title}”, so nothing is planned. For the notes that say it, ask for notes about it."}
    return _over(session, parsed, Plan("note"), book, helpers, "", leaving, archived=archived, only=only, called=(f"titled “{title}”", ids))


_COUNTED_NAME = lazy_compile(rf"^{set_words.ALL_OF}(?:these\s+|those\s+)?(?P<name>(?:[\w'-]+\s+){{0,2}}?[\w'-]+)\s+(?:notes|entries|ones)$", re.IGNORECASE)


def _by_count(session: Session, parsed: dict, book: query_kinds.Book, helpers: dict, named: str) -> dict | None:
    """"The 2 gym notes": planned where one reading of the name (tag, category, title) is that many and none is more;
    else asked. None where the name is not one of notes there are, or says more than a name."""
    found = _COUNTED_NAME.match(named)
    asked = _planned(named, book)
    if not found or asked is not None and not _by_words(asked, named):
        return None
    means = {frozenset(ids) for ids in set_spare.meanings(found["name"], book)}
    if not means:
        return None
    said, number = parsed["counted"]
    most = max(means, key=len)
    exact = [ids for ids in means if len(ids) == number]
    if len(exact) == 1 and len(most) == number:
        return _over(session, parsed, Plan("note"), book, helpers, named, "", archived=False, called=(f"under “{found['name']}”", set(exact[0])))
    every = frozenset().union(*means)
    if len(every) == number:
        return {"line": set_spare.not_one(found["name"])}
    titles = [str(r.get("title") or r.get("_title") or "") for r in book.rows("note") if r["id"] in every]
    return {"line": set_limits.wrong_count(said, number, titles)}


def _set_and_rest(session: Session, named: str, leaving: str, book: query_kinds.Book, helpers: dict) -> tuple[Plan | None, str, str]:
    """(the set, its words, what is left out): "all but the newest work note" is of the work notes, and a "not" that no
    field takes ("the ones not about Lisbon") is what is left out."""
    asked = _planned(named, book)
    if leaving and re.fullmatch(r"all|everything", named, re.I):
        asked = _reader(session, [], book, helpers).of_a_kind(leaving) or asked
    if asked is None and not leaving and (cut := set_words.NOT_THOSE.search(named)):
        return _planned(named[: cut.start()], book), named[: cut.start()], cut.group("but")
    return asked, named, leaving


def _by_fields(session: Session, parsed: dict, book: query_kinds.Book, helpers: dict, said: tuple[str, str, bool], *, archived: bool) -> dict | None:
    named, leaving, only = said
    asked, named, leaving = _set_and_rest(session, named, leaving, book, helpers)
    if parsed["older"] and not leaving and _the_older_readers(asked, named, book):
        return None
    if asked is None:
        return not_read(parsed)
    if (asked.limit or 0) > 1 and set_spare.count_in(named) is None:
        return {"line": "How many of them? Say a number, like “my 3 newest notes”, or a time, like “my notes from last week”."}
    if not (leaving or archived) and (stopped := _too_many(parsed, asked, named)):
        return stopped
    return _over(session, parsed, asked, book, helpers, named, leaving, archived=archived, only=only)


def _over(session: Session, parsed: dict, asked: Plan, book: query_kinds.Book, helpers: dict, named: str, leaving: str,
          *, archived: bool, only: bool = False, called: tuple[str, set[int]] | None = None) -> dict:
    """The card over the notes `asked` finds (of the ones `called` that), less the ones left out, or `only` those."""
    rows = [r for r in query_run.run(asked, book).rows if not called or r["id"] in called[1]]
    parsed = _only_the_named_tags(parsed, asked)
    rows, but, asks = _less(session, rows, asked, book, helpers, (named, leaving, only))
    if asks:
        return {"line": asks}
    described = _Set(asked, rows, but, archived and parsed["intent"] != "unarchive", called[0] if called else "", only)
    if set_words.THE_ONE.match(named) and len(rows) > 1:
        return _which_one(rows, described, named)
    todo, state = _still_to_do(parsed, rows)
    if not todo:
        return {"line": _none(parsed, described, state)}
    if kind := set_spare.outside(parsed["phrase"], {r["id"] for r in todo}, book):
        return {"line": f"I read that as more than your {kind} notes, so nothing is planned. Say which notes by title, tag, category or date."}
    described.rows = todo
    return _drawn(session, parsed, described, state, helpers)


def _not_told(spared: set_spare.Spared, leaving: str, only: bool) -> str:
    """What to ask when the words for what is left out name no note, or more than one set of them."""
    if spared.unread and set_spare.not_which(spared.unread):
        return f"I cannot tell which notes “{spared.unread}” is, so nothing is planned. Say what should stay by title, tag, category or date."
    if spared.unread or only and not spared.ids:
        return f"I found no note {'called' if only else 'to leave out by'} “{spared.unread or leaving}”, so nothing is planned. Say its title, or leave that part off."
    if spared.several:
        return set_spare.not_one(spared.several)
    return ""


def _less(session: Session, rows: list[dict], asked: Plan, book: query_kinds.Book, helpers: dict, said: tuple[str, str, bool]) -> tuple[list[dict], str, str]:
    """(the rows an act is on, what was left out in words, the question back where part of it could not be read)."""
    (named, leaving, only), but = said, ""
    kept = [r for r in rows if r["id"] in set_spare.named_not(asked, named, book)]
    if kept:
        rows, but = [r for r in rows if r not in kept], set_spare.shown(kept)
    if leaving:
        spared = _reader(session, rows, book, helpers).read(leaving, only)
        if asks := _not_told(spared, leaving, only):
            return rows, "", asks
        rows, but = [r for r in rows if (r["id"] in spared.ids) == only], listed([*filter(None, [but]), *spared.said])
    return rows, but, ""


def _drawn(session: Session, parsed: dict, described: _Set, state: str, helpers: dict) -> dict:
    ok, skipped = helpers["split_allowed"](helpers["attached"](session, [r["id"] for r in described.rows[:CHANGE_MAX]]))
    by_id = {r["id"]: r for r in described.rows}
    label, steps = _act(session, parsed, [by_id[e.id] for e in ok], described.said(helpers["item"](ok[0])), helpers["existing_category"])
    label = label.rstrip(",")
    already, over = described.found - len(described.rows), len(described.rows) - CHANGE_MAX
    line = helpers["confirm"](label) + commands_targets.names_said(ok, helpers["note_title"])
    if already and state:
        line += f" {already} more {'is' if already == 1 else 'are'} already {state}."
    if over > 0:
        line += f" I change {CHANGE_MAX} at a time, so say it again for the other {over}."
    return {"line": line, "card": helpers["card"](label, steps, skipped, [helpers["item"](e) for e in ok])}


# --- the Done line -----------------------------------------------------------------------------

#: A long run of one step is counted, not named fifty times over.
_RUNS = {"delete_note": "Moved {n} notes to the bin", "pin_note": "Added {n} notes to Favourites", "unpin_note": "Took {n} notes out of Favourites", "restore_note": "Restored {n} notes",
         "delete_reminder": "Removed {n} reminders", "complete_reminder": "Marked {n} reminders done", "restore_reminder": "Restored {n} reminders"}
_NAMED_UP_TO = 3


def done_labels(done: list[tuple[str, dict, dict]]) -> list[str]:
    """Each step's own label, a run of one act over many things as one line."""
    def kind(name: str, args: dict) -> str:
        off = name == "pin_note" and not args.get("pinned", True) or name == "complete_reminder" and not args.get("done", True)
        return f"un{name}" if off else name

    kinds = [kind(name, args) for name, args, _ in done]
    if len(done) > _NAMED_UP_TO and len(set(kinds)) == 1 and kinds[0] in _RUNS:
        return [_RUNS[kinds[0]].format(n=len(done))]
    return [str(result.get("label") or name.replace("_", " ")) for name, _args, result in done]
