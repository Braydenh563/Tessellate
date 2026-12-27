"""The trends that need a subject, a habit or the question before (L-chat-7402): "is my running getting better", "how have my
team meetings changed", "which log am I keeping up with best", "is there anything I've stopped doing", "what hasn't been
touched in ages", "who's mentioned the most", and the short follow-ons "and the one furthest behind?", "what about kitchen stuff".

Arithmetic over the same rows as `query_trends`, which asks this module first. A count says how much is written, never
how well a thing goes, so "better" is told so."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from statistics import median

from tessellate.ai import query_kinds, query_run, realise
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

Book = query_kinds.Book

# --- the question before -----------------------------------------------------------------------

_AND = r"(?:(?:and|ok|okay|so|then|now) )*"
_OTHER_END = lazy_compile(rf"^{_AND}(?:what about |how about |which is )?(?:the |which )?(?:one |goal |is )*(?:the )?(?:(?P<behind>(?:furthest|farthest|most) (?:behind|away)|least(?: far)?(?: along| done)?|worst|last)|(?P<along>furthest|farthest|closest|most done|best)(?: along| ahead)?)(?: one)?$", re.IGNORECASE)
_SHORT_ONES = lazy_compile(rf"^{_AND}(?:what about |how about )?(?:the |my )?(?P<way>short(?:est|er)?|long(?:est|er)?) (?:ones|notes)$", re.IGNORECASE)
_ABOUT = lazy_compile(rf"^{_AND}(?:what about|how about|about) (?:my |the )?(?P<x>\S+(?: \S+){{0,3}}?)(?: (?:stuff|things|notes|ones))?$", re.IGNORECASE)
_UNTICKED = lazy_compile(r"^what(?:'?s| is| have i)? (?:still )?not (?:been )?(?:ticked|checked) off(?: yet)?$", re.IGNORECASE)
_OF_GOALS = lazy_compile(r"\bgoals?\b.*\b(?:furthest|farthest|closest|compare|behind|along|progress|rank)|\b(?:furthest|farthest|compare|rank)\b.*\bgoals?\b", re.IGNORECASE)
_OF_LENGTH = lazy_compile(r"\b(?:longest|shortest|longer|shorter) (?:notes?|entries)\b|\bnotes getting (?:longer|shorter)\b", re.IGNORECASE)
_OF_AMOUNT = lazy_compile(r"^(?:am i|have i been|do i) writing (?:more|less)\b", re.IGNORECASE)


def resaid(question: str, earlier: Sequence[str]) -> str:
    """A short follow-on to a trend as the whole question it is; any other question as it was."""
    before = next((" ".join(str(q).split()) for q in reversed(earlier) if str(q).strip()), "")
    text = " ".join(question.replace("’", "'").split()).strip(" .!?")
    if _UNTICKED.match(text):
        return "which reminders are open"  # only a reminder is ticked off by itself; a note's boxes are "unfinished"
    if not before or len(text) > 60:
        return question
    if _OF_GOALS.search(before) and (found := _OTHER_END.match(text)):
        return f"which goal is furthest {'behind' if found['behind'] else 'along'}"
    if _OF_LENGTH.search(before) and (found := _SHORT_ONES.match(text)):
        return f"what are my {'shortest' if found['way'].lower().startswith('short') else 'longest'} notes"
    if _OF_AMOUNT.match(before) and (found := _ABOUT.match(text)):
        return f"am I writing more or less about {found['x']}"
    return question


# --- one subject over time ---------------------------------------------------------------------

_TIME = r"(?: (?:over (?:time|the (?:year|months|weeks|last \w+(?: \w+)?))|lately|recently|this year|these days|at all|each month))?"
_GETTING = lazy_compile(rf"^(?:is|are) my (?P<x>\S+(?: \S+){{0,2}}?) (?:(?:getting|gettin) (?:any )?(?P<way>better|worse)|(?P<way2>improving|growing|increasing|slowing(?: down)?|dropping(?: off)?|going (?:up|down))){_TIME}$", re.IGNORECASE)
_CHANGED = lazy_compile(rf"^how (?:has|have|did|is|are) my (?P<x>\S+(?: \S+){{0,2}}?) (?:changed?|changing|grown?|evolved?|developed|progressed|improved){_TIME}$", re.IGNORECASE)
_MORE_OF = lazy_compile(rf"^(?:am i|have i been|do i) (?:writing|write|noting|making notes|taking notes) (?P<way>more|less)(?: or (?:more|less))? (?:notes )?(?:about|on) (?:my |the )?(?P<x>\S+(?: \S+){{0,3}}?)(?: stuff)?{_TIME}$", re.IGNORECASE)
_WORD = lazy_compile(r"[^\W\d_]+")
#: Fewer notes than this show no course of a subject.
_ENOUGH = 3


def stems(text: str) -> set[str]:
    return {word.lower().removesuffix("s") for word in _WORD.findall(text)}


def of_a_subject(text: str) -> tuple[str, str] | None:
    """(the subject, the way asked: "better", "more", "less" or "" for how it changed)."""
    if found := _GETTING.match(text):
        way = (found["way"] or found["way2"]).lower()
        return found["x"], "better" if found["way"] or way == "improving" else "less" if way.startswith(("slow", "drop")) or way.endswith("down") else "more"
    if found := _MORE_OF.match(text):
        return found["x"], "" if " or " in text.lower() else found["way"].lower()
    found = _CHANGED.match(text)
    return (found["x"], "") if found else None


def titled(subject: str, rows: list[dict]) -> list[dict]:
    """The notes with every word of the subject in their title, where there are enough to show a course."""
    wanted = stems(re.sub(r"\b(?:meetings?|sessions?|notes?|logs?|stuff)\b", "", subject, flags=re.I)) or stems(subject)
    held = [row for row in rows if wanted <= stems(str(row.get("title") or ""))] if wanted else []
    return held if len(held) >= _ENOUGH else []


# --- habits: notes titled alike but for a number or a day --------------------------------------

_KEEPING = lazy_compile(r"^(?:which|what)(?: of my)? (?P<x>logs?|series|habits?|notes|journals?|diar(?:y|ies))(?: \w+)? (?:am i|have i been|do i) (?:keeping up|keep up|kept up|keeping|sticking|stick)(?: with| to| at)?(?: (?:the )?(?P<way>best|most|worst|least))?$", re.IGNORECASE)
_STOPPED = lazy_compile(r"^(?:(?:is there )?(?:anything|something)(?: that)?|what|what things|which (?:logs?|habits?)) (?:i've|ive|i have|have i|did i|i)(?: \w+)? (?:stopped|stop|quit|given up(?: on)?|gave up(?: on)?|dropped|let slip|let slide|fallen behind (?:on|with))(?: (?:doing|writing|keeping|logging|tracking))?(?: (?:lately|recently|about|this year))?$", re.IGNORECASE)
_NUMBERED = lazy_compile(rf"[\s,:#(-]*(?:\b(?:\d[\d./:-]*(?:st|nd|rd|th)?|week|day|part|no|{WEEKDAY_ALT_LOWER})\b[\s,:)#-]*)+$", re.IGNORECASE)


def series(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    """(what they are called, its notes in order) for each run of three notes or more whose titles differ by a number or day."""
    held: dict[str, list[dict]] = {}
    names: dict[str, str] = {}
    for row in sorted((r for r in rows if query_run.day_of(r.get("created_at"))), key=lambda r: r["created_at"]):
        title = str(row.get("title") or "").strip()
        name = _NUMBERED.sub("", title).strip()
        if name and name != title:
            held.setdefault(name.lower(), []).append(row)
            names[name.lower()] = name
    return [(names[key], some) for key, some in held.items() if len(some) >= _ENOUGH]


def _gap(rows: list[dict]) -> float:
    """The days there usually are from one to the next."""
    days = [query_run.day_of(r["created_at"]) for r in rows]
    return max(1.0, float(median((b - a).days for a, b in zip(days, days[1:], strict=False))))


def _since(row: dict, now: datetime) -> int:
    return (now.date() - query_run.day_of(row["created_at"])).days


def _late(rows: list[dict], now: datetime) -> float:
    """How many of its usual gaps have gone by since the last one."""
    return _since(rows[-1], now) / _gap(rows)


def _line(name: str, rows: list[dict], now: datetime, link) -> str:  # noqa: ANN001
    days = _since(rows[-1], now)
    ago = "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
    every = round(_gap(rows))
    return f"- **{name}**: {len(rows)} so far, usually {'every day' if every == 1 else f'every {every} days'}, last {ago} ({link(rows[-1])})"


def _gone(found: list[tuple[str, list[dict]]], now: datetime, link) -> str:  # noqa: ANN001
    gone = [one for one in found if _late(one[1], now) >= 2 and _since(one[1][-1], now) >= 14]
    if not gone:
        return f"Nothing that I can see: {realise.listed([name for name, _ in found])} {'is' if len(found) == 1 else 'are all'} about as regular as before.\n\n" + "\n".join(_line(*one, now, link) for one in found)
    return "Going by notes that used to come regularly:\n\n" + "\n".join(_line(*one, now, link) for one in reversed(gone))


def keeping(text: str, book: Book, now: datetime, link) -> tuple[str, list[str]] | None:  # noqa: ANN001
    """How each habit in the notes is kept, or which have stopped."""
    kept, stopped = _KEEPING.match(text), _STOPPED.match(text)
    if not (kept or stopped):
        return None
    found = sorted(series(book.rows("note")), key=lambda one: (_late(one[1], now), -len(one[1])))
    if not found:
        return "I see no log or habit in your notes to go by: that takes three notes or more called the same but for a number or a day, like “Running log 4”.", []
    if stopped:
        return _gone(found, now, link), []
    worst = (kept["way"] or "best").lower() in ("worst", "least")
    order = list(reversed(found)) if worst else found
    return f"**{order[0][0]}** is the one you keep up with {'least' if worst else 'best'}.\n\n" + "\n".join(_line(*one, now, link) for one in order[:8]), ["Is there anything I've stopped doing?"] if not worst else []


# --- long untouched ----------------------------------------------------------------------------

_FORGOTTEN = lazy_compile(
    r"^(?:(?:tell|show|remind)(?: me)?(?: of| about)? )?(?:something|anything|a note|notes|what|which notes|what notes)(?: that)? (?:(?:have |did )?(?:i|i've|ive|i have|i might have) (?:forgotten|forgot|forget|neglected)(?: about)?"
    r"|(?:(?:has|have)(?: not|n't|nt)|hasnt|havent) (?:been |i )?(?:touched|opened|looked at|edited|visited|read|updated)(?: (?:in|for) (?:ages|a (?:long )?while|a long time|months|forever))?)$", re.IGNORECASE)


def touched(row: dict) -> datetime:
    """The last time a person made, changed or opened a note."""
    return max(at.replace(tzinfo=None) for key in ("created_at", "edited_at", "last_opened_at") if isinstance(at := row.get(key), datetime))


def forgotten(text: str, book: Book, now: datetime, link) -> tuple[str, list[str]] | None:  # noqa: ANN001
    if not _FORGOTTEN.match(text):
        return None
    rows = sorted((r for r in book.rows("note") if isinstance(r.get("created_at"), datetime)), key=touched)
    old = [r for r in rows if (now.replace(tzinfo=None) - touched(r)).days >= 30][:5]
    if not old:
        return "Nothing yet: you have made, changed or opened every note in the last 30 days." if rows else "You have no notes yet.", []
    lines = "\n".join(f"- {link(r)}, {(now.replace(tzinfo=None) - touched(r)).days} days ago" for r in old)
    return f"The {'note' if len(old) == 1 else 'notes'} you have left alone longest, by when you last made, changed or opened {'it' if len(old) == 1 else 'them'}:\n\n{lines}", ["What have I left unfinished?"]


# --- who comes up most -------------------------------------------------------------------------

_MENTIONED = lazy_compile(r"^(?:who(?:'s| is|s)?|which (?:person|people)(?: is| are)?) (?:(?:do i|have i) (?:mention(?:ed)?|write about|written about|talk(?:ed)? about) (?:the )?most(?: often)?|(?:mentioned|named|written about|talked about) (?:the )?most(?: often)?|(?:comes?|shows?) up (?:the )?most(?: often)?|(?:the )?most mentioned)(?: in my notes)?$", re.IGNORECASE)


def mentioned(text: str, book: Book) -> tuple[str, list[str]] | None:
    if not _MENTIONED.match(text):
        return None
    counts = [(str(r["_title"]), len(r.get("notes") or ())) for r in book.rows("entity") if r.get("kind") == "person" and r.get("notes")]
    if not counts:
        return "No person is named in your notes yet, as far as I have read them.", []
    counts.sort(key=lambda one: (-one[1], one[0].lower()))
    return _ranked(counts), []


def _in_notes(n: int) -> str:
    return f"{n} {'note' if n == 1 else 'notes'}"


def _ranked(counts: list[tuple[str, int]]) -> str:
    top = [name for name, n in counts if n == counts[0][1]][:4]
    level = ("are", " each") if len(top) > 1 else ("is", "")
    said = f"{realise.listed([f'**{name}**' for name in top])} {level[0]} mentioned most, in {_in_notes(counts[0][1])}{level[1]}."
    rest = "\n".join(f"- {name}: {_in_notes(n)}" for name, n in counts[len(top):][:5])
    return said + (f"\n\nThen:\n\n{rest}" if rest else "")


_ASKED = (_GETTING, _MORE_OF, _CHANGED, _KEEPING, _STOPPED, _FORGOTTEN, _MENTIONED)


def asks(text: str) -> bool:
    return any(pattern.match(text) for pattern in _ASKED)
