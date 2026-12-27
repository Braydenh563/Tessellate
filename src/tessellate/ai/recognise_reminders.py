"""Magic Add and the repeat rules: a reminder sentence with its time taken out (audit K24, BK11).

Moved whole out of `ai/recognise.py`. It sits above the recogniser: it reads a
sentence with `recognise.recognise` and resolves its day with
`recognise.resolve`, so `recognise` never imports it. Callers import from here.
"""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, datetime, time, timedelta

from tessellate.ai.recognise import (
    Span,
    _END_OF_DAY_WORDS,
    _part_alone,
    _still_tonight,
    recognise,
    resolve,
    spans_to_come,
    strip_lead,
)
from tessellate.ai.recognise_days import dotted_clocks, in_part, monthly_day_again, no_such_day, unread_clock, which_after_next, window_opens
from tessellate.ai.repeat_exceptions import NO_MONTH, UNKNOWN, WHICH_COUNTRY, left_out, real_parts, with_parts
from tessellate.ai.recognise_repeats import end_said, limit_said, rule_words, says_repeat, second_question, unkept_repeat, weekly_question
from tessellate.ai.recognise_rules import _STORED_REPEATS, _add_months, _day_fits, _on_pattern, _rule_parts, next_occurrence, past_end
from tessellate.ai.recognise_windows import _WEEKDAY_CODES, HOLIDAY_NAMES
from tessellate.core.calendar_words import day_said, usual_clock
from tessellate.core.clock import on_users_zone
from tessellate.core.lazyre import lazy_compile
from tessellate.core.bare_hours import heard_in

# --- Magic Add: a reminder sentence with its time taken out (UX-01) ---------
#
# `resolve` reads the whole sentence, so "call mum tomorrow at 5pm" resolves as
# it stands; what it cannot say is which words were the time. The reminder that
# fires should read "Call mum", not "Call mum tomorrow at 5pm" a day later. The
# words cut are the spans `recognise` reads as a time, so what is stripped is
# exactly what was read, by the same reader.

# "Call mum tomorrow evening, high priority": the placeholder's own example.
_PRIORITY = lazy_compile(r"\b(high|low)\s+priority\b", re.IGNORECASE)
_TIME_KINDS = frozenset({"date", "datetime", "time", "range", "recurrence", "alert"})
#: The reminder repeats the app can store (`routes_reminders.Recurring`).
#: A rule the store keeps as itself (TIMELINE_PLAN 11 row 8): every other
#: week, weekdays, the last Friday of the month. The hour is the due time's.
STORED_RULE = lazy_compile(
    r"FREQ=(?:DAILY|WEEKLY|MONTHLY|YEARLY)(?:;INTERVAL=[1-9]\d?)?"
    r"(?:;BYDAY=(?:-1|[1-4])?(?:MO|TU|WE|TH|FR|SA|SU)(?:,(?:MO|TU|WE|TH|FR|SA|SU)){0,6})?(?:;BYMONTHDAY=(?:[1-9]|[12]\d|3[01]))?"
    r"(?:;BYMONTH=\d{1,2}(?:,\d{1,2}){0,10})?(?:;BYSETPOS=(?:-1|1))?(?:;HOLIDAYS=[A-Z]{2}(?:-[A-Z0-9]{1,6})?)?(?:;NOTON=(?:\d{4}){1,2}(?:,(?:\d{4}){1,2}){0,5})?(?:;UNTIL=\d{8})?"
)


def keeps(rule: str) -> bool:
    """Whether the store takes a rule: its shape, and days a calendar has."""
    return bool(STORED_RULE.fullmatch(rule)) and real_parts(rule) == rule


def stored_repeat(rule: str) -> str | None:
    """The reminder's `recurring` value for an RRULE: one of the three words
    when the rule is one of them (the due day carries the weekday or the
    day of the month), else the rule itself, or None when the store cannot
    say it: nothing is saved as a repeat it is not."""
    head = rule.split(";BYHOUR=")[0]
    if head in _STORED_REPEATS:
        return _STORED_REPEATS[head]
    found = re.fullmatch(r"FREQ=(WEEKLY|MONTHLY);BY(?:DAY=[A-Z]{2}|MONTHDAY=(\d{1,2}))", head)
    #: The 29th to the 31st is not in every month: "monthly" would carry
    #: February's 28th on into March (ledger row 414), so the day stays.
    if found and int(found.group(2) or 0) < 29:
        return _STORED_REPEATS["FREQ=" + found.group(1)]
    return head if keeps(head) else None


def kept_repeat(said: str) -> str:
    """A `recurring` handed to a tool as the store keeps it: one of the three words or a stored rule, else "none"."""
    word = said.strip()
    return word.lower() if word.lower() in _STORED_REPEATS.values() else word if keeps(word) else "none"


def _month_end(month: int, part: str, year: int, first: date) -> date:
    """The last day of a repeat first due on `first` that stops at this part of a month; with no year, the next one."""
    def of(y: int) -> date:
        if part == "start":
            return date(y, month, 1) - timedelta(days=1)
        return date(y, month, 15 if part == "middle" else monthrange(y, month)[1])

    if year:
        return of(year)
    return next(d for d in (of(first.year), of(first.year + 1), of(first.year + 2)) if d >= first)


def _last_day(limit: str, rule: str, first: datetime, now: datetime) -> date | None:
    """The last day of a repeat first due at `first` that these words end, or None when they cannot be kept."""
    if (end := end_said(limit)) is None:
        return None
    kind, said = end
    if kind == "days":
        return first.date() + timedelta(days=said - 1)
    if kind == "months":
        return _add_months(first, said, {}, first.day).date() - timedelta(days=1)
    if kind == "times":  # only the days that happen are counted
        at = on_its_repeat(rule, first)
        for _ in range(said - 1):
            at = next_occurrence(rule, at, first.day)
        return at.date()
    if kind == "month":
        last = _month_end(*said, first.date())
        return last if last >= first.date() else None
    day = next((s.value for s in recognise(said, now=now, tense="future") if s.kind == "date" and s.rank == 0), None)
    if day is None:
        return None
    last = day - timedelta(days=1) if kind == "before" else day
    return last if last >= first.date() else None


def _limit_in(text: str, now: datetime, **how) -> str:  # noqa: ANN003
    """The words of `text` that end its repeat or leave days out, or ""."""
    text = window_start(text)
    spans = recognise(text, now=now, tense="future", bare_hours=True, **how)
    repeat = _its_repeat([s for s in spans if s.rank == 0])
    return limit_said(text, (repeat.start, repeat.end), repeat.value) if repeat is not None else ""


def _anchored(rule: str, due: datetime) -> dict[str, str]:
    """The weekday or month day a plain weekly or monthly rule means, written into it: a first turn left out for a
    holiday must not move every later one."""
    parts = _rule_parts(rule)
    if "BYDAY" in parts or "BYMONTHDAY" in parts:
        return {}
    if parts["FREQ"] == "WEEKLY":
        return {"BYDAY": _WEEKDAY_CODES[due.weekday()]}
    return {"BYMONTHDAY": str(due.day)} if parts["FREQ"] == "MONTHLY" else {}


def _taken_off(text: str, limit: str, now: datetime, **how) -> tuple[str, dict[str, str], str] | None:  # noqa: ANN003
    """`text` without the words that limit its repeat, the rule parts that leave days out, and the words that end
    it. None for two ends."""
    extra: dict[str, str] = {}
    end = ""
    while limit:
        if (parts := left_out(limit, how.get("locale"))) is not None:
            extra |= parts
        elif end:
            return None
        else:
            end = limit
        text = " ".join(text.replace(limit, " ", 1).split())
        limit = _limit_in(text, now, **how)
    return text, extra, end


def _not_kept(extra: dict[str, str]) -> str:
    """What to ask when the days left out cannot be stored: whose holidays, or which months are left."""
    if extra.get("HOLIDAYS") == UNKNOWN:
        return WHICH_COUNTRY
    return NO_MONTH if extra.get("BYMONTH") == "" else ""


def _with_its_end(text: str, limit: str, now: datetime, **how) -> dict | None:  # noqa: ANN003
    """The reading of a sentence whose repeat ends or leaves days out: read without those words, then kept as the
    rule's parts, the days left out before an end is counted. None when the end cannot be kept, and it is asked."""
    said = _taken_off(text, limit, now, locale=how.get("locale"), known=how.get("known"))
    if said is None:
        return None
    text, extra, end = said
    parsed = parse_reminder_text(text, now, **how)
    if not parsed or parsed.get("ask") or parsed.get("confirm") or not (rule := parsed.get("recurring")):
        return None
    if ask := _not_kept(extra):
        return {**parsed, "due_at": None, "recurring": "none", "ask": ask}
    kept = next((k for k, v in _STORED_REPEATS.items() if v == rule), rule)
    due = first = parsed["due_at"]
    if extra:
        kept = with_parts(kept, _anchored(kept, due) | extra)
        first = on_its_repeat(kept, due)
        if first.year > due.year + 8:  # no turn falls in a kept month ("3 march except in march"); 29 february waits 8
            return {**parsed, "due_at": None, "recurring": "none", "ask": NO_MONTH}
    if end:
        if "UNTIL=" in kept or (last := _last_day(end, kept, due, now)) is None:
            return None
        kept = f"{kept};UNTIL={last:%Y%m%d}"
    return {**parsed, "recurring": kept, "due_at": first}


def first_of(rule: str, now: datetime) -> datetime | None:
    """The first time an RRULE from `recognise` falls after `now`."""
    parts = dict(item.split("=", 1) for item in rule.split(";"))
    hour, minute = int(parts.get("BYHOUR", 9)), int(parts.get("BYMINUTE", 0))
    for ahead in range(0, 370):
        day = now.date() + timedelta(days=ahead)
        if not _day_fits(day, parts):
            continue
        at = datetime.combine(day, time(hour, minute), now.tzinfo)
        if at > now:
            return at
    return None


def on_its_repeat(rule: str, due: datetime) -> datetime:
    """`due`, or the next day the rule falls on at its clock when it is not one ("every weekend at 10", first due a Tuesday)."""
    parts = _rule_parts(rule)
    if _day_fits(due.date(), parts):
        return due
    if "BYSETPOS" not in parts and _on_pattern(due.date(), parts):  # its day, but one left out: the rule's next turn
        return next_occurrence(rule, due)
    at = f"FREQ={parts['FREQ']}" + "".join(f";{k}={parts[k]}" for k in ("BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "HOLIDAYS", "NOTON") if k in parts)
    return first_of(f"{at};BYHOUR={due.hour};BYMINUTE={due.minute}", due) or due


def repeat_in(said: str, now: datetime) -> str | None:
    """How often a few words alone say ("every weekday", "every friday until march"), as the store keeps it; None
    when it cannot be kept."""
    parsed = parse_reminder_text(f"{said} at 9am", now)
    if parsed is None or parsed.get("ask") or parsed.get("recurring") in (None, "none"):
        return None
    return parsed["recurring"]


def _known_day(spans: list, now: datetime) -> datetime | None:
    """A day `resolve` cannot know but the caller does ("on my birthday"), at the usual ring time."""
    day = next((s.value for s in spans if s.kind == "date"), None)
    return datetime.combine(day, usual_clock[0](), now.tzinfo) if day else None


def _spoken_instant(spans: list) -> datetime | None:
    """The datetime a sentence's own span names. "this evening, 6:30" and
    "tonight when I get back, say 7:30pm": a day part (no digits) and a clock
    apart from it. The clock said is the time; the day part only says which day."""
    day_span = next((s for s in spans if s.kind == "datetime"), None)
    if day_span is None:
        return None
    instant = day_span.value
    if not re.search(r"\d|noon|midnight", day_span.text):
        clock = next((s for s in spans if s.kind == "time" and isinstance(s.value, time)), None)
        if clock is not None:
            part = next(iter(re.findall(r"morning|afternoon|evening|tonight|night", day_span.text.lower())), None)
            instant = datetime.combine(instant.date(), in_part(clock.value, part, clock.text.lower()))
    return instant


def _start_of(spans: list) -> date | None:
    """The first day the spans name, a stretch by its first day."""
    for s in spans:
        value = s.value[0] if s.kind == "range" else s.value
        if s.kind in ("date", "datetime", "range") and isinstance(value, date):
            return value.date() if isinstance(value, datetime) else value
    return None


def _repeat_instant(spans: list, repeat: Span, now: datetime) -> datetime | None:
    """The first time of a repeat that names its days, at the clock said anywhere in the sentence, from the day it
    is said to start ("every Tuesday from 5 January")."""
    rule = repeat.value
    clock = next((s.value for s in spans if s.kind in ("time", "datetime") and _says_clock(s)), None)
    if clock is not None and "BYHOUR" not in rule:
        rule += f";BYHOUR={clock.hour};BYMINUTE={clock.minute}"
    start = _start_of([s for s in spans if s is not repeat])
    after = datetime.combine(start, time(0), now.tzinfo) - timedelta(minutes=1) if start else now
    return first_of(rule, max(after, now))


def _passed_today(at: datetime | None, now: datetime, spans: list) -> datetime | None:
    """`at`, moved to next month when it is a day of the month said late on that day (L-general-6558)."""
    if at is None or at > now or at.date() != now.date():
        return at
    again = next(filter(None, (monthly_day_again(x.text, now.date()) for x in spans if x.kind in ("date", "datetime"))), None)
    return datetime.combine(again, at.timetz()) if again else at


def _reminder_instant(text: str, now: datetime, locale: str | None, tense: str, spans: list, repeat: Span | None) -> datetime | None:
    """When the sentence says the reminder is due, or None."""
    if _only_topics(text, spans):
        return None
    if repeat is not None and ("BYDAY" in repeat.value or "BYMONTHDAY" in repeat.value):
        return _repeat_instant(spans, repeat, now)
    #: The past (a timeline entry, "on 3 october") is the recogniser's
    #: reading; `resolve` reads only time to come.
    at = resolve(text, now, locale=locale) if tense == "future" else None
    instant = _spoken_instant(spans)
    if instant is not None and (at is None or at.date() == instant.date()):
        at = instant
    at = _still_tonight(at, now, _part_alone(text)) or _known_day(spans, now)
    if repeat is None:
        at = _passed_today(at, now, spans)
    if repeat is not None and (at is None or "BYHOUR" in repeat.value):
        at = first_of(repeat.value, now) or at
    return at


#: Before the clock bare ("Dinner sat 7pm"), after it only at the end ("7pm sat.", "6pm on sun").
_DAY_BEFORE = lazy_compile(r"\b(?:on\s+)?(?:sat|sun|wed)\s+\Z", re.I)
_DAY_AFTER = lazy_compile(r"\s+(?:on\s+)?(?:sat|sun|wed)\b(?=\s*(?:[.,!?]|\Z))", re.I)


#: After one of these the short word is the thing itself ("some sun", "we sat", "to wed", "Mr Sun", "the SAT", "protect from sun", "lunch with Sun").
_NOT_A_DAY_AFTER = frozenset("a an the some any to of we i you they he she it mr mrs ms dr miss my our their his her in from with without under and or".split())
#: A verb left alone has lost its object: "Call Sun", "Meet Wed".
_NEEDS_AN_OBJECT = frozenset("call meet visit see email text ring phone message ask tell pay get buy book".split())


def _short_days_beside(text: str, spans: list, due) -> list[tuple[int, int]]:  # noqa: ANN001
    """The spans of a short weekday touching a clock, to cut with it: only when the reading used it as the day
    (`due` falls on it) and the words left still say what to do. In doubt the word stays."""
    cuts = []
    for clock in (s for s in spans if s.kind == "time" and due is not None):
        found = _DAY_BEFORE.search(text[: clock.start]) or _DAY_AFTER.match(text, clock.end)
        if found and _is_the_day(text, found, clock.start, due):
            cuts.append(found.span())
    return cuts


def _is_the_day(text: str, found: re.Match, clock_start: int, due) -> bool:  # noqa: ANN001
    word = found.group().split()[-1]
    if not due.strftime("%A").lower().startswith(word.lower()):
        return False
    ahead = [w for w in text[: min(found.start(), clock_start)].lower().split() if w not in ("on", word.lower())]
    return not ahead or not (ahead[-1] in _NOT_A_DAY_AFTER or (len(ahead) == 1 and ahead[0] in _NEEDS_AN_OBJECT))


def _reminder_words(text: str, spans: list, due=None) -> tuple[str, str]:  # noqa: ANN001
    """The reminder's own words (the time cut out) and its priority."""
    #: A holiday span is the bare name, so the "on" before it goes too, or "Call mum on please" is left.
    #: A clock takes its own "at" or "by" too, or "golf at 1am at the park" is kept as "golf at at the park".
    cuts = [(_lead_prep(text, s.start) if _HOLIDAY.match(s.text.lower()) else _start_lead(text, _clock_start(text, s)), s.end) for s in spans if _is_time_words(s, text, spans)]
    #: "what I did before at 5pm": the clock's own "at" went, so the "before" ahead of it is the reminder's.
    cuts = [(start if _CLOCK_LEAD.match(text[start:end]) else _deadline_start(text, start), end) for start, end in cuts]
    #: "sat", "sun" and "wed" are words too, so the reader of spans leaves them; beside a clock they are the day.
    cuts += _short_days_beside(text, spans, due)
    priority = "normal"
    said = _PRIORITY.search(text)
    if said:
        priority = said.group(1).lower()
        cuts.append(said.span())
    rest = text
    #: A holiday span is the bare name, so "on" before it would be left stranded ("Call mum on please").
    for start, end in sorted(cuts, reverse=True):
        rest = _without_lead(rest[:start], rest[end:]) + " " + rest[end:]
    rest = _EMPTY_BRACKETS.sub(" ", rest)
    #: "Tomorrow: dentist 2pm!" leaves "dentist !".
    rest = re.sub(r" (?=[!?](?:\s|$))", "", re.sub(r"\s+", " ", rest)).strip(" ,.;:-")
    rest = _trim_dangling(strip_lead(rest))
    if not any(s.kind == "recurrence" for s in spans):
        rest = _keep_due_day(rest, [s.text for s in sorted(spans, key=lambda s: s.start) if _is_time_words(s, text, spans)])
    return (rest or text.strip() or "Reminder"), priority


#: "at", "by" or "on" said before a day that is cut, with another place word after it: "golf at tomorrow 11am at the park".
_LEFT_LEAD = lazy_compile(r"(?:\s+(?:at|by|on))+\s*\Z", re.I)
_NEXT_PLACE = lazy_compile(r"\s*,?\s*(?:at|by|in|on|with|for|near|from)\b", re.I)
#: The verbs whose own "on" is not the day's: "log on tomorrow at the library".
_KEEPS_ON = lazy_compile(r"\b(?:log|sign|turn|switch|put|try|carry|hold|move|get|go|keep|check|work|pass|clock)(?:s|ged|ed|ging|ing)?\s+on\s*\Z", re.I)


def _without_lead(before: str, after: str) -> str:
    """The words before a cut time, without the "at" that stood before its day ("golf at at the park", owner 2026-12-22)."""
    if not _NEXT_PLACE.match(after) or _KEEPS_ON.search(before):
        return before
    return _LEFT_LEAD.sub("", before)


#: "before friday", "until 5pm", "no later than monday": the word that made it a deadline goes with the time. "the till" is a thing.
_DEADLINE = lazy_compile(r"\b(?:before|until|(?<!\bthe )(?<!\ba )(?<!\bmy )(?<!\bour )till|no later than|not later than)\s+(?:the\s+)?\Z", re.I)
#: "the day before", "the week before": there the word belongs to the thing, not the deadline.
_COUNTED = lazy_compile(r"\b(?:day|night|week|month|year|hour)s?\s+\Z", re.I)
#: "(friday)" cut leaves its brackets.
_EMPTY_BRACKETS = lazy_compile(r"\([ ,.;:-]*\)|\[[ ,.;:-]*\]")
#: A verb whose "on" is its own: "turn the oven on tomorrow", "log on tomorrow". The date's own goes: "sign the form on 3/1", and
#: "put the bins out on 5 january", where the verb has its particle already.
_PARTICLE_VERB = lazy_compile(
    r"\b(?:turn|switch|leave|keep|put|plug)(?:s|ged|ed|ging|ing)?\b(?!.*\b(?:out|up|in|away|off|down|back)\b)|\b(?:log|sign)(?:s|ged|ed|ging|ing)? on\Z", re.I
)


#: A cut that took its clock's own "at" or "by" with it.
_CLOCK_LEAD = lazy_compile(r"(?:at|by|around)\s", re.I)


def _deadline_start(text: str, start: int) -> int:
    """Where a cut starts once a "before" or "until" right before it goes too."""
    found = _DEADLINE.search(text[:start])
    return found.start() if found and not _COUNTED.search(text[: found.start()]) else start


def _clock_start(text: str, span) -> int:  # noqa: ANN001
    """Where a clock's cut starts: its "at" or "by" goes with it; a day's words keep theirs."""
    found = re.search(r"\b(?:at|by|around)\s+\Z", text[: span.start], re.I) if re.match(r"\d|noon|midnight", span.text, re.I) else None
    return found.start() if found else span.start


def _lead_prep(text: str, start: int) -> int:
    """Where a cut starts once the "on", "at" or "by" right before it goes too."""
    found = re.search(r"\b(?:on|at|by)\s+\Z", text[:start], re.I)
    return found.start() if found else start


_STARTS = lazy_compile(r"\b(?:from|starting|beginning|as of)(?: on| from)?\s+\Z", re.I)


def _start_lead(text: str, start: int) -> int:
    """Where a cut starts once the "from" or "starting" a repeat's first day follows goes too."""
    found = _STARTS.search(text[:start])
    return found.start() if found else start


#: "due end of month" and "due next week" stay small; anything else kept ("Friday", "Christmas") has its capital.
_SMALL_DUE = frozenset("end next this the last start beginning middle mid".split())
_CLOCK_TAIL = lazy_compile(r"(?<!\s)\s+(?:(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)|at\s+\d{1,2}(?::\d{2})?|\d{1,2}:\d{2})\Z", re.I)


def _keep_due_day(rest: str, cut_words: list[str]) -> str:
    """"Essay due friday 5pm" is "Essay due Friday", not "Essay due": a title that
    ends on "due" has lost the day it was due when the time is cut out, so the
    day word stays and only the clock goes."""
    if not cut_words or not rest.lower().endswith(" due"):
        return rest
    day = _CLOCK_TAIL.sub("", cut_words[0].strip()).strip()
    if not day or re.fullmatch(r"(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)?", day, re.I) or day.lower().startswith("in "):
        return rest
    named = day[0].isalpha() and day.split()[0].lower() not in _SMALL_DUE
    return f"{rest} {day[0].upper() + day[1:]}" if named else f"{rest} {day}"


#: "between 8 and 10", "from 8pm to 10pm": a window of the clock. Bare numbers
#: count only when the sentence ends there or at a day word, so "between 1 and
#: 5 October" stays a date range.
_CLOCK_WINDOW = lazy_compile(
    r"\b(?:between|from)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s+(?:and|to|until|till)\s+(\d{1,2})(?::\d{2})?(?:\s*(am|pm))?\b"
    #: "3-5pm friday", "friday 3 to 5pm": no word before it, so its end has to say am or pm.
    r"|(?<![\w:.\u2013-])(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s?(am|pm)?\s?(?:-|\u2013|\sto|\suntil|\still)\s?(\d{1,2})(?::\d{2})?\s?(am|pm)\b",
    re.I,
)
_WINDOW_ENDS = lazy_compile(r"\s*(?:[,.;!?]|\Z|(?:tonight|tomorrow|today|morning|evening|night)\b)", re.I)


#: Phrasings the readers took as words or as a second time (hub 13): each is said the way they read it.
_HOUR_WORDS = "one two three four five six seven eight nine ten eleven twelve".split()
_OCLOCK = lazy_compile(rf"\b(at|by)\s+(\d{{1,2}}|{'|'.join(_HOUR_WORDS)})\s*o['\u2019]?\s?clock\b", re.I)
#: "tomorrow at one": the word alone is the hour only there ("look at one of them").
_AT_WORD = lazy_compile(rf"\b(today|tomorrow|tonight|morning|afternoon|evening|arvo|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\s+at\s+({'|'.join(_HOUR_WORDS)})(?=\s*(?:[,;!?]|\.?$|to\s+[a-z]))", re.I)
#: "this arvo" as the box's speller says it, for chat too.
_ARVO = lazy_compile(r"\b(this|today|tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\s+arvo\b", re.I)
_PART = r"(?:this (?:morning|afternoon|evening)|tonight)"
#: "today at 1 this afternoon" says the day twice: the narrower one stays.
_DAY_TWICE = lazy_compile(rf"\b(?:today|{_PART})\s+(?=(?:at\s+\d{{1,2}}(?::\d\d)?\s+)?{_PART}\b)", re.I)
_DAY_WORD = r"(tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day)"
#: "friday at 1 this afternoon": the afternoon is Friday's, not today's.
_PART_OF_DAY = lazy_compile(rf"\b{_DAY_WORD}\s+at\s+(1[0-2]|[1-9])(:\d\d)?\s+this (morning|afternoon|evening)\b", re.I)
_OFFSET = r"(in\s+(?:half an|an?|\d+(?:\.\d+)?|one|two|three|four|five|six|ten|a couple of|a few)\s*(?:hours?|hrs?|minutes?|mins?)\b)"
_TODAY = rf"(?:later today|today|{_PART})"
#: "today in an hour": the length says when; the word for today adds nothing.
_TODAY_THEN = lazy_compile(rf"\b{_TODAY}\s+{_OFFSET}", re.I)
_THEN_TODAY = lazy_compile(rf"\b{_OFFSET}\s+{_TODAY}(?![\w'\u2019])", re.I)
#: "friday from 1 to 5", "tomorrow from 1", "today for 1": right after a day word, ending the clause, it is the
#: clock it opens. Elsewhere it stays words ("pages from 3 to 5 tomorrow", "from 1 Smith Street").
_FROM_HOUR = lazy_compile(
    r"\b(today|tomorrow|tonight|morning|afternoon|evening|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\s+(?:from|for)\s+"
    r"(1[0-2]|[1-9])(:[0-5]\d)?(\s?[ap]\.?m\b\.?)?(?:\s+(?:to|until|till|-)\s+(?:1[0-2]|[1-9])(?::[0-5]\d)?(?:\s?[ap]\.?m\b\.?)?)?"
    r"(?=\s*(?:[,;!?]|\.?$|to\s+[a-z]))",
    re.I,
)
#: "a table tomorrow for 1" is how many, not when.
_PARTY = lazy_compile(r"\b(?:table|tickets?|seats?|book(?:ing)?|reservation|dinner|lunch|breakfast|room|party|order)\b", re.I)


def _from_hour(said: re.Match) -> str:
    if " for " in said[0].lower() and _PARTY.search(said.string[:said.start()]):
        return said[0]
    return f"{said[1]} at {said[2]}{said[3] or ''}{(said[4] or '').strip()}"


def said_plainly(text: str) -> str:
    """`text` with those phrasings said as the readers read them; anything else as it stands."""
    text = _OCLOCK.sub(lambda m: f"{m[1]} {_HOUR_WORDS.index(m[2].lower()) + 1 if m[2].isalpha() else m[2]}", text)
    text = _AT_WORD.sub(lambda m: f"{m[1]} at {_HOUR_WORDS.index(m[2].lower()) + 1}", text)
    text = _ARVO.sub(r"\1 afternoon", text)
    text = _DAY_TWICE.sub("", text)
    text = _PART_OF_DAY.sub(lambda m: f"{m[1]} at {m[2]}{m[3] or ''}{'am' if m[4].lower() == 'morning' else 'pm'}", text)
    text = _THEN_TODAY.sub(r"\1", _TODAY_THEN.sub(r"\1", text))
    return _FROM_HOUR.sub(_from_hour, text)


def window_start(text: str) -> str:
    """A clock window said as the time it opens ("plumber thursday between 8
    and 10" is "plumber thursday at 8"): a reminder is due when the window
    starts, not at the day's default (audit G10). An end with am or pm lends
    its half of the day to a bare start, unless that would put the start
    after the end ("11 to 1pm" opens at 11am)."""
    text = said_plainly(text)
    found = _CLOCK_WINDOW.search(text)
    if found is None:
        return text
    hour, minute, half, end_hour, end_half = found.groups()[:5] if found.group(1) else found.groups()[5:]
    #: "read pages from 3 to 5 tomorrow" is pages, not a time: a bare "from"
    #: window is never a clock (as `commands_reminders._clock_window` reads it, L207).
    if not (half or end_half or minute) and (found[0].lower().startswith("from") or not _WINDOW_ENDS.match(text, found.end())):
        return text
    if not half:
        half = window_opens(hour, end_hour, end_half)
    start = f"{hour}:{minute}" if minute else hour
    return f"{text[:found.start()]}at {start}{half or ''}{text[found.end():]}"


def _asked_for_a_day(text: str, missing: tuple[int, int, str]) -> dict:
    """A reminder on a day no calendar has: asked which day, its words without that day ("lunch on 31 June at noon")."""
    start, end, named = missing
    left = f"{text[:start]} {text[end:]}"
    spans = [s for s in recognise(left, now=datetime(2000, 1, 1), tense="future", bare_hours=True) if s.rank == 0]
    rest, priority = _reminder_words(left, spans)
    ask = f"There is no {named}. Which day should it remind you?"
    return {"text": (rest[0].upper() + rest[1:])[:500], "due_at": None, "priority": priority, "source": "rule", "ask": ask}


def _ended(said: str, text: str, repeat: Span | None, now: datetime, **how) -> dict | None:  # noqa: ANN003
    """`_with_its_end` when the repeat's words say where it stops, else None."""
    limit = limit_said(text, (repeat.start, repeat.end), repeat.value) if repeat is not None else None
    return _with_its_end(said, limit, now, **how) if limit else None


def _answered_early(said: str, text: str, spans: list, repeat, now: datetime, tense: str, **how) -> dict | None:
    """The answer settled before a time is read: whose holidays is asked, or a repeat's end."""
    if repeat is not None and f"HOLIDAYS={UNKNOWN}" in repeat.value:
        rest, priority = _reminder_words(text, spans)
        return {"text": (rest[0].upper() + rest[1:])[:500], "due_at": None, "priority": priority, "source": "rule", "ask": WHICH_COUNTRY}
    return _ended(said, text, repeat, now, **how) if tense == "future" else None


def _parsed_text(
    text: str, now: datetime, *, locale: str | None = None, known: dict | None = None, tense: str = "future"
) -> dict | None:
    """`parse_reminder_text`, inside the sentence its bare hours are read by."""
    said = text  # "at 10 to 4pm" is asked as it was written, not as the window it was read as
    text = window_start(text)
    if tense == "future" and (missing := no_such_day(text.lower(), now.date())):
        return _asked_for_a_day(text, missing)
    spans = _spans_of(text, now, locale=locale, tense=tense, known=known)
    read = spans
    due_text, spans = _due_words(text, spans) if tense == "future" else (text, spans)
    repeat = _its_repeat(spans)
    if early := _answered_early(said, text, spans, repeat, now, tense, locale=locale, known=known):
        return early
    at = _reminder_instant(due_text, now, locale, tense, spans, repeat)
    ask = (_not_understood(said, text, read, repeat, now) or _what_to_ask(text, spans, repeat, at, now)) if tense == "future" else ""
    if at is None and not ask:
        return None
    rest, priority = _reminder_words(text, spans, at)
    parsed = {
        "text": (rest[0].upper() + rest[1:])[:500],
        "due_at": None if ask else at,
        "priority": priority,
        "source": "rule",
    }
    if ask:
        return {**parsed, "ask": ask}
    _repeat_and_alert(parsed, repeat, spans)
    return parsed


def parse_reminder_text(
    text: str, now: datetime, *, locale: str | None = None, known: dict | None = None, tense: str = "future"
) -> dict | None:
    """A reminder from a sentence `resolve` reads, with no model, or None.

    {"text", "due_at", "priority", "source"}, and "recurring" ("daily",
    "weekly", "monthly") when the sentence repeats ("water the plants every
    tuesday"): the shape of `reminder_parser.parse_relative`. The text keeps
    the sentence's own words minus the time; a sentence that was only a time
    keeps itself, since an empty reminder is worse than a redundant one.
    """
    with heard_in(text):
        return _parsed_text(text, now, locale=locale, known=known, tense=tense)


def _spans_of(text: str, now: datetime, *, locale: str | None = None, known: dict | None = None, tense: str = "future") -> list:
    """The first readings of a reminder's own words, a bare number after a day its hour."""
    spans = [s for s in recognise(text, now=now, locale=locale, tense=tense, known=known, bare_hours=True) if s.rank == 0]
    return spans if tense == "past" else spans_to_come(spans, now)


# --- a time that could be two things is asked, never saved as a guess (audits b2 and c1, 2026-12-22) ---

_TWO_DAYS = "That names two days. Which one is it? For both, add them one at a time."
_TWO_TIMES = "That names two times. Which one is it? For both, add them one at a time."
#: A clock said, not a part of the day: "at 9", "9:30", "friday 9", "noon", "in 20 minutes".
_SAYS_CLOCK = lazy_compile(
    r"\d[:.]\d|\d\s?[ap]\.?m\b|\b(?:at|by|around|about)\s(?!night\b)\w|[a-z],? \d{1,2}$|noon|midday|midnight|clock|half |quarter |hours?\b|min", re.I)
_UNTIL = lazy_compile(r"\b(?:until|till|til|before|ending)\s+(?:the\s+)?\Z", re.I)
#: "the 5th and" before a day, "and 20th" after one: a second day the readers take no date from.
_DAY_THEN = lazy_compile(r"\b\d{1,2}(?:st|nd|rd|th)\s?(?:,|and|or|&|/)\s?(?:on\s)?(?:the\s)?\Z", re.I)
_THEN_DAY = lazy_compile(r"\s?(?:,|and|or|&|/)\s?(?:on\s)?(?:the\s)?\d{1,2}(?:st|nd|rd|th)\b", re.I)
_ASKED_FIRST = lazy_compile(r"\s*(?:please\s+)?(?:remind me\s*)?(?:on|at|by)?\s*\Z", re.I)
_TO = lazy_compile(r",?\s+(?:to|that|about)\s", re.I)
_AND_AT = lazy_compile(r"\band\s+(?:then\s+)?(?:on\s+|at\s+)?\Z", re.I)
_BARE_WEEKDAY = lazy_compile(r"(?:on |this |next |coming )?(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*", re.I)


def _says_clock(span: Span) -> bool:
    return bool(_SAYS_CLOCK.search(span.text))


def _time_said_first(text: str, spans: list) -> list | None:
    """The spans before the "to" of "tomorrow at 9 to pay the rent due on friday": when it goes off, the rest is its words."""
    timed = [s for s in sorted(spans, key=lambda s: s.start) if s.kind in _TIME_KINDS and s.kind != "alert"]
    if len(timed) < 2 or not _ASKED_FIRST.match(text[:timed[0].start]):
        return None
    if any(_AND_AT.search(text[:s.start]) and _TO.match(text, s.end) for s in timed[1:]):
        return None  # "tomorrow to call mum and on friday to pay rent": two reminders
    for n, s in enumerate(timed):
        if _TO.match(text, s.end):
            return timed[: n + 1]
        if n + 1 < len(timed) and text[s.end:timed[n + 1].start].strip(" ,").lower() not in ("", "at", "on"):
            return None
    return None


def _not_its_day(span: Span, text: str, repeats: bool, others: bool) -> bool:
    """A day in the words that is not when it is due: "until friday" beside a repeat, "friday's meeting" beside a time."""
    if span.kind not in ("date", "datetime", "range"):
        return False
    return repeats and bool(_UNTIL.search(text[:span.start])) or others and text[span.end:span.end + 2] in ("'s", "\u2019s")


def _said_later(text: str, spans: list, timed: list) -> list:
    """The times after the "to" of "tomorrow at 9 to pay the rent due on friday": the words' own.
    A clock alone said first leaves the day to the rest: "at midnight to see the new year"."""
    first = _time_said_first(text, spans)
    if first is None:
        return []
    first_day = any(s.kind != "time" for s in first)
    return [s for s in timed if s not in first and (first_day or _says_clock(s))]


def _due_words(text: str, spans: list) -> tuple[str, list]:
    """The text with only the days and clocks that say when it is due, and their spans; the rest stay in its words."""
    timed = [s for s in spans if s.kind in _TIME_KINDS and s.kind != "alert"]
    repeats = any(s.kind == "recurrence" for s in timed)
    later = _said_later(text, spans, timed)
    apart = [s for s in timed if s in later or _not_its_day(s, text, repeats, len(timed) > 1)]
    for s in apart:
        text = text[:s.start] + " " * (s.end - s.start) + text[s.end:]
    return text, [s for s in spans if s not in apart]


def _day_beside(span: Span, text: str, timed: list) -> bool:
    """Whether a second day no reader dates is said against this one: "the 5th and 20th"."""
    read_next = any(s.start in range(span.end, span.end + 12) for s in timed)
    return bool(_DAY_THEN.search(text[:span.start])) or not read_next and bool(_THEN_DAY.match(text, span.end))


def _days_named(said: list) -> set[date]:
    """The days those spans name: "Tuesday 5 January" is one, "Friday" beside a Tuesday's date is not."""
    days = {s.value.date() if isinstance(s.value, datetime) else s.value for s in said if not _BARE_WEEKDAY.fullmatch(s.text)}
    for s in said:
        if _BARE_WEEKDAY.fullmatch(s.text) and all(d.weekday() != s.value.weekday() for d in days):
            days.add(s.value)
    return days


def _off_its_repeat(text: str, said: list, days: set[date], repeat: Span | None) -> bool | None:
    """Whether a day is said that the repeat does not fall on and is not its start; None for a repeat naming no day."""
    if repeat is None or not days or "BY" not in repeat.value.split(";BYHOUR")[0]:
        return None
    parts = _rule_parts(repeat.value)
    return any(not _day_fits(d, parts) for d in days) and not any(_STARTS.search(text[:s.start]) for s in said)


def _two_days(text: str, timed: list, repeat: Span | None) -> bool:
    """Whether the words name more than one day it could be due."""
    said = [s for s in timed if s.kind in ("date", "datetime") and s.text.lower() not in _END_OF_DAY_WORDS]
    if any(_day_beside(s, text, timed) for s in (said if repeat is None else [*said, repeat])):
        return True
    days = _days_named(said)
    if len({s.value.split(";BYHOUR")[0] for s in timed if s.kind == "recurrence"}) > 1:
        return True
    off = _off_its_repeat(text, said, days, repeat)
    return len(days) > 1 if off is None else off


def _two_times(timed: list, repeat: Span | None) -> bool:
    """Whether the words name more than one clock time."""
    clocks = {(s.value.hour, s.value.minute) for s in timed if s.kind in ("time", "datetime") and _says_clock(s)}
    if repeat is not None and "BYHOUR" in repeat.value and _says_clock(repeat):
        parts = _rule_parts(repeat.value)
        clocks.add((int(parts["BYHOUR"]), int(parts.get("BYMINUTE", 0))))
    return len(clocks) > 1


def _its_repeat(spans: list) -> Span | None:
    """The repeat the spans say, the one with a clock first: "monthly on 15th at 6pm" says its rule twice."""
    return max((s for s in spans if s.kind == "recurrence"), key=lambda s: "BYHOUR" in s.value, default=None)


def _blanked(text: str, spans: list) -> str:
    """`text` with the words of `spans` made spaces, every other place kept; a plain figure ("1800") is left to be read."""
    for s in (s for s in spans if s.kind not in ("number", "count", "phone")):
        text = text[: s.start] + " " * (s.end - s.start) + text[s.end:]
    return text


def _has_clock(s: Span) -> bool:
    return s.kind == "time" or (s.kind == "datetime" and _says_clock(s)) or "BYHOUR" in str(s.value)


def _not_understood(said: str, text: str, spans: list, repeat: Span | None, now: datetime) -> str:
    """The question for words about the time that no reader took, or that the reminder could not keep: a clock written
    oddly, a day that could be one of two, a repeat with an end. Without it the reminder is saved for some other time."""
    timed = [s for s in spans if s.kind in _TIME_KINDS and s.kind != "alert"]
    if repeat is not None and (limit := limit_said(text, (repeat.start, repeat.end), repeat.value)):
        if "term" in limit.lower() or "school" in limit.lower():
            return "School term and holiday dates are not known here. Give the last day instead, as in \u201cuntil 18 December\u201d."
        return f"\u201c{limit}\u201d would be lost. A repeat can end on a day, month, season or year, or after a count, and leave out months, dates or public holidays."
    if two := which_after_next(text.lower(), now.date()):
        return two
    left = _blanked(text.lower(), spans)
    days = [(s.start, s.end) for s in timed if s.kind != "time"]
    clocked = any(map(_has_clock, timed))
    return unread_clock(dotted_clocks(said.lower()) if said != text else text.lower(), left, days, clocked)


#: A clock with another place's zone after it, in capitals: "3pm EST", "10:00 UTC".
_ZONED_CLOCK = lazy_compile(
    r"\b(\d{1,2}(?:[:.]\d{2}\s?(?:[aApP]\.?[mM]\.?)?|\s?[aApP]\.?[mM]\.?))\s\(?"
    r"(UTC|GMT|BST|CES?T|EES?T|IST|JST|SGT|HKT|[ECMP][SD]T|AKS?T|HST|AE[SD]T|AC[SD]T|AWST|NZ[SD]T)\b"
)


def _other_zone(text: str, now: datetime) -> str:
    """What to ask of a clock on another place's time, else "": read as this clock it would ring hours out."""
    found = _ZONED_CLOCK.search(text)
    here = on_users_zone(now)
    own = {here.tzname()} | ({"UTC", "GMT"} if not here.utcoffset() else set())
    return f"{found[0].replace('(', '')} is another place's time. What time is that where you are?" if found and found[2] not in own else ""


def _what_to_ask(text: str, spans: list, repeat: Span | None, at: datetime | None, now: datetime) -> str:
    """The question a sentence's times leave open, or "" when they say one thing."""
    unkept = unkept_repeat(text) if repeat is None else None
    if unkept:
        return f"A reminder cannot repeat {text[slice(*unkept)].lower()}. Give one time and the days, like \u201cevery weekday at 9\u201d."
    if second := second_question(text) or _other_zone(text, now):
        return second
    timed = [s for s in spans if _is_time_words(s, text, spans) and s.kind != "alert"]
    if _two_days(text, timed, repeat):
        return _TWO_DAYS
    if _two_times(timed, repeat):
        return _TWO_TIMES
    return _gone(at, timed, now) if at is not None and repeat is None and at <= now else ""


def _gone(at: datetime, timed: list, now: datetime) -> str:
    """What to ask of a time that has passed."""
    if at.date() == now.date() and timed and not any(s.kind in ("time", "datetime") for s in timed):
        #: "today", or a month that ends today: the nine o'clock a day alone gives has gone, not the day.
        return f"What time on {at:%A} {day_said(at, now.date())}?"
    said = next((s.text for s in timed), "That time")
    return f"{said[:1].upper()}{said[1:]} has passed. When should it remind you?"


def asked(parsed: dict | None) -> dict | None:
    """A reading for a surface that saves in one step and has no chips to show a guess in: days named with no "every"
    ("on monday and tuesday") are asked, never a repeat for ever."""
    if parsed is None or not parsed.get("confirm"):
        return parsed
    kept = {k: v for k, v in parsed.items() if k not in ("confirm", "recurring", "clock_unsaid")}
    return {**kept, "due_at": None, "ask": f"{parsed['confirm']} Say \u201c{rule_words(parsed['recurring'])}\u201d, or give one day."}


def what_to_ask(text: str, now: datetime) -> str:
    """`_what_to_ask` for a sentence read elsewhere (`reminder_parser.parse_relative`)."""
    spans = [s for s in recognise(text, now=now, tense="future", bare_hours=True) if s.rank == 0]
    text, spans = _due_words(text, spans)
    return _what_to_ask(text, spans, _its_repeat(spans), None, now)


#: "wake me at 6", "wake me up tomorrow at 7:30": a reminder to wake up, before noon unless it says pm.
_WAKE = lazy_compile(r"^(?:please )?wake(?: me(?: up)?| up),? (?=(?:at|on|by|every|in|tomorrow|today|this|next|\d)\b|\d)(?P<when>.+)$", re.I)
#: "at 6" or "6:30" said with no am or pm, which in the context of waking means the morning. Twelve is noon, as anywhere else.
_BARE_HOUR = lazy_compile(r"\b(?:at (?:1[01]|[1-9])|(?:at )?(?:1[01]|0?[1-9]):[0-5]\d)(?=$|[ ,.!])(?! ?(?:[ap]\.?m|o'?clock))", re.I)


#: The sentence says it is not the morning: "wake me at 7:30 tonight".
_NOT_MORNING = lazy_compile(r"\b(?:tonight|afternoon|evening|night|noon|midnight|[ap]\.?m)\b", re.I)


def wake_me(text: str) -> str:
    """"wake me at 6" as the reminder it is; anything else as it stands."""
    said = _WAKE.match(" ".join(text.split()))
    if not said:
        return text
    when = said["when"]
    return f"remind me to wake up {when if _NOT_MORNING.search(when) else _BARE_HOUR.sub(lambda m: m[0] + 'am', when)}"


#: Between two reminders said in one sentence: "and", "and then", "and to", "and remind me to", "and again".
_AND_THEN = lazy_compile(r",?\s+(?:and|then|&)\s+(?:then\s+)?(?:also\s+)?(?:remind me\s+)?(?:(?P<again>again|once more)\s+)?(?:to\s+)?", re.I)


def _whole(parsed: dict | None) -> bool:
    """A half that is a reminder of its own: a time read, and nothing left to ask."""
    return parsed is not None and not parsed.get("ask") and not parsed.get("confirm")


def both_reminders(text: str, now: datetime, locale: str | None = None) -> list[dict]:
    """The two reminders of "call mum tomorrow and pay rent on friday" or "take the pills at 9 and again at 5", else [].

    Only where each half says its own time; a half with none ("buy bread and milk tomorrow") is one reminder."""
    text = window_start(text)
    cuts = list(_AND_THEN.finditer(text))
    if cuts and (parse_reminder_text(text, now, locale=locale) or {}).get("confirm"):
        return []  # "on monday and tuesday" is one list of days, asked as one
    for cut in cuts:
        halves = (text[: cut.start()], text[cut.end():])
        one, two = (parse_reminder_text(half, now, locale=locale) for half in halves)
        if not (_whole(one) and _whole(two)) or one["text"].lower() == halves[0].lower():
            continue
        if two["text"].lower() == halves[1].lower():
            if "recurring" in two and "recurring" not in one:
                return []  # "on the 1st and 15th monthly" is one repeat on two days, asked as one
            two["text"] = one["text"]  # "and again at 5": only its time was said
        return _on_one_day(one, two, *(_kinds_said(half, now) for half in halves))
    return []


def _on_one_day(one: dict, two: dict, first: set[str], second: set[str]) -> list[dict]:
    """The two, the second on the first's day when it says only a clock; [] when the first says no day and the second does."""
    if first == {"time"} and second != {"time"}:
        return []  # "at 9 and pay rent on friday": which day the first is on is not said
    if second == {"time"}:
        #: "... tomorrow at 9 and again at 5": the same day, and the same repeat.
        two["due_at"] = datetime.combine(one["due_at"].date(), two["due_at"].timetz())
        two.update({k: one[k] for k in ("recurring",) if k in one})
    return [one, two]


def two_said(both: list[dict], today: date) -> str:
    """Two reminders named with their times, for a surface that shows them before it saves."""
    days = (f"{one['due_at']:%A} {day_said(one['due_at'], today)}" for one in both)
    first, second = (
        f"\u201c{one['text']}\u201d on {day} at {one['due_at']:%H:%M}" + (f", then {rule_words(one['recurring'])}" if one.get("recurring") else "")
        for one, day in zip(both, days, strict=True)
    )
    return f"That is two reminders: {first}, and {second}."


def _kinds_said(text: str, now: datetime) -> set[str]:
    return {s.kind for s in recognise(text, now=now, tense="future", bare_hours=True) if s.rank == 0 and s.kind in _TIME_KINDS and s.kind != "alert"}


def _trim_dangling(rest: str) -> str:
    """The words a cut time left stranded. A dangling "on" or "at", dropped by
    word rather than by a `\\s+...$` pattern, which backtracks on a long run
    of spaces; and the "to" that "remind me at midnight to lock up" has left
    in front ("To lock up") once the "at" is gone, which `strip_lead` could
    not see through it."""
    words = rest.split(" ")
    stranded = {"on", "at", "by", "for", "every", "each"} - ({"on"} if _PARTICLE_VERB.search(rest) else set())
    while words and words[-1].lower() in stranded:
        words.pop()
    lead = 0
    while lead < len(words) and words[lead].lower() in {"on", "at", "by"}:
        lead += 1
    if lead and words[lead:lead + 2][:1] == ["to"] and len(words) > lead + 1:
        lead += 1
    return " ".join(words[lead:]).strip(" ,.;:-")


#: What may follow a holiday word and still be its time ("christmas eve", "christmas at 5", "christmas and new year").
_TIME_CONTINUES = frozenset({"day", "eve", "morning", "evening", "night", "afternoon", "at", "on", "by", "before", "after", "and", "or", "next", "this", "every", "each", "early", "late", "tomorrow", "today", "tonight", "in", "from", "until", "till", "to"})


#: A holiday word at the start of a span: every one the windows date (L-timeline-17), not only Christmas and New Year.
_HOLIDAY = lazy_compile(r"(?:" + HOLIDAY_NAMES + ")")


def _names_a_topic(before: str, after: str) -> bool:
    """"about christmas plans": a holiday word, after "about" and before a plain noun, names what the task is about, not when."""
    nxt = re.match(r"\s*([a-z]+)", after.lower())
    return before.endswith(("about ", "re ")) and bool(nxt) and nxt.group(1) not in _TIME_CONTINUES


#: Words before a holiday that make it the time ("on Easter", "for Diwali"), not the kind of thing.
_TIME_LEADS = frozenset({"on", "at", "for", "by", "until", "till", "before", "after", "over", "around", "from", "to", "since", "this", "next", "last"})


def _names_a_kind(before: str, after: str) -> bool:
    """"buy easter eggs", "buy christmas tree": a holiday right before a plain noun, and after no time word, is the
    kind of thing and stays in the text (it was "Buy eggs"); the day is still read from it."""
    nxt = re.match(r" ([a-z]+)", after.lower())
    last = before.split()[-1:] or [""]
    return bool(nxt) and nxt.group(1) not in _TIME_CONTINUES and last[0] not in _TIME_LEADS


def _only_topics(text: str, spans: list) -> bool:
    """Every time the sentence holds is a holiday word naming the task's topic ("call mum about christmas plans"): no time is said."""
    timed = [s for s in spans if s.kind in _TIME_KINDS and s.kind != "alert"]
    return bool(timed) and all(_HOLIDAY.match(s.text.lower()) and _names_a_topic(text[:s.start].lower(), text[s.end:]) for s in timed)


def _is_time_words(found: Span, text: str, spans: list | tuple = ()) -> bool:
    """Whether a span's words are the reminder's time and so come out of its
    text. A holiday after "the" is the thing to do ("see the new year"), not
    the time, which is still read from it; so is one after "about" or "for"
    when another span already gives the time ("call mum on sunday about
    christmas plans", G10)."""
    if found.kind == "duration":
        return found.text.lower().startswith("in ")
    holiday = _HOLIDAY.match(found.text.lower())
    before = text[:found.start].lower()
    timed_elsewhere = any(o is not found and o.kind in _TIME_KINDS and o.kind != "alert" for o in spans)
    thing = holiday and (before.endswith("the ") or timed_elsewhere and before.endswith(("about ", "for ", "re ")) or _names_a_topic(before, text[found.end:]) or _names_a_kind(before, text[found.end:]))
    return found.kind in _TIME_KINDS and not thing


_ENDS_A_MONTH = lazy_compile(r"\bmonth(?:['\u2019]s)?[ -]end\b|\beom\b|\bend of (?:the |each |every )?month\b", re.I)


def _last_of_the_month(rule: str, spans: list) -> str:
    """"At month end every month" means each month's last day; plain monthly from a 31st drifts to the 30th or 28th."""
    ends = rule == "monthly" and any(s.kind == "date" and _ENDS_A_MONTH.search(s.text) for s in spans)
    return "FREQ=MONTHLY;BYMONTHDAY=31" if ends else rule


def _repeat_and_alert(parsed: dict, repeat: Span | None, spans: list) -> None:
    """A reminder's stored repeat and its early alert, when the words say them; `clock_unsaid` when they give a day alone."""
    if repeat is None and spans and not any(s.kind in ("time", "datetime") for s in spans):
        parsed["clock_unsaid"] = True  # the time is the default, and said as that
    if repeat is not None and stored_repeat(repeat.value):
        parsed["recurring"] = stored_repeat(repeat.value)
        parsed["recurring"] = _last_of_the_month(parsed["recurring"], spans)
        if "BYDAY" in repeat.value and not says_repeat(repeat.text):
            parsed["confirm"] = weekly_question(repeat.value)
    alert = next((s for s in spans if s.kind == "alert"), None)
    if alert is not None:
        parsed["alert_minutes"] = alert.value


# --- a bare event: "lunch with my friend at noon today" ---------------------
#: What, its clock time and its day, with no verb ahead: the shape a reminder is offered for
#: (`composer_calendar.restate`). The date words are read here, in the one reader.
_BARE_EVENT = lazy_compile(
    r"^(?P<what>[a-z][a-z' ]{3,50}?)\s+(?:at|around)\s+(?P<at>noon|midnight|\d{1,2}(?::\d\d)?\s?(?:am|pm)?)\s+(?P<day>today|tomorrow|tonight)$",
    re.IGNORECASE,
)


def bare_event(sentence: str) -> tuple[str, str, str] | None:
    """(what, clock time, day) of a verbless event with a time and a day, else None."""
    found = _BARE_EVENT.match(sentence)
    return (found.group("what"), found.group("at"), found.group("day")) if found else None


#: A verb set for later ("gets fixed on the 10th", "will be sent next week") is not the doing (L-chat-323).
_SCHEDULED = lazy_compile(r"\b(?:gets?|will(?: be)?|'ll(?: be)?|going to(?: be)?)\s+\w+\b[^.]*\b(?:on|by|next|tomorrow|before|after|this)\b", re.I)


def scheduled_for_later(sentence: str) -> bool:
    return bool(_SCHEDULED.search(sentence))


#: A time said with a clock, a part of the day or a length of hours or minutes; anything else is a day.
_CLOCKED = lazy_compile(r"\d\s*(?:am|pm|a\.m\.|p\.m\.)|\d:\d\d|\bat\s+\d|\b(?:noon|midday|midnight|morning|afternoon|evening|tonight|night|now|o'?clock|hours?|hrs?|minutes?|mins?)\b", re.IGNORECASE)


def clock_only(said: str, now: datetime) -> bool:
    """Whether `said` gives a time of day and no day ("10am", "half past four")."""
    return _kinds_said(said, now) == {"time"} and not re.search(r"\b(?:to|this)(?:night|day| \w+)\b", said, re.I)


def day_only(said: str) -> bool:
    return not _CLOCKED.search(said)


#: Names other modules read through this one (a re-export is not an unused import).
__all__ = ["past_end"]


#: Asked of the app: aimed at "me", acting on the app's own notes and reminders, or a piece for it to draw up.
ASKS_APP = re.compile(
    r"^(?:\w+ )?me\b|\bremind(?:ing)? me\b"
    r"|^(?:show|find|search|open|list|summari[sz]e|sort|tidy|read|download|export|delete|remove|cancel|move|change|snooze|set|stop)\b"
    r"[^,.]*\b(?:my|the|(?:today|tomorrow|yesterday|\w+day)'s) (?:[\w-]+ )?(?:notes?|reminders?)\b"
    r"|^(?:draft|write|plan|make) (?:a |an |my |the )?(?:plan|list|summary|outline|poem|story|day|week|month)\b",
    re.IGNORECASE,
)
