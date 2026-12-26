"""Advice read from the notebook without a model (L-chat-386), and a note's
figures added up (L-chat-388).

"What have I been neglecting", "which notes haven't I touched in months": the
notes left alone longest, two months or more. "What should I study before my
exam", "what should I review today": the next exam a note dates, and the notes
that share its tags. "Add up my November budget": the figures in the note
named, summed.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock, task_line
from tessellate.ai import activity, realise
from tessellate.core.calendar_words import MONTHS_LOWER, MONTH_ALT_LOWER

_STALE = re.compile(
    r"\b(?:neglect\w*|haven'?t (?:i )?(?:touched|looked at|opened|edited|visited|revisited)|have(?:n'?t| not) (?:been )?(?:touched|looked at)|"
    r"not (?:touched|looked at|opened)|untouched|gone stale|stale|abandon\w*|forgotten about|left alone|gathering dust)\b",
    re.I,
)
#: "Why does bread go stale", "what makes crisps stale": the food, not the notes.
_GOES_STALE = re.compile(r"\b(?:go(?:es)?|going|get(?:s|ting)?|turns?|makes?|become?s?) (?:\w+ )?stale\b", re.I)
_STUDY = re.compile(
    r"\b(?:what|which)\b.*\b(?:study|revise|review|prepare|prep|read up)\b.*\b(?:before|for|ahead of)\b.*\b(?:exam|test|quiz|midterm|final)s?\b"
    r"|\bwhat should i (?:review|revise|study)(?: today| now| next| first| this week)?$",
    re.I,
)
#: A note's own sentence saying what comes first (L-chat-7912): it answers "what should I revise first".
#: "Revise thermodynamics first, then optics", never "study the first chapter" nor a job of work ("review the budget first").
_FIRST_SAID = re.compile(r"[^.!?\n]*\b(?:revise|study)\b[^.!?\n]*(?<!\bthe )(?<!\ba )(?<!\bmy )\bfirst\b(?![ -](?!then\b|and\b|before\b|because\b|since\b|as\b|for\b|so\b)\w)[^.!?\n]*", re.I)
_EXAM = re.compile(r"\b(?:exams?|tests?|quiz(?:zes)?|midterms?|finals?)\b", re.I)
_SUM = re.compile(r"^(?:please |can you |could you )?(?P<op>add up|sum(?! up\b)|sum up(?= (?:all )?(?:the )?(?:figures|numbers|amounts|costs)\b)|total(?: up)?|tally(?: up)?|what(?:'s| is) the (?:total|sum|average|mean) (?:of|in|for)) (?:all )?(?:the )?(?:figures |numbers |amounts |costs )?(?:in |on |of )?(?P<name>.+)$", re.I)
#: "since August", "since 1 August", "in three months": the asker's own line, in place of two months.
_SINCE = re.compile(rf"\bsince (?:(?P<day>\d{{1,2}})(?:st|nd|rd|th)? )?(?P<month>{MONTH_ALT_LOWER})\b", re.I)
_FOR = re.compile(r"\b(?:in|for) (?:the last |over )?(?P<n>\d+|two|three|four|five|six|nine|twelve) (?P<unit>months?|weeks?)\b", re.I)
_WORDS_N = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12}
#: "which three notes have I neglected the longest": only that many.
_HOW_MANY = re.compile(r"\b(?:which|what|the|my|show(?: me)?|list) (?P<n>\d+|two|three|four|five|six|seven|eight|nine|ten) (?:notes?|of my notes)\b", re.I)
_STALE_DAYS = 60
_STALE_SHOWN = 6
_EXAM_AHEAD = 21


def _notes(session: Session) -> list:
    from tessellate.core.database import Entry

    return session.scalars(
        select(Entry).where(Entry.is_deleted == False, Entry.is_private == False, Entry.map_topic == False,  # noqa: E712
                            Entry.is_draft == False, Entry.is_board == False)  # noqa: E712
    ).all()


def _touched(entry) -> datetime:  # noqa: ANN001
    return max(a for a in (clock.aware_utc(entry.created_at), clock.aware_utc(entry.edited_at)) if a is not None)


def _tags(entry) -> set[str]:  # noqa: ANN001
    try:
        return {str(t).lower() for t in json.loads(entry.tags or "[]")}
    except (TypeError, ValueError):
        return set()


def _line(text: str, now: datetime) -> tuple[datetime, str]:
    """Where "untouched" starts and how it is said: the question's own month or span, else two months."""
    now = clock.aware_utc(now)
    if m := _SINCE.search(text):
        month = MONTHS_LOWER.index(m.group("month").lower()) + 1
        year = now.year if month <= now.month else now.year - 1
        if m.group("day"):
            day = date(year, month, int(m.group("day")))
            return datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc), f"since {activity._say_day(day, now.date())}"
        after = date(year + (month == 12), month % 12 + 1, 1)
        return datetime.combine(after, datetime.min.time(), tzinfo=timezone.utc), f"since {m.group('month').capitalize()}"
    if m := _FOR.search(text):
        n = int(m.group("n")) if m.group("n").isdigit() else _WORDS_N[m.group("n").lower()]
        weeks = m.group("unit").lower().startswith("week")
        unit = ("week" if weeks else "month") + ("s" if n != 1 else "")
        return now - timedelta(days=n * (7 if weeks else 30)), f"for {activity._n(n)} {unit} or more"
    return now - timedelta(days=_STALE_DAYS), "for two months or more"


def stale(session: Session, now: datetime, text: str = "") -> str:
    """The notes left alone two months or more (or since the month the question names), the longest first."""
    cut, span = _line(text, now)
    rows = sorted((e for e in _notes(session) if _touched(e) < cut), key=_touched)
    today = now.date()
    if not rows:
        return f"Nothing has gone untouched {span}: every note was made or edited after that."
    wanted = _HOW_MANY.search(text)
    shown = min(_STALE_SHOWN, int(wanted.group("n")) if wanted and wanted.group("n").isdigit() else _WORDS_N.get((wanted.group("n") if wanted else "").lower(), _STALE_SHOWN))
    named = [f"{activity._link('note', e.id, activity._title_of(e.content))} (last touched {activity._say_day(_touched(e).date(), today)})" for e in rows[:shown]]
    if wanted and shown < len(rows):
        lead = "This note has" if shown == 1 else f"These {activity._n(shown)} notes have"
        return f"{lead} gone untouched the longest: {realise.listed(named)}."
    more = f" And {activity._n(len(rows) - shown)} more." if len(rows) > shown else ""
    lead = "This note has" if len(rows) == 1 else f"These {activity._n(len(rows))} notes have"
    return f"{lead} gone untouched {span}, the longest first: {realise.listed(named)}.{more}"


def _exam(session: Session, today: date):  # noqa: ANN202
    """(note, day) of the next exam a note dates within three weeks, or None."""
    from tessellate.core.database import EntryDate

    best = None
    notes = {e.id: e for e in _notes(session)}
    for row in session.scalars(select(EntryDate).where(EntryDate.entry_id.in_(list(notes)))).all():
        day = row.at.date() if row.at else None
        note = notes.get(row.entry_id)
        if day is None or note is None or not (today <= day <= today + timedelta(days=_EXAM_AHEAD)):
            continue
        if not (_EXAM.search(activity._title_of(note.content)) or _tags(note) & {"exam", "exams", "test", "quiz"}):
            continue
        if best is None or day < best[1]:
            best = (note, day)
    return best


def study(session: Session, now: datetime, verb: str = "study") -> str | None:
    """The next exam and the notes that share its tags, or None when no note dates an exam soon."""
    today = now.date()
    found = _exam(session, today)
    if found is None:
        return None
    exam, day = found
    shared = _tags(exam) - {"exam", "exams", "test", "quiz"}
    related = sorted((e for e in _notes(session) if e.id != exam.id and _tags(e) & shared), key=_touched, reverse=True)
    days = (day - today).days
    when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {activity._n(days)} days"
    lead = f"{activity._link('note', exam.id, activity._title_of(exam.content))} is on {activity._say_day(day, today)}, {when}."
    if not related:
        return f"{lead} No other note shares its tags, so start with that note itself."
    names = [activity._link("note", e.id, activity._title_of(e.content)) for e in related[:5]]
    tag = sorted(_tags(exam) & set().union(*(_tags(e) for e in related)))
    tag_said = f"the {tag[0]} tag" if len(tag) == 1 else "its tags"
    noun = "this note, which shares" if len(related) == 1 else "these notes, which share"
    return f"{lead} {verb.capitalize()} {noun} {tag_said}: {realise.listed(names)}."


_MONEY = re.compile(r"[$£€]\s?\d|\d\s?(?:dollars|pounds|euros|usd|gbp|eur)\b", re.I)
_FIGURE = re.compile(r"(?<![\w.])[$£€]?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![\w%])")


def _summed_note(session: Session, name: str) -> dict | None:
    """The note the sum names, when every word asked is in its title: "total cost of the dentist and car
    service" is not the Car service note's sum."""
    from tessellate.ai import composer_history

    name = re.sub(r"^(?:my|the)\s+", "", name.strip(), flags=re.I)
    name = re.sub(r"\s+note$", "", name, flags=re.I)
    thing = composer_history.named(session, name)
    if thing is None or thing["kind"] != "note":
        return None
    said = set(re.findall(r"[a-z0-9]+", thing["title"].lower()))
    if any(w not in said for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in ("my", "the", "of", "in", "on")):
        return None
    return thing


def _figures(content: str) -> list[tuple[str, float]]:
    body = re.sub(r"^#.*$", "", content or "", count=1, flags=re.M)
    #: A date's day ("18 November") is not an amount.
    body = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)? (?:" + MONTH_ALT_LOWER + r")\b", " ", body, flags=re.I)
    return [(f"{whole}{'.' + frac if frac else ''}", float(whole.replace(",", "") + ("." + frac if frac else ""))) for whole, frac in _FIGURE.findall(body)]


def sum_note(session: Session, typed: str) -> str | None:
    """"Add up my November budget": the figures in the note whose title the rest names, summed."""
    m = _SUM.match(" ".join(str(typed or "").replace("?", " ").split()))
    if not m or re.search(r"\d", m.group("name")):
        return None
    thing = _summed_note(session, m.group("name"))
    if thing is None:
        return None
    #: An amount of money is the money reader's, which knows a year, a saving and a plan from a spend
    #: (z29: "add up the budget" is $1,326.99, never the $500 saved or a year added in).
    if _MONEY.search(thing["row"].content or ""):
        return None
    figures = _figures(thing["row"].content)
    title = activity._link("note", thing["id"], thing["title"])
    if len(figures) < 2:
        return f"{title} has {'one figure' if figures else 'no figures'} to add up."
    total = sum(v for _, v in figures)
    if re.search(r"average|mean", m.group("op"), re.I):
        return f"The {activity._n(len(figures))} figures in {title} average {_said(total / len(figures))} ({_said(total)} over {len(figures)})."
    return f"The {activity._n(len(figures))} figures in {title} add up to {_said(total)} ({' + '.join(t for t, _ in figures)})."


def _said(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".") if value % 1 else f"{int(value):,}"


def said_first(session: Session) -> str | None:
    """What the newest notes say to revise first, in their words; None when none says."""
    out = []
    for entry in sorted(_notes(session), key=_touched, reverse=True):
        still = "\n".join(line for line in (entry.content or "").splitlines() if not task_line.DONE_TASK.match(line))
        if found := _FIRST_SAID.search(still):
            words = task_line.LEAD.sub("", re.sub(r"^[-*+#>\s]*", "", found.group(0))).strip()
            out.append(f"{activity._link('note', entry.id, activity._title_of(entry.content))}: {words}.")
    return " ".join(out[:3]) or None


def answer(session: Session, typed: str, now: datetime) -> str | None:
    """The advice or the sum the question asks for, or None."""
    text = " ".join(str(typed or "").replace("?", " ").split())
    if len(text) > 160:
        return None
    if (summed := sum_note(session, text)) is not None:
        return summed
    if _STUDY.search(text):
        verb = next((v for v in ("review", "revise", "study") if re.search(rf"\b{v}\b", text, re.I)), "study")
        said = said_first(session) if re.search(r"\bfirst$", text, re.I) else None
        if advice := " ".join(filter(None, (said, study(session, now, verb)))):
            return advice
        if re.search(r"\breview\b", text, re.I):
            return stale(session, now, text).replace("gone untouched", "gone untouched, so they are the ones to review", 1)
        return None
    if _STALE.search(text) and (not _GOES_STALE.search(text) or re.search(r"\bnotes?\b", text, re.I)) and re.search(r"\b(?:what|which|show|list|any)\b", text, re.I) and not re.search(r"\b(?:boards?|maps?|documents?|files?)\b", text, re.I):
        return stale(session, now, text)
    return None
