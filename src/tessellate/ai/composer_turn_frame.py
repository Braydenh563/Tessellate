"""The frame a composed answer sends: the notes it used, the thing and person
it was about, the days its lead named, moved whole from `composer_dialogue.py`
(L-chat-928, fable-composer-1110 F1). Code unchanged; `composer_dialogue`
re-exports every name here. Imports run one way: this module never imports it.
"""

from __future__ import annotations

import re
from datetime import datetime
from datetime import time as time_type

from tessellate.ai import composer_frame, composer_shift
from tessellate.ai import when as when_words
from tessellate.ai.composer_ask import subject_terms
from tessellate.ai.composer_body import _asked_span
from tessellate.core import note_marks
from tessellate.core.calendar_words import MONTHS, WEEKDAYS
from tessellate.core.lazyre import lazy_compile

# --- the frame a composed answer sends (fable-composer-1110 F1) ---------------------

FRAME_NOTES = 5
FRAME_ITEMS = 12
FRAME_TEXT = 80
_NAME = lazy_compile(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{1,20}\b", re.M)
_CALENDAR_NAMES = frozenset([*MONTHS, *WEEKDAYS])
#: A question's own words are nobody's name: a heading's "What ..." made "What does What like?" (owner, 2026-12-24).
_ASKING_WORDS = frozenset(
    "What Who When Where Which Why How Can Could Do Does Did Is Are Was Were Will Would Should Has Have Had The This That These Those It You Your "
    "My Me We Us They She He Her His And But Or If Show Tell Give Find List Open Any All Some More About For With From Not Please".split()
)
_THIRD_PERSON = lazy_compile(r"\b(?:she|he|her|his|him)\b", re.I)
_LIST_LINE = lazy_compile(r"^[^\S\n]*(?:[-*]|\d+[.)])\s+(?P<line>\S.*)$", re.M)
_MARKS = lazy_compile(r"\[([^\]]*)\]\([^)]*\)|[*_`]|\[\s*[xX ]?\s*\]")


def _frame_refs(result: dict) -> list[dict]:
    """The reminders, goals and documents an answer used, as (kind, id): never `note_ids` (L-chat-734)."""
    rows = dict.fromkeys((r["kind"], r.get("note_id")) for r in result.get("grounding") or [] if r.get("kind") not in (None, "note"))
    return [{"kind": k, "id": i} for k, i in rows if isinstance(i, int)][:FRAME_NOTES]


def _frame_ids(result: dict) -> list[int]:
    ids = [r["note_id"] for r in result.get("grounding") or [] if isinstance(r.get("note_id"), int) and r.get("kind") in (None, "note")]
    return list(dict.fromkeys(ids + [int(i) for i in note_marks.NOTE_LINK.findall(str(result.get("text") or ""))]))[:FRAME_NOTES]


def _plain(text: str) -> str:
    return " ".join(_MARKS.sub(lambda m: m.group(1) or "", text).split())[:FRAME_TEXT]


def _person(asked: str, lead: dict) -> str:
    """The person the answer was about: a name the question used that the lead note writes as a
    name (in its title or mid-sentence) and says "she" or "he" of."""
    body = str(lead.get("content") or "")
    if not _THIRD_PERSON.search(body):
        return ""
    names = set(re.findall(r"\b[A-Z][a-z]{1,20}\b", composer_frame.note_title(lead))) | set(_NAME.findall(body))
    #: A word the note also writes in lower case is a title's capital, not a name ("Social", 2026-12-07).
    names = {n for n in names if not re.search(rf"\b{n.lower()}\b", body)}
    #: "28 November" names a day, not a person.
    said = sorted((found.start(), n) for n in names if n not in _CALENDAR_NAMES | _ASKING_WORDS and (found := re.search(rf"\b{n}\b", asked, re.I)))
    #: "who is Sam Lee" is about Sam Lee, not the first of the two names by the alphabet.
    whole = " ".join(n for _at, n in said[:2])
    return whole if len(said) > 1 and re.search(rf"\b{whole}\b", asked, re.I) else said[0][1] if said else ""


#: "who is Priya", "when is Sam's birthday": the person asked about, whatever note led the answer.
_ASKED_WHO = lazy_compile(r"^(?:who(?:'s| is| was)|(?:when|what)(?:'s| is| was)) (?P<who>[A-Z][a-z]+(?: [A-Z][a-z]+)?)(?P<own>'s [a-z ]+)?$")
#: "Serviced 4 October 2026 by Dave": who a "who did it" was answered with.
_BY_WHOM = lazy_compile(r"\bby (?P<who>[A-Z][a-z]+(?: [A-Z][a-z]+)?)\b")


def asked_person(asked: str, lead: dict | None = None) -> str:
    """The person a question names whole, else the one name a "who ..." question's note gives after "by"."""
    said = " ".join(asked.replace("’", "'").split()).rstrip("?.! ")
    found = _ASKED_WHO.match(said)
    if found and (said.lower().startswith("who") or found.group("own")):
        return found.group("who")
    by = {m.group("who") for m in _BY_WHOM.finditer(str((lead or {}).get("content") or ""))} if said.lower().startswith("who ") else set()
    return by.pop() if len(by) == 1 else ""


#: "flew to Lisbon", "stayed in Porto": a motion or stay verb, or in/at/near, then the name; the fact graph
#: types "to X" as a person, so the verb is what tells a place from "talked to Anna".
_PLACE_CUE = lazy_compile(r"\b(?:flew|flights?|flying|went|drove|travell?ed|moved|visited|trip|walked|sailed|stayed|lived|in|at|near)\s+(?:(?:out |back )?to\s+|in\s+|at\s+)?(?:the\s+)?$", re.I)


def _place(text: str, today) -> str:  # noqa: ANN001  # a date
    """The first place the answer's lead names ("We flew to Lisbon"), read by the fact graph."""
    from tessellate.ai import factgraph

    #: The whole answer, not its lead: "You have three notes about the Lisbon trip." names it only in a later line ("flights to Lisbon").
    lead = text.strip()
    found = factgraph.of_kind({"id": 0, "content": lead, "created_at": today.isoformat()}, "entity")
    return next((str(f.attrs.get("name") or "") for f in found if f.attrs.get("type") == "place" or (f.attrs.get("type") in ("person", "unknown") and _PLACE_CUE.search(lead[: f.start]))), "")[:60]


def _frame_days(text: str, today) -> list[str]:  # noqa: ANN001  # a date
    lead = text.strip().split("\n\n", 1)[0]
    spans = when_words.find(lead)
    #: "on Monday 2 November" is one day, the date's own: its weekday is a label, never "the coming Monday"
    #: (a past note's day offered a reminder for next week, owner 2026-12-21).
    spans = [x for i, x in enumerate(spans) if not (i + 1 < len(spans) and spans[i + 1][0] - x[1] == 1 and re.match(r"(?:on )?[a-z]+day$", x[2], re.I))]
    found = [when_words.resolve(phrase, datetime.combine(today, time_type(9))) for _s, _e, phrase in spans]
    #: A yearless day `resolve` rolled a year on was this year's, said of the past (L-chat-327).
    days = [d.replace(year=d.year - 1) if (d.date() - today).days > 300 and not re.search(r"\d{4}", p) else d for d, p in zip(found, [x[2] for x in spans]) if d]
    return list(dict.fromkeys(d.date().isoformat() for d in days))[:FRAME_NOTES]


#: The question's own words inside or at the edge of a subject span: "book am I reading" holds
#: "am I", "left on my to-do list" starts with a state word and "on my" (L125).
_SPAN_VERB = re.compile(r"\b(?:am|is|are|do|does|did|have|has|was|were|will|can|could|would)\s+(?:i|we|you)\s+", re.I)
_SPAN_EDGE = re.compile(r"^(?:(?:left|on|in|my|the|of|about|for)\s+)+", re.I)


#: "serviced the boiler", "owns the project orion": the verb a question asks with, before its thing (audit b1);
#: "far did I run" keeps "run"; "passport expire" ends on the verb "does" left in its plain form.
_SPAN_ASKS = re.compile(r"^(?:far|long|much|many|often)\s+|^(?!(?:for|about|with|from|near|under|over|into|onto|before|after|between|and|or|to)\b)[a-z]+(?:ed|s|t|n)\s+(?=(?:the|my|our)\s)", re.I)
_DO_VERB = re.compile(r"\b(?:do|does|did)\s+(?:the\s+|my\s+|our\s+)?(?P<thing>\S.*?)\s+(?!cost\b)[a-z]+\W*$", re.I)


def _noun_span(span: str, asked: str = "") -> str:
    """A subject span as a noun phrase: no question verb in or around it, no leading state word."""
    found = _DO_VERB.search(asked)
    if found and span.lower().startswith(found.group("thing").lower()) and not re.match(r"(?:i|we|you|he|she|they|it)\b", found.group("thing"), re.I):
        span = found.group("thing")
    return _SPAN_EDGE.sub("", _SPAN_ASKS.sub("", _SPAN_VERB.sub("", span))).strip()


def frame_thing(frame: dict, *, article: bool) -> tuple[str, tuple]:
    """The thing a frame was about, as a question names it, and its lead note."""
    subject = " ".join(str(frame.get("subject") or "").split())
    ids = tuple(i for i in frame.get("note_ids") or [] if isinstance(i, int))[:1]
    if not subject or not ids:
        return "", ()
    plain = not article or not subject[:1].islower() or re.match(r"(?:the|my|our|a|an)\s", subject, re.I)
    return (subject if plain else f"the {subject}"), ids


def judged_frame(asked: str, note_id: int, about: str) -> dict:
    """The frame of a question read once from one note's sentence (`ask_events`): its subject in the question's own
    words ("GP", not the stem "gp" it was matched by) and the person it asks about, so "email her" still knows who."""
    span = _noun_span(_asked_span(asked, subject_terms(asked)).strip(" “”\"'"), asked)
    return {"note_ids": [note_id] if note_id else [], "subject": _plain(span or about), "person": asked_person(asked), "ask": " ".join(asked.split())[:200], "refs": []}


def turn_frame(asked: str, result: dict, notes: list[dict], today) -> dict:  # noqa: ANN001  # a date
    """What a composed answer showed, sent with it and echoed back by the page with the next
    turn: the notes it used (ids, at most five), the thing and person it was about, the
    question it answered, the days its lead named and its list lines. Small, and nothing a
    later turn could not already read: ids, names and the answer's own words, never a note's
    body. Empty when the answer used no note."""
    ids, refs = _frame_ids(result), _frame_refs(result)
    if not ids and not refs:
        return {}
    lead = {n.get("source_id", n.get("id")): n for n in notes or []}.get(ids[0] if ids else None) or {}
    span = _noun_span(_asked_span(asked, subject_terms(asked)).strip(" “”\"'"), asked) if asked else ""
    text = str(result.get("text") or "")
    return {
        "note_ids": ids,
        **({"refs": refs} if refs else {}),
        "subject": _plain(span or composer_frame.note_title(lead)),
        "person": (_person(asked, lead) or asked_person(asked, lead)) if lead else "",
        **({"place": place} if (place := _place(text, today)) else {}),
        "ask": " ".join(asked.split())[:200],
        "dates": _frame_days(text, today),
        "window": composer_shift.frame_window(asked, today),
        "items": [_plain(m.group("line")) for m in _LIST_LINE.finditer(text)][:FRAME_ITEMS],
    }
