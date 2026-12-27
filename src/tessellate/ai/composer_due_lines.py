"""Due lines (composer_plan.Event) said once and with a subject (L-chat-336): a reminder and the
note line of the same due thing fold into one line carrying the note's link,
and a subjectless dated line ("Due Monday") takes its note's name. Split from
composer_plan, whose events these are."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, timedelta

from tessellate.ai import composer_meeting_days as meeting_days
from tessellate.ai import realise, study
from tessellate.core.lazyre import lazy_compile


def _stem_set(text: str) -> set[str]:
    return set(study.content_stems(text))


_PRONOUN_LEAD = lazy_compile(r"(?:he|she|it) (?=(?:is|was|will|has|wants|needs|expects|starts|ends|leaves|arrives)\b)", re.I)
#: A dated line with no subject of its own: the due day alone ("Due Monday", "By Friday", "Is due on the 14th").
_SUBJECTLESS = lazy_compile(r"(?:(?:is|are|it's|it is)\s+)?(?:due|by|deadline|submit by|hand in by)\b", re.I)

_ASIDE = lazy_compile(r"\s*\([^)]*\)\s*$")


def with_subject(text: str, title: str) -> str:
    """A dated line with its note's name as its subject where it has none of its own."""
    if not title or title.endswith("…"):
        return text
    lead = _PRONOUN_LEAD.match(text)
    name = _ASIDE.sub("", title)  # "Priya (manager)" is Priya
    if lead and 0 < len(name.split()) <= 4:
        return f"{name} {text[lead.end():]}"
    if _SUBJECTLESS.match(text) and len(title.split()) <= 6:
        if text.strip(" .").lower() in title.lower():
            return title  # "Water bill £31, due 9 January" is the whole of it, its day never said twice
        #: "Due Monday 14 December." under "Assignment 2" says what is due (L-chat-336).
        return f"{title} {text[:1].lower()}{text[1:]}"
    return text


#: The verbs a reminder opens with, which are not what it is about ("Submit the CAB432 report": the report).
_ACT_STEMS = frozenset(study.stem(w) for w in "submit call book pay buy finish send email check do go meet start hand get make bring take".split())


def _head(text: str) -> str:
    """The first word a line is about, its opening verb passed over: "dentist" in "Dentist appointment"."""
    return next((s for s in study.content_stems(text) if s not in _ACT_STEMS and not s.isdigit()), "")


def _same_thing(reminder, note) -> bool:  # noqa: ANN001
    """A reminder and a note line on one day with one head noun are one due thing (L-chat-336)."""
    #: The day first: every reminder is asked against every dated line, and few pairs share one.
    if reminder.day != note.day:
        return False
    head = _head(reminder.text)
    return bool(head) and head in {_head(note.text), _head(note.title)}


def _by_time(e) -> tuple:  # noqa: ANN001
    """A day's rows with a time of their own first, then what its notes say of it."""
    return e.day, e.kind != "reminder" and e.noun != meeting_days.NOUN, e.minute, e.text.lower()


def merge(reminders: list, notes: list) -> list:
    """A reminder made from a note's sentence is one line, not two; so is a
    reminder beside the note line of the same due thing, said once with the
    note's link."""
    #: Copies: the reminders' events are read again by later calls, which must not see this note's link.
    kept = [replace(r) for r in reminders]
    seen = {(e.day, frozenset(_stem_set(e.text))) for e in reminders}
    for e in meeting_days.unfolded(kept, notes):
        stems = _stem_set(e.text)
        if any(d == e.day and stems and len(stems & s) / max(1, min(len(stems), len(s))) >= 0.7 for d, s in seen):
            continue
        twin = next((r for r in kept if r.kind == "reminder" and r.note_id is None and _same_thing(r, e)), None)
        if twin is not None:
            twin.note_id, twin.title, twin.shown = e.note_id, e.title, e.shown
            continue
        key = (e.day, frozenset(stems))
        if key in seen:
            continue
        seen.add(key)
        kept.append(e)
    return sorted(kept, key=_by_time)


def usually_lines(habits: list) -> list[str]:
    """A day's routines under their own heading: a habit is what usually happens, never that date's item (L-chat-942)."""
    return ["", "Usually:", *(h.line() for h in habits)] if habits else []


def only_usually(span: str, habits: list) -> str:
    """A day with only routines on it: nothing is dated, and the routines follow."""
    return "\n".join([f"Nothing is dated {span}.", *usually_lines(habits)])


#: a bare "what is due" (no window named) also wants the due days past the default two weeks (L-chat-1663).
DUE_ONLY = lazy_compile(r"^(?:and )?(?:what|which)(?:'s|’s| is| are)? due\W*$", re.I)
#: What makes a dated line a due one: the word itself, or a day it must be done by.
_DUE_WORDED = lazy_compile(r"\b(?:due|deadline|submit\w*|hand(?:ed)? in|expires?|renew\w*|overdue|by (?:\d|mon|tue|wed|thu|fri|sat|sun))", re.I)


def about_head(found: list) -> str:
    """"Two dated items about that:", over what a due question's own subject is in."""
    said = realise.counted(len(found), "dated item")
    return f"{said[:1].upper()}{said[1:]} about that:"


def later_lines(later: list, found: list, short) -> list[str]:  # noqa: ANN001
    """The first three due-worded lines dated after the window, not already listed: "Due later: ..." (L-chat-1663)."""
    shown = {e.text for e in found}
    more = [e for e in later if e.text not in shown and (e.kind in ("reminder", "goal") or _DUE_WORDED.search(e.text))][:3]
    return ["", "**Due later**", *[f"- {e.text} ({short(e.day)})" for e in more]] if more else []


def item_chips(found: list, today: date, limit: int) -> list[str]:
    """The Next chips an answer's own items give (audit 1028 E67): open the
    first note listed, and set a reminder for the first dated note line. Each
    is a sentence the app acts on; a reminder item already is one."""
    named = next((e for e in found[:limit] if e.kind in ("note", "reminder") and e.note_id is not None and chip_title(e.title)), None)
    if named is None:
        return []
    title = chip_title(named.title)
    when = "today" if named.day == today else "tomorrow" if named.day == today + timedelta(days=1) else f"on {realise.say_day(named.day, weekday=False)}"
    return [f"Open the {title} note", *([] if named.kind == "reminder" else [f"Remind me about {title} {when}"])]  #: a reminder is already one


def chip_title(title: str) -> str:
    """A note's name as a chip says it, or "" when it is cut short or holds a
    mark the ask would trip on."""
    title = " ".join((title or "").split())
    return "" if not title or title.endswith("…") or len(title) > 40 or re.search(r"[\"“”‘’\[\]#]", title) else title


def cites(found: list) -> list[dict]:
    """The notes a due answer's items come from, as the turn's citations (notes and reminders made from one)."""
    return [{"note_id": e.note_id, "sentence": e.text} for e in found if e.note_id is not None and e.kind in ("note", "reminder")]
