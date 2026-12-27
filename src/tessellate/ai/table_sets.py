"""An act over the notes a phrase describes ("archive my notes from January", "delete all empty notes",
"tag everything I wrote last week as recent"), by one reader for every such act (L-chat-7401).

The phrase is read as the question it would be ("my notes from January"): `query_answer` gives the plan and the rows, so
an act reaches the very notes the same words list. Private, sealed, binned and archived notes and boards are in
none of its rows, so none is touched, named or counted. A phrase the tables do not read, or that names its notes by their
words alone, stays the older reader's (`older`). The card says how many and which; a set is one Confirm and one Undo."""

from __future__ import annotations

import calendar
import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import act_synonyms, commands_targets, query_answer, query_kinds, query_run
from tessellate.ai.query_read import Cond, Plan
from tessellate.core import clock
from tessellate.core.lazyre import lazy_compile
from tessellate.core.limits import CHANGE_MAX

#: What a phrase with no condition is refused with, by name of every way to say it ("delete everything", `api/chat_service_first`).
DELETE_ALL_LINE = ("I will not delete everything in one go. Name one note instead, for example “delete the boiler note”: "
                   "it waits for your Confirm, and Undo brings it back.")

# --- reading -----------------------------------------------------------------------------------

_FAVOURITES = r"(?:my |the )?(?:favou?rites?(?: list)?|pinned(?: notes)?|pins)"
_HASHED = r"#\S+(?:(?:,| and|, and)? #\S+)*"
_PUT = r"(?:add|put|stick|apply|slap)"
_OFF = r"(?:remove|take|delete|strip|drop|clear|get rid of)"
_BIN = r"(?:delete|remove|bin|trash|erase|get rid of|clear(?: out| away)?|throw (?:away|out)|scrap|wipe|chuck(?: out| away)?|discard|dump)"

#: (the act, a whole sentence of it), the narrower ones first: "move them to the archive" is no category called Archive.
_WAYS = tuple((intent, lazy_compile(rf"^{pattern}$", re.IGNORECASE)) for intent, pattern in (
    ("unpin", r"(?:un-?pin|un-?star|un-?favou?rite) (?P<x>.+)"),
    ("unpin", rf"(?:remove|take|drop) (?P<x>.+) (?:from|out of|off) {_FAVOURITES}"),
    ("pin", r"(?:pin|star|favou?rite) (?P<x>.+?)(?: to the top)?"),
    ("pin", rf"(?:add|move|put|send) (?P<x>.+) (?:to|in|into) {_FAVOURITES}"),
    ("pin", r"(?:mark|set) (?P<x>.+) as (?:a )?(?:favou?rites?|pinned)"),
    ("unarchive", r"(?:un-?archive) (?P<x>.+)"),
    ("unarchive", r"(?:bring|get|take|put|move|restore) (?P<x>.+?) (?:back )?(?:out of|from) (?:the |my )?archive"),
    ("archive", r"archive (?P<x>.+)"),
    ("archive", r"(?:move|put|file|send|add|stash) (?P<x>.+) (?:to|in|into) (?:the |my )?archive"),
    ("untag", rf"{_OFF} (?:the |a )?(?:(?:tags?|labels?) (?P<tags>\S+(?: \S+){{0,4}}?)|(?P<tags2>(?!all\b|every\b|any\b|their\b|the\b)\S+(?: \S+){{0,3}}?) (?:tags?|labels?)|(?P<tags3>{_HASHED})) (?:from|off|on)(?: of)? (?P<x>.+)"),
    ("untag", rf"{_OFF} (?P<every>(?:all |every |any )?(?:of )?(?:the |their )?(?:tags?|labels?)) (?:from|off|on)(?: of)? (?P<x>.+)"),
    ("untag", rf"un-?(?:tag|label) (?P<x>.+?) (?P<tags>{_HASHED})"),
    ("untag", r"(?P<every>un-?tag|un-?label) (?P<x>.+)"),
    ("tag", rf"(?:tag|label|mark|flag) (?P<x>.+) (?:with|as|using)(?: the)?(?: tags?| labels?)? {act_synonyms.NOT_A_STATE}(?P<tags>.+)"),
    ("tag", rf"(?:tag|label) (?P<x>.+?) (?P<tags>{_HASHED})"),
    #: "Tag the empty ones todo": one word after the set, and no time or place.
    ("tag", r"(?:tag|label) (?P<x>(?:all|the|my|every|each)\b.*) (?P<tags>(?!today\b|yesterday\b|now\b|again\b|too\b|notes\b|entries\b|ones\b|stuff\b|please\b|properly\b|automatically\b|\d+\b)[^\W\d][\w-]*)"),
    ("tag", rf"{_PUT} (?:the |an? )?(?:(?:tags?|labels?) (?P<tags>.+?)|(?P<tags2>\S+(?: \S+){{0,3}}?) (?:tags?|labels?)|(?P<tags3>{_HASHED})) (?:to|on|onto) (?P<x>.+)"),
    ("tag", r"give (?P<x>.+?) the (?:(?:tags?|labels?) (?P<tags>.+)|(?P<tags2>\S+) (?:tag|label))"),
    ("move", r"(?:change|set|switch) the (?:category|folder) (?:of|for|on) (?P<x>.+) to (?P<to>.+)"),
    ("move", r"(?:move|shift|send|transfer) (?P<x>.+) (?:to|into|under) (?P<to>.+)"),
    ("move", r"(?:file|put|stick|sort|(?:re)?categori[sz]e) (?P<x>.+) (?:to|into|under|in|as) (?P<to>.+)"),
    ("delete", r"(?:throw|chuck) (?P<x>.+) (?:away|out)"),
    ("delete", rf"{_BIN} (?P<x>.+)"),
))

_ALL_OF = r"(?:(?:all|both|every|each|any|of|my|the|our|single|one)\s+)*"
_SET = lazy_compile(rf"^{_ALL_OF}(?P<mods>(?:\S+\s+){{0,6}}?)(?P<noun>notes|entries|ones|stuff)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
_EACH = lazy_compile(r"^(?:every|each|any)\s+(?:single\s+)?(?P<mods>(?:\S+\s+){0,4}?)(?:note|entry)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
_ONE = lazy_compile(r"^(?:the|my)\s+(?P<mods>(?:\S+\s+){0,2}?(?:longest|shortest|oldest|newest|latest|biggest|smallest|most recent|last|first)\s+)(?:note|entry)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
#: "The note from yesterday": one note, named by a field.
_THE_ONE = lazy_compile(r"^(?:the|my|that)\s+(?:note|entry)\s+(?P<rest>(?:from|dated|tagged|(?:that )?i (?:wrote|made|saved|added|edited)|with (?:no|the tag))\b.*)$", re.IGNORECASE)
_EVERYTHING = lazy_compile(
    r"^(?:everything|anything|all)(?P<rest>(?:\s+(?:that\s+)?(?:i(?:'ve| have)?\s+)?(?:wrote|made|saved|created|added|written|edited))?"
    r"(?:\s+(?:from|in|since|before|after|during|between|older|newer|longer|shorter|over|under|with|without|that|tagged|untagged|labell?ed|filed|about|last|this|yesterday|today|on|except|apart|but|excluding)\b.*)?)$", re.IGNORECASE)
#: A word before "notes" that makes them the notes of something else: "the last line of my notes".
_NOT_THE_NOTES = frozenset("line lines word words section sections paragraph paragraphs title titles tag tags label labels link links list lists picture pictures image images file files reminder reminders "
                           "these those selected attached them from in of to off on out and or about called named".split())
#: "Everything" in another kind of thing is not the notes.
_OTHER_THINGS = lazy_compile(r"\b(?:lists?|calendar|agenda|reminders?|tasks?|to-?dos?|goals?|boards?|whiteboard|maps?|chats?|conversations?|documents?|docs?|files?|photos?|images?|bin|trash|contacts?|clipboard|settings)\b", re.IGNORECASE)
_EXCEPT = lazy_compile(r"\s+(?:except|excluding|but not|apart from|other than|besides|not including|but (?:keep|leave)|but(?=\s+(?:the|my|those|that)\b))(?:\s+for)?\s+(?P<but>\S.*)$", re.IGNORECASE)
#: "My work notes but only the team ones": the part of a set an act is on.
_ONLY = lazy_compile(r",?\s+(?:but |and )?(?:only|just)\s+(?P<but>(?:the|those|my)\s+\S.*)$", re.IGNORECASE)
#: "Move everything untagged into work, apart from the bees one": the exception said after the place or the tag.
_AFTER_ALL = lazy_compile(r"^(?P<to>\S.*?),?(?P<but>\s+(?:except|excluding|but not|apart from|other than|besides|not including|but only)(?:\s+for)?\s+\S.*)$", re.IGNORECASE)
_THEN = lazy_compile(r"\b(older|newer|longer|shorter|more|less|fewer|earlier|later|bigger|smaller) then\b", re.IGNORECASE)
#: "The reading logs", "all my garden logs from July": things called by what their titles share. Tried where no other reader knows the words.
_TITLED = lazy_compile(rf"^{_ALL_OF}(?P<what>(?:[\w'-]+\s+){{0,3}}?[\w'-]*[^\Ws]s)(?P<rest>(?:\s+(?:from|in|since|before|after|during|between|older|newer|longer|shorter|over|under|with|without|tagged|that|i|last|this)\b.*)?)$", re.IGNORECASE)
_EVERY = lazy_compile(r"^(?:all|every|each|everything|my)\b", re.IGNORECASE)


def _fold(text: str) -> str:
    return _THEN.sub(r"\1 than", " ".join(str(text or "").replace("’", "'").split()).strip(" .!?"))


def has_exception(phrase: str) -> bool:
    return bool(_EXCEPT.search(phrase) or _ONLY.search(phrase))


def _is_a_set(phrase: str) -> bool:
    """Whether the words name notes as a set ("my notes from January"), or the one that leads one ("my longest note")."""
    if re.search(r"[\"“”]", phrase):
        return False  # a title in quotes is one note
    if _EVERYTHING.match(phrase):
        return not _OTHER_THINGS.search(phrase)
    if _THE_ONE.match(phrase):
        return True
    if _OTHER_THINGS.search(phrase) and not re.search(r"\b(?:notes?|entry|entries)\b", phrase, re.I):
        return False
    found = _SET.match(_EXCEPT.sub("", _ONLY.sub("", phrase))) or _EACH.match(phrase) or _ONE.match(phrase)
    return bool(found) and not _NOT_THE_NOTES & set(found.group("mods").lower().split()) and not re.match(r"(?:these|those)\b", phrase, re.I)


def _is_titled(phrase: str) -> bool:
    """"The reading logs": words in the plural that may be what some titles share, which only the notes can say."""
    found = _TITLED.match(_EXCEPT.sub("", _ONLY.sub("", phrase)))
    return bool(found) and not _OTHER_THINGS.search(phrase) and not _NOT_THE_NOTES & set(found.group("what").lower().split())


def _one(text: str, is_a_set=_is_a_set) -> dict | None:  # noqa: ANN001
    from tessellate.ai.commands_reminders import _move_category
    from tessellate.ai.commands_text import _tags

    for intent, way in _WAYS:
        found = way.match(text)
        if not found or not is_a_set(phrase := found.group("x").strip()):
            continue
        said = found.groupdict()
        for end in ("to", "tags"):
            if after := _AFTER_ALL.match(said.get(end) or ""):
                said[end], phrase = after.group("to").rstrip(" ,"), phrase + after.group("but")
        #: "Both shopping notes" and "the shopping notes" are one set, said one way.
        phrase = re.sub(r"^(?:the|our|both)\s+(?=(?!notes|entries)\S+\s+(?:\S+\s+){0,4}?(?:notes|entries)\b)", "my ", phrase, flags=re.I)
        out = {"intent": intent, "set": "described", "phrase": phrase}
        if intent == "move":
            space = re.match(r"(?:the |my )?(?P<name>\S.*?) space$", said["to"], re.IGNORECASE)
            place = {"space": space.group("name")} if space else {"category": _move_category(said["to"])}
            if not any(place.values()):
                continue
            out |= {"category": "", **place}
        if intent in ("tag", "untag"):
            tags = _tags(next((said[k] for k in ("tags", "tags2", "tags3") if said.get(k)), ""))
            if not tags and not said.get("every"):
                continue
            out |= {"tags": tags or ["every tag"], "every_tag": not tags}
        return out
    return None


#: The acts a set may be named to by what its titles share.
_BY_TITLES = frozenset({"tag", "tag_many", "untag", "archive", "run_skill", "delete", "pin", "unpin", "move"})
#: The older reading of the same act, kept for a phrase the tables do not read. "Tag" said of a time is `tag_many`'s.
_SAME = {"tag": {"tag", "tag_many"}, "archive": {"archive", "run_skill"}}


def read(texts: tuple[str, ...], older: dict | None) -> dict | None:
    """The act on a described set that one of `texts` says (the sentence restated, then as typed), else `older` as it was."""
    if older and older.get("set"):
        return older
    found = next((got for text in texts if text and (got := _one(_fold(text)))), None)
    if found is None and older and older["intent"] in _BY_TITLES:
        found = next((got | {"titled": True} for text in texts if text and (got := _one(_fold(text), _is_titled))), None)
    if found is None or (older and older["intent"] not in _SAME.get(found["intent"], {found["intent"]})):
        return older
    if found["intent"] == "tag" and not (older and older["intent"] == "tag"):
        found["intent"] = "tag_many"
    return {"about": found["phrase"], **(older or {}), **found, "older": older}


_POLITE_END = lazy_compile(r"[ ,]+(?:please|pls|thanks|for me)$", re.IGNORECASE)
_ANY_NOTES = lazy_compile(rf"^{_ALL_OF}(?:notes|entries|everything)$", re.IGNORECASE)


def says_which(text: str) -> bool:
    """Whether the words are an act over notes they describe ("archive my notes from January"), not over notes at large."""
    found = _one(_POLITE_END.sub("", _fold(text)))
    return found is not None and not _ANY_NOTES.match(found["phrase"])


# --- which notes -------------------------------------------------------------------------------

_POSSESSIVE = lazy_compile(r"\b(yesterday|today|(?:last|this) (?:week|month|year)|(?:mon|tues|wednes|thurs|fri|satur|sun)day)'?s(?= )", re.IGNORECASE)
_NAMED = lazy_compile(rf"^{_ALL_OF}(?P<mods>(?:\S+\s+){{1,3}})(?:notes|entries)(?P<rest>(?:\s+\S.*)?)$", re.IGNORECASE)
#: "The January notes": a month before the noun is when they were made.
_OF_A_MONTH = lazy_compile(rf"^{_ALL_OF}(?P<when>(?:{'|'.join(m for m in calendar.month_name if m)})(?: \d{{4}})?|(?:19|20)\d\d)\s+(?:notes|entries)(?P<rest>(?:\s+\S.*)?)$", re.IGNORECASE)
#: What "in the Archive" is said as; the notes there are in no other set.
_ARCHIVED = lazy_compile(r"\s*\b(?:(?:that are |which are )?in (?:the |my )?archive|archived)\b", re.IGNORECASE)
#: Notes Chat never changes, said outright.
_PRIVATE = lazy_compile(rf"^{_ALL_OF}(?:private|locked|sealed|secret)\s+(?:notes?|entries)\b", re.IGNORECASE)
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
    if one := _THE_ONE.match(said):
        said = f"notes {one.group('rest')}"
    for vague, meant in _VAGUE:
        if vague.match(said):
            said = vague.sub(rf"\g<of>\g<notes> {meant}", said)
    everything = _EVERYTHING.match(said)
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


def _planned(phrase: str, book: query_kinds.Book) -> Plan | None:
    for said in _tried(phrase):
        got = query_answer.understood(said, book)
        if isinstance(got, Plan) and got.kind == "note" and not (got.agg or got.group or got.part or got.sides):
            return got
    return None


def reads_as(phrase: str, book: query_kinds.Book) -> set[int] | None:
    """The ids of the notes a phrase describes, or None when it is not read."""
    plan = _planned(phrase, book) if _is_a_set(phrase) else None
    return None if plan is None else {row["id"] for row in query_run.run(plan, book).rows}


_WORD = lazy_compile(r"[^\W_]+")


def _stems(text: str) -> set[str]:
    return {w.lower().removesuffix("s") for w in _WORD.findall(text)}


def _titled(phrase: str, book: query_kinds.Book) -> tuple[Plan, str, set[int]] | None:
    """(the plan of the rest of the phrase, the words, the notes with them all in their titles), where two or more have."""
    found = _TITLED.match(phrase)
    if not found:
        return None
    wanted = _stems(found.group("what"))
    held = {row["id"] for row in book.rows("note") if wanted <= _stems(str(row.get("title") or ""))}
    rest = _planned(f"all notes{found.group('rest')}", book) if found.group("rest") else Plan("note")
    return (rest, found.group("what"), held) if len(held) > 1 and rest is not None else None


def _by_words(plan: Plan, phrase: str) -> bool:
    """Named by words alone ("my trip notes"): the search reads those better, a tag of that name with them."""
    return bool(plan.conds) and not plan.limit and all(c.op in ("says", "silent") or c.key == "tags" and c.op == "is" and not _TAG_SAID.search(phrase) for c in plan.conds)


def _is_a_title(phrase: str, book: query_kinds.Book) -> bool:
    """"The work notes", where one note is called "Work notes"."""
    name = re.sub(r"^(?:(?:the|my|our)\s+)+", "", phrase, flags=re.I).lower()
    return any((row.get("title") or "").strip().lower() == name for row in book.rows("note"))


def _left_out(session: Session, but: str, book: query_kinds.Book, helpers: dict) -> tuple[set[int], str]:
    """(the notes "except ..." names, how to say them); an empty set when it names none."""
    but = re.sub(r"^(the |my |those |that )?(?:ones|those|anything|everything)\b", "notes", but.strip(), flags=re.I)
    many = but if re.search(r"\b(?:notes|entries|ones|stuff)\b", but, re.I) or re.search(r"\b(?:note|entry|one)$", but, re.I) else f"{but} notes"
    plan = _planned(many, book) if _is_a_set(many) else None
    if plan is not None and not _by_words(plan, but):
        found = query_run.run(plan, book).rows
        return {row["id"] for row in found}, f"the {_Set(plan, found, '').noun(2)}"
    name = re.sub(r"^(?:(?:the|my|our|one|notes?|about|called)\s+)+|\s+(?:notes?|ones?|entry|entries|stuff)$", "", but.strip(), flags=re.I)
    found = helpers["notes_about"](session, name, False)
    titled = [e for e in found if all(w in helpers["note_title"](e.content, size=200).lower() for w in helpers["words"](name))]
    found = titled or found
    if len(found) > 3:
        return {e.id for e in found}, f"the {len(found)} notes about {name}"
    return {e.id for e in found}, " and ".join(f"“{helpers['note_title'](e.content, size=48)}”" for e in found[:3])


# --- how it is said ----------------------------------------------------------------------------

_LEADS = {("created_at", True): "newest", ("created_at", False): "oldest", ("words", True): "longest", ("words", False): "shortest", ("updated_at", True): "last edited"}


def _cond_said(cond: Cond) -> str:
    if not cond.said.startswith("made "):
        return cond.said
    when = cond.said.removeprefix("made ")
    return when if when.startswith("from ") else f"from {when}" if re.match(r"(?:last|this|yesterday|today)\b", when) else cond.said


class _Set:
    """The notes an act is on and the words for them: "2 notes from January"."""

    def __init__(self, plan: Plan, rows: list[dict], but: str, archived: bool = False, called: str = "", part: bool = False) -> None:
        self.rows, self.found, self.but = rows, len(rows), but
        self.first = " ".join(c.said for c in plan.conds if c.first)
        self.after = " and ".join([*([f"called “{called}”"] if called else []), *(_cond_said(c) for c in plan.conds if not c.first and c.said)])
        self.part = part
        self.lead = _LEADS.get((plan.sort, plan.down), "") if plan.limit else ""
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
            return self._the_one(title)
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
    if older and (older.get("card") or not re.match(rf"^{_ALL_OF}(?:notes|entries|everything)\s", parsed["phrase"], re.I) or re.search(r"\b(?:about|called|named|on)\b", parsed["phrase"], re.I)):
        return older
    return not_read(parsed)


def not_read(parsed: dict) -> dict:
    """What is said when no reader could tell which notes were meant."""
    return {"line": f"I could not tell which notes “{parsed['phrase']}” means. Name them by a time, a tag, a category or a word in them, like “my notes from last week”."}


def _the_older_readers(asked: Plan | None, named: str, book: query_kinds.Book) -> bool:
    """Whether a phrase the older reader takes too is its own: one not read here, a word to search for, or a title."""
    return asked is None or _by_words(asked, named) or _is_a_title(named, book)


def _too_many(parsed: dict, asked: Plan, named: str) -> dict | None:
    """What is said to an act on every note there is: never a delete, and the rest only when all of them was said."""
    if asked.conds or asked.limit:
        return None
    if parsed["intent"] == "delete":
        return {"line": DELETE_ALL_LINE}
    if not _EVERY.match(named):
        return {"line": "Which notes? Say them by a time, a tag, a category or a word in them, like “my notes from last week”, or say all my notes."}
    return None


def _which_one(rows: list[dict], described: _Set, named: str) -> dict:
    """"The note from yesterday", where there are three."""
    titles = ", ".join(f"“{r['_title']}”" for r in rows[:5]) + (f" and {len(rows) - 5} more" if len(rows) > 5 else "")
    return {"line": f"{len(rows)} {described.noun(2)}: {titles}. Which one? Say its title, or say all of them, like “my {named.split(' ', 1)[1].replace('note', 'notes', 1)}”."}


def plan(session: Session, parsed: dict, helpers: dict, now: datetime) -> dict | None:
    """The card for the set, or what there is instead; None when the phrase is the older reader's."""
    phrase = parsed["phrase"]
    only = _ONLY.search(phrase)
    cut = only or _EXCEPT.search(phrase)
    named = phrase[: cut.start()].rstrip(" ,") if cut else phrase
    if _PRIVATE.match(named):
        return {"line": PRIVATE_LINE}
    archived = parsed["intent"] == "unarchive" or bool(_ARCHIVED.search(named))
    book = _book(session, now, archived)
    if parsed.get("titled"):
        if not (found := _titled(named, book)):
            return None
        return _over(session, parsed, found[0], book, helpers, named, cut.group("but") if cut else "", archived=archived, only=bool(only), called=found[1:])
    asked = _planned(named, book)
    if parsed["older"] and not cut and _the_older_readers(asked, named, book):
        return None
    if asked is None:
        return not_read(parsed)
    if not (cut or archived) and (stopped := _too_many(parsed, asked, named)):
        return stopped
    return _over(session, parsed, asked, book, helpers, named, cut.group("but") if cut else "", archived=archived, only=bool(only))


def _over(session: Session, parsed: dict, asked: Plan, book: query_kinds.Book, helpers: dict, named: str, leaving: str,
          *, archived: bool, only: bool = False, called: tuple[str, set[int]] | None = None) -> dict:
    """The card over the notes `asked` finds (of the ones `called` that), less the ones left out, or `only` those."""
    rows, but = query_run.run(asked, book).rows, ""
    if called:
        rows = [r for r in rows if r["id"] in called[1]]
    if leaving:
        out, but = _left_out(session, leaving, book, helpers)
        if not out:
            return {"line": f"I found no note {'called' if only else 'to leave out by'} “{leaving}”, so nothing is planned. Say its title, or leave that part off."}
        rows = [r for r in rows if (r["id"] in out) == only]
    described = _Set(asked, rows, but, archived and parsed["intent"] != "unarchive", called[0] if called else "", only)
    if _THE_ONE.match(named) and len(rows) > 1:
        return _which_one(rows, described, named)
    todo, state = _still_to_do(parsed, rows)
    if not todo:
        return {"line": _none(parsed, described, state)}
    described.rows = todo
    return _drawn(session, parsed, described, state, helpers)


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
