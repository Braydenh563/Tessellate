"""How a day is said in an answer, and a note's own relative days told as the days they meant ("today", written
2 September, is "on 2 September"). Split from `composer_digest_sentences`, so a summary (`composer_study`) reads it
without the digest and no import runs in a circle."""

from __future__ import annotations

import re
import sys
from contextvars import ContextVar
from datetime import date, datetime, time, timedelta

from tessellate.ai import factgraph, realise, recognise as recogniser, recognise_questions, when as when_words
from tessellate.ai.composer_digest_words import weekday_alone
from tessellate.core import text_memo
from tessellate.core.lazyre import lazy_compile
from tessellate.core.calendar_words import MONTHS, WEEKDAYS, day_said


#: **How a day a note named is said back** (the owner, 2026-10-31, INBOX
#: 1461: "both", the date and how far back, and "changed in how they are
#: referred based on context or perceived user speech patterns or emotion").
#: The register is the question's; the distance is the day's from today:
#: "close" is today or yesterday (said relatively only, in every register),
#: "week" two to six days back (by its weekday), "near" within five weeks,
#: "far" within six months, "distant" beyond. INBOX 1483 (the owner: "it
#: sounds wierd and not natural"): the relative time leads and the date
#: follows only where it helps ("three weeks ago, on 8 October", "on 20
#: July", "last Tuesday"), never a bracketed "(three weeks ago)" after a
#: date; "when did I" keeps the date first, said as a person would ("on 8
#: October, about three weeks ago"). One table, never a branch per case.
_REGISTER: ContextVar[str] = ContextVar("digest_register", default="plain")
#: The owner, 2026-12-13: "written back in November" is too vague. A gone day is named in every register,
#: with its weekday within the fortnight ("a week ago, on Friday 4 December"), never only its month.
_SAY_WHEN: dict[str, dict[str, str]] = {
    "plain": {"close": "{rel}", "week": "{weekday}", "fortnight": "{rel}, {on_weekday}", "near": "{rel}, {on}", "far": "{on}", "distant": "{on}"},
    #: Casual stays relative within the weeks (INBOX 1441, 1668: no date unasked); past them, the day.
    "casual": {"close": "{rel}", "week": "{weekday}", "fortnight": "{rel}", "near": "{rel}", "far": "{on}", "distant": "{on}"},
    "exact": {"close": "{rel}", "week": "{on_weekday}", "fortnight": "{on_weekday}, {about}", "near": "{on}, {about}", "far": "{on}, {about}", "distant": "{on}, {about}"},
    #: "How long ago did I ...": the distance first, then the date.
    "ago": {"close": "{rel}", "week": "{rel}, {on_weekday}", "fortnight": "{rel}, {on_weekday}", "near": "{rel}, {on}", "far": "{rel}, {on}", "distant": "{rel}, {on}"},
}
_ECHO: ContextVar[tuple] = ContextVar("digest_echo", default=())


def _echoed(start: date, today: date) -> str:
    """The question's own time word that holds `start`, or ""."""
    monday = today - timedelta(days=(today.weekday() - _week_first()) % 7)
    first = today.replace(day=1)
    spans = {
        "today": (today, today), "yesterday": (today - timedelta(days=1),) * 2,
        "this week": (monday, today), "last week": (monday - timedelta(days=7), monday - timedelta(days=1)),
        "this month": (first, today), "last month": ((first - timedelta(days=1)).replace(day=1), first - timedelta(days=1)),
    }
    return next((w for w in _ECHO.get() if spans[w][0] <= start <= spans[w][1]), "")


def _ago(day: date, today: date) -> str:
    """How far back `day` is, as a person says it: "yesterday", "five days
    ago", "three weeks ago", "three months ago"."""
    gap = (today - day).days
    if gap <= 1:
        return ("today", "yesterday")[max(gap, 0)]
    if gap < 7:
        return f"{realise.count_word(gap)} days ago"
    if gap < 35:
        #: The card's rounding (`realise.weeks_gone`), so 27 days is four weeks on both.
        weeks = realise.weeks_gone(gap)
        return "a week ago" if weeks == 1 else f"{realise.count_word(weeks)} weeks ago"
    #: Whole months gone, as people count them: 109 days is "three months ago".
    months = int(gap / 30.44)
    if months < 12:
        return "a month ago" if months <= 1 else f"{realise.count_word(months)} months ago"
    years = gap // 365
    return "a year ago" if years <= 1 else f"{realise.count_word(years)} years ago"


def _about_ago(gap: int) -> str:
    """How far back, rounded as a person rounds after "about": 86 days is
    "about three months ago", never "about two months ago" (`_ago` counts
    whole units gone, for a phrase said without "about")."""
    if gap < 35:
        weeks = max(round(gap / 7), 1)
        return "about a week ago" if weeks == 1 else f"about {realise.count_word(weeks)} weeks ago"
    months = round(gap / 30.44)
    if months < 12:
        return "about a month ago" if months <= 1 else f"about {realise.count_word(months)} months ago"
    years = round(gap / 365.25)
    return "about a year ago" if years <= 1 else f"about {realise.count_word(years)} years ago"


def _week_first() -> int:
    """The person's first day of the week (0 Monday), from the settings the
    app has loaded; Monday with none (a unit test, a prompt before start)."""
    from tessellate.core import config

    deps = sys.modules.get("tessellate.core.deps")
    loaded = deps.peek_config() if deps else None
    return config.week_first_day(loaded) if loaded is not None else 0


def _gone_distance(gap: int, week: bool, close: bool) -> str:
    """How far back a gone day is, as the rule table keys it."""
    if gap <= 1 or close:
        return "close"
    if gap < 7 and not week:
        return "week"
    if gap <= 14 and not week:
        return "fortnight"
    return "near" if gap < 35 else "far" if gap < 183 else "distant"


def _when_gone(on: str, start: date, today: date, week: bool = False) -> str:
    """A day (or a week from its first day) that has gone by, said by the
    rule table: `on` is its exact form ("on 20 July", "in the week of 13 July")."""
    gap = (today - start).days
    this_monday = today - timedelta(days=(today.weekday() - _week_first()) % 7)
    last_week = week and this_monday - timedelta(days=7) <= start < this_monday
    rel = "last week" if last_week else _ago(start, today)
    exact = _REGISTER.get() == "exact"
    echoed = _echoed(start, today)
    if echoed and not exact:
        return echoed
    if echoed:
        #: "When did I ... last week": the date, then their own words.
        return f"{on}, {echoed}" if gap > 1 else rel
    #: Last week is close, said as "last week", except to "when did I":
    #: only today and yesterday go without their date there.
    distance = _gone_distance(gap, week, last_week and not exact)
    name = WEEKDAYS[start.weekday()]
    weekday = f"on {name}" if start >= this_monday else f"last {name}"
    about = _about_ago(gap) if rel.endswith(" ago") else rel
    return _SAY_WHEN[_REGISTER.get()][distance].format(
        on=on, rel=rel, weekday=weekday, on_weekday=f"on {name} {_day(start, today)}", about=about)


def _day(d: date | None, today: date) -> str:
    return "an undated day" if d is None else day_said(d, today)


#: The day the note being read was written and the day it is now, so a
#: relative time is said as the day it meant (B3).
_TODAY: ContextVar[date | None] = ContextVar("digest_today", default=None)
_PIN = lazy_compile(
    r"\b(?P<pre>(?:before|by|until|in|from) )?(?:the (?P<nth>\d{1,2})(?:st|nd|rd|th) of )?(?P<which>next|this|last) (?P<unit>week|month|weekend)\b(?! of\b)",
    re.I,
)
#: "the last week of term", "the next month of training": a span of something else, not a day to pin (L-chat-331).
_OF_SOMETHING = lazy_compile(r"^\s+of\b", re.I)


def _pin(text: str, written: date) -> str:
    """"This week" written on 17 July is "the week of 17 July" now (CHAT_PLAN
    B3): true on the day it was written, and wrong said today with no day.
    "The 14th of next month" written in October is 14 November."""
    today = _TODAY.get() or written
    gone: list[str] = []

    def said(m: re.Match) -> str:
        step = {"next": 1, "this": 0, "last": -1}[m.group("which").lower()]
        pre, unit = m.group("pre") or "", m.group("unit").lower()
        if unit == "month":
            index = written.month - 1 + step
            year, month = written.year + index // 12, index % 12 + 1
            name = MONTHS[month - 1] + (f" {year}" if year != today.year else "")
            if m.group("nth"):
                return f"{pre}{int(m.group('nth'))} {name}"
            return f"{pre if pre.strip().lower() != 'in' else ''}in {name}"
        if unit == "weekend":
            saturday = written + timedelta(days=(5 - written.weekday()) % 7 + 7 * step)
            return f"{pre}the weekend of {_day(saturday, today)}"
        #: The week the app's one resolver means (`when.span`, Monday first,
        #: as the Mentions chip draws it); "before next week" is before its
        #: Monday, a day the person can check (the owner, 2026-10-11).
        found = when_words.span(f"{m.group('which').lower()} week", written, "future")
        monday = found[0] if found else written + timedelta(days=7 * step)
        first = _week_first()
        if first:
            #: The person's own first day of the week (Settings, or the
            #: browser's locale): "last week" in a note of Sunday 26 July is
            #: the week of 19 July where weeks start on a Sunday (INBOX 1461).
            monday = written - timedelta(days=(written.weekday() - first) % 7) + timedelta(days=7 * step)
        if pre.strip().lower() in ("before", "by", "until"):
            return f"{pre}{_day(monday, today)}"
        if not pre and monday + timedelta(days=7) <= today:
            #: A week gone by: its date and how far back (INBOX 1461).
            gone.append(_when_gone(f"in the week of {_day(monday, today)}", monday, today, week=True))
            return gone[-1]
        return f"{pre}the week of {_day(monday, today)}"

    text, planned = _pin_spans(_PIN.sub(said, text), written, today, gone)
    return _said_gone(_pin_weekdays(_was_going(text) if planned else text, written, today, gone), gone)


def _said_from_its_day(found, written: date, today: date) -> bool:  # noqa: ANN001
    """Whether a found day is told from the day it was written ("today", "in two weeks"), so it moves as the note ages."""
    return found.kind in ("date", "datetime") and (found.text.lower() in _DEICTIC or (written != today and bool(_RELATIVE_TIME.match(found.text))))


def _not_said_here(text: str, spans: list, gone: list[str]) -> list:
    """"In the week of 1 March, about two weeks ago" is this file's own, counted from today, not the note's to count again."""
    said = [(at, at + len(phrase)) for phrase in gone if (at := text.find(phrase)) >= 0]
    return [found for found in spans if not any(a <= found.start < b for a, b in said)]


def _pin_spans(text: str, written: date, today: date, gone: list[str]) -> tuple[str, bool]:
    """"Trimmed my first bowl today", written 2 September, is "on 2
    September"; under that day's own label the day is dropped (`_lines`).
    The flag says a gone tomorrow or tonight was pinned: a plan, said as one."""
    planned = False
    for found in reversed(_not_said_here(text, _spans(text, written), gone)):
        if _in_a_title(text, found) or _OF_SOMETHING.match(text[found.end:]) or not when_words.tells_the_day(text, found.start, found.end):
            continue
        if _said_from_its_day(found, written, today):
            day = found.value.date() if isinstance(found.value, datetime) else found.value
            if day == today and written == today:
                #: Today's "today" and "tonight" are still true (INBOX 1461).
                continue
            #: "Tomorrow at 3pm" keeps its clock time: "on 6 October at 3pm" (L94).
            at = re.search(r" at .+$", found.text, re.I) if found.kind == "datetime" else None
            stands = when_words.still_stands(text, found.start, found.end)
            on = f"{'as of' if stands else 'on'} {_day(day, today)}{at.group(0) if at else ''}"
            if day < today and not stands:
                gone.append(_when_gone(on, day, today))
                on = gone[-1]
                planned = planned or bool(re.match(r"(?:tomorrow|tonight|later today)\b", found.text, re.I))
            text = f"{text[:found.start].rstrip()} {on}{text[found.end:]}"
    return text, planned


#: A plain present verb after the writer: "you start", "I finish" (not "you were", "you started").
_PLAIN_DOING = lazy_compile(r"\b(I|you) (?!(?:am|are|was|were|had|have|has|will|would|could|should|can|did|do|does|might|must|may|need|want|plan|still|just|also|never)\b)([a-z]+)\b(?<!ed)(?<!'s)", re.I)


def _was_going(text: str) -> str:
    """"Tomorrow I start the first one" written 20 October, read in December, was a plan ("you were going to start",
    L-chat-331); "I thought the movie I saw tonight" was done, "thought" is past (the owner, 2026-12-07)."""
    pasts = {past for _, past, _ in factgraph._IRREGULAR}  # noqa: SLF001
    return text if (verb := _PLAIN_DOING.search(text)) and verb[2].lower() in pasts else _PLAIN_DOING.sub(lambda m: f"{m.group(1)} {'was' if m.group(1) == 'I' else 'were'} going to {m.group(2)}", text, count=1)


def _in_a_title(text: str, found) -> bool:  # noqa: ANN001
    """A capitalised "Tomorrow" mid-list is a title ("Tomorrow and Tomorrow and Tomorrow"), not the day (R9-5)."""
    before = text[: found.start].rstrip()
    return found.text[:1].isupper() and bool(before) and before[-1] not in ".!?:;-([*\n"


#: A weekday said alone ("moved to Friday", "on Monday", "next Tuesday"):
#: the note's week tells which, so it is said with its date once read.
_WEEK_SAID = lazy_compile(r"\s*,?\s*(?:(?:in )?the week of|back in|[\w-]+ (?:weeks?|months?|years?) ago|(?:mornings|afternoons|evenings|nights)\b|(?:next|this|last) week|\d|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b)", re.I)


def _pin_weekdays(text: str, written: date, today: date, gone: list[str]) -> str:
    """"Group project meeting moved to Friday", written Thursday 10
    September, is "moved to Friday 11 September": pinned to the note's own
    week, read back from its day when the sentence tells what happened
    ("handed in on Monday" is the Monday before), past tense once gone
    (composer-1031, item 4). A note of today keeps its weekday as said."""
    #: "My uni days are Tuesday and Thursday": two weekdays are a schedule,
    #: every week's, never one week's days.
    if written == today or len(re.findall(r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)days?\b", text, re.I)) > 1 or recogniser.recurring_schedule(text):
        return text
    tense = "past" if recognise_questions.told_as_past(text) else None
    for found in reversed(_spans(text, written, tense)):
        alone = weekday_alone(found)
        #: "Thursday next week", "Friday 11 September": its week or date is said already.
        if not alone or _WEEK_SAID.match(text[found.end:]) or not when_words.tells_the_day(text, found.start, found.end):
            continue
        #: "On Tuesday", said by `_when_gone` for a "today" of this week, is
        #: the note's day already, never read again as another week's.
        if any(found.text.lower() in g.lower() for g in gone):
            continue
        day = found.value.date() if isinstance(found.value, datetime) else found.value
        said = f"{alone.group('pre') or ''}{alone.group('day').capitalize()} {_day(day, today)}{alone.group('at') or ''}"
        if day < today:
            gone.append(said)
        text = f"{text[:found.start]}{said}{text[found.end:]}"
    return text


_COPULA_PAST = {"is": "was", "are": "were", "am": "was", "'s": " was", "'re": " were"}
#: A day led by a preposition of aim ("send the slides by Friday") is when something is due, not when it
#: happened: it stays where the note put it (L-chat-610).
_AIM_BEFORE = lazy_compile(r"\b(?:by|until|till|before|for)\s*$", re.I)


def _leads(before: str) -> bool:
    """Whether a day after `before` can lead its sentence: in the first clause and not a deadline."""
    return not re.search(r"[,;]", before) and not _AIM_BEFORE.search(before)


def _said_gone(text: str, gone: list[str]) -> str:
    """A sentence about a time gone by in the past tense ("your uni days ...
    were Tuesday and Thursday"), its one time said first when the sentence
    is the person's own ("Back in July, your uni days were ...", "Three
    weeks ago, on 8 October, you missed the bus"), as the owner wrote it
    (INBOX 1461, 1483)."""
    if not gone:
        return text
    text = re.sub(r"\b(is|are|am)\b", lambda m: _COPULA_PAST[m.group(1).lower()], text)
    phrase = gone[0]
    #: Only a day of the first clause leads: "you skipped gym, knee hurts after the run yesterday" keeps the
    #: run's day where it is, never as the day of the skip (L-chat-321).
    if len(gone) == 1 and re.match(r"(?:you|your)\b", text, re.I) and phrase in text and _leads(text[: text.index(phrase)]):
        rest = re.sub(r"\s{2,}", " ", text.replace(f" {phrase}", "", 1)).strip(" ,")
        return f"{phrase}, {rest[:1].lower()}{rest[1:]}"
    for phrase in gone:
        if ", " in phrase:
            #: An aside closes before the words go on: "three weeks ago, on
            #: 8 October, for prototyping".
            text = re.sub(rf"{re.escape(phrase)}(?= \w)", f"{phrase},", text, count=1)
    return text


#: The words for the day a note was written, said as that day once read:
#: the recogniser gives the day each means from the note's own date.
#: "Tomorrow" is said as its day too once that day is past (INBOX 1357).
_DEICTIC = frozenset(("today", "tonight", "yesterday"))
#: Time words true only on the day written: "tomorrow (at 3pm)", "in 3 days", "two weeks ago" (L94).
_RELATIVE_TIME = re.compile(r"(?:tomorrow|yesterday)(?: at .+)?$|in \w+ (?:days?|weeks?)$|\w+ (?:days?|weeks?) ago$", re.I)


@text_memo.lru(4096)
def _spans_at(text: str, written: date, tense: str | None = None) -> tuple:
    """The recogniser's first reading of each span in `text`, anchored at
    noon on the day the note was written (the one reader of date words and
    units, CHAT_PLAN decision 46)."""
    return tuple(s for s in recogniser.recognise(text, now=datetime.combine(written, time(12)), tense=tense) if not s.rank)


def _spans(text: str, written: date | None, tense: str | None = None) -> tuple:
    return _spans_at(text, written or _UNDATED, tense) if text else ()


#: The anchor for text with no day of its own: units and figures do not
#: depend on it, and a day read against it is never said.
_UNDATED = date(2000, 1, 1)
