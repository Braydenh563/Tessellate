"""The frame a composed answer sends: the notes it used, the thing and person
it was about, the days its lead named, moved whole from `composer_dialogue.py`
(L-chat-928, fable-composer-1110 F1). Code unchanged; `composer_dialogue`
re-exports every name here. Imports run one way: this module never imports it.
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, time as time_type

from tessellate.ai import composer_frame, composer_shift, when as when_words
from tessellate.ai.composer_ask import subject_terms
from tessellate.ai.composer_body import _asked_span
from tessellate.core.lazyre import lazy_compile


# --- the frame a composed answer sends (fable-composer-1110 F1) ---------------------

FRAME_NOTES = 5
FRAME_ITEMS = 12
FRAME_TEXT = 80
_LINKED = lazy_compile(r"\]\(#/notes/(\d+)\)")
_NAME = lazy_compile(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{1,20}\b", re.M)
_CALENDAR_NAMES = frozenset([*calendar.month_name[1:], *calendar.day_name])
_THIRD_PERSON = lazy_compile(r"\b(?:she|he|her|his|him)\b", re.I)
_LIST_LINE = lazy_compile(r"^\s*(?:[-*]|\d+[.)])\s+(?P<line>\S.*)$", re.M)
_MARKS = lazy_compile(r"\[([^\]]*)\]\([^)]*\)|[*_`]|\[\s*[xX ]?\s*\]")


def _frame_refs(result: dict) -> list[dict]:
    """The reminders, goals and documents an answer used, as (kind, id): never `note_ids` (L-chat-734)."""
    rows = dict.fromkeys((r["kind"], r.get("note_id")) for r in result.get("grounding") or [] if r.get("kind") not in (None, "note"))
    return [{"kind": k, "id": i} for k, i in rows if isinstance(i, int)][:FRAME_NOTES]


def _frame_ids(result: dict) -> list[int]:
    ids = [r["note_id"] for r in result.get("grounding") or [] if isinstance(r.get("note_id"), int) and r.get("kind") in (None, "note")]
    return list(dict.fromkeys(ids + [int(i) for i in _LINKED.findall(str(result.get("text") or ""))]))[:FRAME_NOTES]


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
    return next((n for n in sorted(names) if re.search(rf"\b{n}\b", asked, re.I) and n not in _CALENDAR_NAMES), "")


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


def _noun_span(span: str) -> str:
    """A subject span as a noun phrase: no question verb inside it, no leading state word."""
    return _SPAN_EDGE.sub("", _SPAN_VERB.sub("", span)).strip()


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
    span = _noun_span(_asked_span(asked, subject_terms(asked)).strip(" “”\"'")) if asked else ""
    text = str(result.get("text") or "")
    return {
        "note_ids": ids,
        **({"refs": refs} if refs else {}),
        "subject": _plain(span or composer_frame.note_title(lead)),
        "person": _person(asked, lead) if lead else "",
        **({"place": place} if (place := _place(text, today)) else {}),
        "ask": " ".join(asked.split())[:200],
        "dates": _frame_days(text, today),
        "window": composer_shift.frame_window(asked, today),
        "items": [_plain(m.group("line")) for m in _LIST_LINE.finditer(text)][:FRAME_ITEMS],
    }
