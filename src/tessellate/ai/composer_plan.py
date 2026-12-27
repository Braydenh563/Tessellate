"""Deadlines and planning with no model: "what's due this week", "plan my
week", "how long until the exam" (INBOX 1351).

The week is read from three places and nothing is guessed: the person's
reminders (unfinished, not binned), the dates their notes give in a sentence
("Exam on 12 November.", read against the day the note was written, so
"tomorrow" in an old note is not today's tomorrow), and the open checklist
items in their notes. Every line of an answer is a reminder's text, a note's
own sentence, or a count and a weekday worked out here (the composer's rule).

`answer(ctx)` returns a `Reply` or None; None leaves the question to the
older readers (a "what's due in CC?" with a subject is the note search's).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from tessellate.core import task_line
from tessellate.entry import task_lines
from tessellate.ai import clock_words, composer_done, composer_event_verdict, composer_frame, composer_plan_kinds as plan_kinds, question_noise, realise, recognise, study
from tessellate.ai import act_registry, open_work, recognise_questions, recognise_windows
from tessellate.ai import when as when_words
from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_day_part as day_part
from tessellate.ai import composer_due_lines as due_lines
from tessellate.ai import composer_casing
from tessellate.ai import composer_meeting_days as meeting_days
from tessellate.ai import composer_event_fit as event_fit
from tessellate.ai import composer_plan_tense as tense
from tessellate.ai import due_summary, note_rank, reminder_parser
from tessellate.ai.composer_ask import rephrase
from tessellate.ai.composer_study import Ctx, Reply, pick
from tessellate.core import request_words, text_memo
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_SENTENCE = lazy_compile(SENTENCE_END + r"\s+(?=[A-Z0-9*\"“(\[])")
_DONE = lazy_compile(task_line.head(task_line.DONE))
#: Only these verbs of a sentence make it a thing to do or attend; "Went to
#: Lisbon on 3 June" in an old note never lands in a future window anyway.
MAX_ITEMS = 14

_DUE = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what(?:'s|’s| is| are| do i have| have i got| have i)?|which|any|anything|show me|show|list|tell me|give me|do i have|have i got|i need to know|check)?\W*"
    rf"(?:\w+\W+){{0,6}}?(?:due|deadlines?|coming up|upcoming|on my plate|happening|scheduled|ahead|on the calendar|on the horizon|to hand in|to submit|to do)\b|^{request_words.PLAN_LEAD}what(?:'s|’s|s| is| comes)? (?:up )?next\W*$", re.I)
#: "what's on", "am I busy": only a question when a time window is also named (`window`).
_BUSY = lazy_compile(rf"^{request_words.PLAN_LEAD}(?:what(?:'s|’s| is)|what do i have|what have i got|anything|am i busy|how busy am i|how busy is|what does|what (?:else )?(?:happens|will happen|is going to happen)|what am i (?:doing|up to)|what are we (?:doing|up to)|(?:do|have) (?:i|we) (?:have|got) (?:anything|something)|is there (?:anything|something))\b", re.I)
#: "what is overdue", "anything overdue", "show me overdue reminders": the
#: overdue reminders alone, never every reminder. Each optional part opens with
#: its own word, so the match is linear.
_OVERDUE = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what(?:'s|’s| is| are)?|which|anything|any|show me|show|list|tell me|give me|do i have|have i got|is there anything|is anything)?"
    r"(?: what(?:'s|’s| is| are)?)?(?: (?:the|my|any|all|every))*(?: (?:reminders?|tasks?|items?|things?))?(?: (?:that|which))?(?: (?:is|are))?(?: now)? ?(?:overdue|past due)"
    r"(?: (?:reminders?|tasks?|items?|things?))?(?: for me)?\W*$", re.I)
#: "what have I got on", "what's on": the agenda with no day named (R9-8).
_BARE_ON = lazy_compile(rf"^{request_words.PLAN_LEAD}what(?:'s|’s| is)? (?:(?:do )?i (?:have|got)|have i got|am i doing) on\W*$|^{request_words.PLAN_LEAD}what(?:'s|’s) on\W*$", re.I)
#: What the dated list can be narrowed to: "any birthdays coming up" (R9-8).
_KINDS = {"birthday": "birthday", "appointment": "appointment", "meeting": "meeting", "event": "event", "booking": "booking", "trip": "trip", "holiday": "holiday"}
_PLAN = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:help me |can you |could you |let'?s |lets )?(?:plan|organi[sz]e|schedule|map out|sort out|prioriti[sz]e|structure|arrange|lay out)\s+(?:out\s+)?(?P<t>.*)$|"
    rf"^{request_words.PLAN_LEAD}what should i (?:do|work on|focus on|tackle|start with)(?P<s>.*)$|"
    #: "what is most important right now", "what's urgent", "what matters most" (L155): the day's plan.
    rf"^{request_words.PLAN_LEAD}what(?:'s|’s| is| are)? (?:(?:the|my) )?(?P<imp>(?:most |more )?(?:important|urgent|pressing)(?: (?:thing|things|task|tasks|item|items|job|jobs))?(?: to do)?|(?:top |main |biggest )?priorit(?:y|ies)|matters? most)(?: (?:{recognise.now_scope()}))?\W*$|"
    rf"^{request_words.PLAN_LEAD}what(?:'s|’s| is)? my (?P<imp2>most (?:important|urgent|pressing) (?:thing|task|item|job))(?: to do)?(?: (?:{recognise.now_scope(short=True)}))?\W*$|"
    #: "spread these over the week", "how should I spread my tasks this week" (audit 1030 Z57).
    rf"^{request_words.PLAN_LEAD}(?:how (?:should|do|can|could) i |help me |can you )?spread (?:out )?(?P<sp>.*)$|"
    rf"^{request_words.PLAN_LEAD}(?:what does|how does) (?P<w>my (?:week|day|schedule|weekend|month))(?: look| looks)?(?: like)?.*$|"
    rf"^{request_words.PLAN_LEAD}(?:my |the )?(?P<a>week ahead|day ahead|agenda|schedule)(?: for (?P<af>.+))?$|"
    rf"^{request_words.PLAN_LEAD}(?:give me |show me )?(?:an? )?(?:agenda|schedule|plan|timetable) for (?P<g>.+)$|"
    #: "make a study plan": no model writes it, so the notes' own dated items are laid out (F13 g).
    rf"^{request_words.PLAN_LEAD}(?:(?:can|could) you )?(?:make|create|build|write|draft|put together|give|get)(?: me)? (?:an? |my )?(?:study|revision|exam) (?:plan|schedule|timetable)(?P<st>.*)$", re.I)
#: "organise everything about the harbor", "sort out my boiler stuff": a topic to file or read, not a week to plan (L-chat-32).
_TOPIC = lazy_compile(r"\b(?:everything|all (?:my |the )?(?:notes?|things?|stuff)|anything) (?:about|on|to do with|regarding|related to)\b|\b(?:notes?|stuff|things) (?:about|on|to do with|regarding|related to)\b|^(?:my |the )?\w+ (?:stuff|things)$", re.I)


def _topic_target(plan: re.Match | None) -> bool:
    """True when the verb form of `_PLAN` was given a topic and no time to plan it in, or one thing of the person's own
    ("plan my running for next week"), which its notes answer and a list of the week's reminders does not."""
    target = (plan.group("t") if plan else None) or ""
    return bool(target) and (_names_own_thing(target) or bool(_TOPIC.search(target)) and not recognise.names_a_time(target))


#: What "my ..." names that is the days themselves or what they hold, so the days are the answer.
_PLANNED_STEMS = frozenset(study.stem(w) for w in (
    "task tasks todo todos job jobs chore chores thing things stuff item items list reminder reminders work working life time date dates diary "
    "planner note notes study studying revision exam exams test tests assignment assignments homework load workload hour hours evening morning "
    "afternoon night year term please monday tuesday wednesday thursday friday saturday sunday january february march april june july august "
    "september october november december jan feb mar apr jun jul aug sep sept oct nov dec mon tue tues wed thu thur thurs fri sat sun".split()))
_OWN_THING = lazy_compile(
    rf"^my (?P<x>[a-z][a-z' -]*?)(?: (?:for|over|on|in|this|next|during|around|across|by|before|until|{recognise_windows.AHEAD_DAY_WORDS}|today)\b.*)?\W*$", re.I)


def _names_own_thing(target: str) -> bool:
    """"my running for next week" names a thing; "my week", "my Thursday" and "my tasks this week" name the days."""
    own = _OWN_THING.match(target)
    stems = _stems(own["x"]) if own else set()
    return bool(stems) and not stems & (_FILLER_STEMS | _KIND_STEMS | _PLANNED_STEMS)


_UNTIL = lazy_compile(
    r"^(?:so |and |hey |ok |okay )*(?:how (?:long|many days|many weeks|many months|much time|far)(?: is it| is there| do i have| have i got| have we got| left)?(?: until| till| to go until| to go till| to| before| left until| left till)"
    r"|(?:days|weeks|months) (?:until|till|to go until|to|before|left until)|countdown (?:to|until|for)|time (?:until|till|left until|left before)|how soon is|how close is)\s+(?:my |the |our |this )?(?P<t>.+?)\W*$", re.I)

_LEFT = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what(?:'s| is| do i have| have i got| have i| else)?\s+(?:still\s+)?(?:left|outstanding|open|unfinished|incomplete|remaining|pending|undone)(?:\s+to\s+do)?"
    r"|what(?:'s| is)?\s+(?:left\s+)?(?:on\s+)?(?:my\s+)?(?:to-?do|todo)(?:\s+list)?"
    #: "what's left to do" (INBOX 1357, class I: it listed the newest notes).
    r"|what(?:'s| is)?\s+(?:still|left)\s+to\s+do"
    r"|what\s+(?:do|should)\s+i\s+(?:still\s+)?(?:have|need)\s+to\s+(?:do|finish|get done|tick off)"
    r"|(?:show|list|give)\s+(?:me\s+)?(?:all\s+)?(?:my\s+)?(?:open|unfinished|outstanding|remaining|unticked)\s+(?:tasks|items|to-?dos|checklists?|checklist items)"
    #: "what tasks do I have", "what needs doing", "my tasks" (R9-8).
    r"|what\s+(?:tasks?|to-?dos?|chores|jobs)\s+(?:do i have|have i got|are there|are open|are left)(?:\s+(?:open|left|outstanding|to do))?"
    r"|which\s+(?:of\s+)?(?:my\s+)?(?:tasks|to-?dos|items|chores)\s+(?:are|is)\s+(?:still\s+)?(?:open|left|outstanding|unfinished|undone)"
    r"|what\s+needs\s+(?:doing|to be done|done)|(?:show|list)\s+(?:me\s+)?my\s+(?:tasks|to-?dos)|my\s+(?:tasks|to-?dos)"
    r"|what(?:'s| is| are)\s+(?:all\s+)?(?:of\s+)?(?:my|the)\s+(?:open\s+|current\s+)?(?:tasks|to-?dos))\W*$", re.I)  # L-chat-2227
_WHEN_IS = lazy_compile(rf"^{request_words.PLAN_LEAD}when(?:'s|’s| is| are| was)\s+(?:my |the |our |this |that )?(?P<t>.+?)\W*$", re.I)
#: The other ways to ask when a thing is: "what date is my exam", "when do I
#: have my exam", "what day is the lab".
_WHEN_IS_ALT = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what (?:date|day|time)(?:'s| is| are| was)(?: it)?(?: for)?|when (?:do|did|will|shall) (?:i|we) (?:have|sit|take|do)|when am i (?:sitting|having|taking|doing))"
    r"\s+(?:my |the |our |this |that )?(?P<t>.+?)\W*$", re.I)
#: "What's my next exam", "exam date", "my exam day": the same ask as "when
#: is my exam" (composer5); a reminder must name the subject, else the notes'
#: reader answers.
#: "when do the bins go out", "when should I call the plumber": the reminder names the thing; a reminder-only ask (audit 2 G3, audit 1222 b1).
_WHEN_DO = lazy_compile(rf"^{request_words.PLAN_LEAD}(?:when|what (?:time|day|date)) (?:do|does|will|shall|should|must|am|are) (?:the |my |our |i |we )(?:(?:need|have|meant|supposed|going) to )?(?P<t>.+?)\W*$", re.I)
_WHEN_IS_NEXT = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what(?:'s|’s| is| are) (?:my |the |our )?next\s+(?P<t>.+?)"
    r"|(?:my |the |our )?(?P<t2>\S.*?) (?:date|day|deadline|time))\W*$", re.I)
#: "the next 7 days", "next two weeks", "the coming month", "the rest of this
#: week": a span in units. Every part is a fixed word, so the match is linear.
_UNIT_N = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "few": 3, "couple of": 2}
_SPAN_WORDS = lazy_compile(
    r"\b(?P<the>the )?(?P<lead>next|coming|following|upcoming) (?:(?P<n>\d{1,2}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|twelve|few|couple of) )?(?P<unit>day|week|month)s?\b"
    r"|\b(?:the )?rest of (?:the|this) week\b", re.I)
#: "before December", "by 15 November", "until Friday": the word and what follows.
_BOUND = lazy_compile(r"\b(before|by|until|till)\b", re.I)
_FILLER_STEMS = frozenset(study.stem(w) for w in (
    "what whats is are do have got any anything due deadlines deadline coming up upcoming on my plate the this next week today tomorrow "
    "tonight weekend month happening scheduled ahead for me tell show list give need know check calendar horizon hand submit plan "
    "organise organize schedule agenda busy look like day rest days few couple month by in a an of to am we doing soon important urgent planned".split()))


#: Words that carry no thing in "when do the bins go out" (audit 2 G3).
_LIGHT_STEMS = frozenset(study.stem(w) for w in "go goes going out happen happens happening".split())


@dataclass
class Event:
    day: date
    text: str
    kind: str  # reminder | note | goal | habit
    note_id: int | None = None
    title: str = ""
    at: str = ""
    priority: str = ""
    minute: int = day_part.UNTIMED  #: of the day, for the order and "tomorrow morning"
    #: The note's one name for display (`composer_frame.name_of`): the link's words. `title` stays the
    #: note's first line, which the matching below compares.
    shown: str = ""
    rid: int | None = None  # a reminder's id and due time, for Done and Snooze (L-chat-2239)
    when: datetime | None = None
    noun: str = "reminder"  # or "event" (L-general-4720)

    def line(self, overdue: bool = False) -> str:
        tail = ""
        if self.noun == meeting_days.NOUN and self._is_title():  # its row or its own reminder's: one name, the link
            return f"- [{task_lines.without_marks(self.text)}](#/notes/{self.note_id}) ({', '.join(filter(None, (self.noun, self._when(overdue))))})"
        if self.kind == "reminder":
            when = self._when(overdue)
            note = f", [{self.shown or self.title}](#/notes/{self.note_id})" if self.note_id is not None and self.title else ""
            tail = f" ({self.noun}{', ' + when if when else ''}{', high priority' if self.priority == 'high' else ''}{note})"
        elif self.kind == "goal":
            tail = f" (goal, was due {_short(self.day)})" if overdue else " (goal)"
        elif self.note_id is not None and self.title:
            if self._is_title():
                #: The row is the note's own first line, so the link wraps all of it; a second, shortened name beside it would say it twice.
                return f"- [{task_lines.without_marks(self.text)}](#/notes/{self.note_id})"
            tail = f" ([{self.shown or self.title}](#/notes/{self.note_id}))"
        return f"- {task_lines.without_marks(self.text)}{tail}"

    def _when(self, overdue: bool) -> str:
        return f"was {'due ' if self.noun == 'reminder' else ''}{_short(self.day)}, {self.at}" if overdue else self.at

    def _is_title(self) -> bool:
        """The line is the note's own title (or the words a title-less note is
        named by), so it is the link, said once (audit 1030 Z43)."""
        text, title = self.text.strip().rstrip("."), self.title.strip().rstrip(".")
        cut = title.endswith("…")
        return text.lower() == title.lower() or (cut and text.lower().startswith(title.rstrip("…").strip().lower()))


def _name(day: date, today: date) -> str:
    if day == today:
        return f"Today, {_long(day)}"
    if day == today + timedelta(days=1):
        return f"Tomorrow, {_long(day)}"
    return _long(day)


def _long(day: date) -> str:
    return realise.say_day(day)


def _short(day: date) -> str:
    return realise.say_day(day, short=True)


def _unit_span(low: str, today: date) -> tuple[date, date, str] | None:
    found = _SPAN_WORDS.search(low)
    if not found:
        return None
    if found.group("unit") is None:
        return today, recognise_windows.week_bounds(today)[1], "the rest of this week"
    raw = found.group("n")
    if raw is None and not (found.group("the") or found.group("lead").lower() != "next"):
        return None  # a bare "next week" is the calendar's (when_words)
    n = int(raw) if raw and raw.isdigit() else _UNIT_N.get(raw or "a", 1)
    unit = found.group("unit").lower()
    end = tense.add_months(today, n) - timedelta(days=1) if unit == "month" else today + timedelta(days=n * (7 if unit == "week" else 1) - 1)
    return today, end, f"the next {n} {unit}{'s' if n != 1 else ''}"


def _bounded(low: str, today: date) -> tuple[date, date, str] | None:
    """"Before December" ends the day before it starts; "by 15 November" and
    "until Friday" end on that day. A bound that names no day ("before the
    exam") is no window."""
    #: "2 days before Christmas" is that day, not everything up to Christmas (L-chat-7410).
    counted = recognise_windows.counted_from(low)
    for found in [b for b in _BOUND.finditer(low) if not any(a <= b.start() < z for a, z in counted)][:3]:
        rest = re.sub(r"^(?:the |end of |the end of )+", "", low[found.end():].lstrip()[:40])
        words = re.findall(r"[a-z0-9]+", rest)[:3]
        said = next((" ".join(words[:k]) for k in (3, 2, 1) if words[:k] and when_words.span(" ".join(words[:k]), today, "future")), "")
        span = when_words.span(said, today, "future") if said else None
        if not span:
            continue
        before = found.group(1).lower() == "before"
        last = span[0] - timedelta(days=1) if before else span[1]
        if last >= today:
            return today, last, f"{found.group(1).lower()} {said}"
    return None


_COMING_UP = re.compile(r"\bcoming\s+up\b|\bon\s+the\s+horizon\b", re.I)


#: How a weekend "this week" is said: the coming seven days, not the calendar week (C50, L-chat-484).
NEXT_SEVEN = "the next seven days"


def window(question: str, today: date) -> tuple[date, date, str] | None:
    """(first day, last day, how it was said) for the time a question names: the
    one reader every date shape uses. A window ahead is cut at today (the past
    part of a week is not "coming up"); a day gone, read as a lookback, ends
    before today."""
    low = (question or "").lower()[:300]
    span = _unit_span(low, today) or _bounded(low, today)
    if span:
        return span
    #: A bare "what is coming up" names no day: the next seven.
    if _COMING_UP.search(low) and not when_words.find(low):
        return today, today + timedelta(days=6), "coming up"
    for _s, _e, phrase in when_words.find(low):
        #: "anything about Christmas" is a topic to search, not a day to list.
        found = None if recognise.a_topic_phrase(low, phrase, holiday=False) else tense.dated_phrase(phrase, low, today)
        if not found:
            continue
        if found[1] < today:
            if any(c.isdigit() for c in phrase):
                return found[0], found[1], phrase
            continue
        start = max(found[0], today)
        # On a Saturday or Sunday "this week" cut at today is a day or
        # two; a student asking on Sunday night means the next seven
        # (dogfood 2026-10-25 round 2, item 4).
        if phrase == "this week" and (found[1] - start).days <= 1:
            #: The coming seven days, not the next calendar week: a weekend ask is the days ahead (C50),
            #: said as such, so "this week" in an answer is only ever Monday to Sunday (L-chat-484).
            return start, start + timedelta(days=6), NEXT_SEVEN
        return start, found[1], phrase
    return None


def _named_day_gone(text: str, today: date) -> bool:
    """A day gone, named by its day and month ("14 November")."""
    win = window(text, today)
    return win is not None and win[0] == win[1] < today and bool(tense.MONTH_NAMED.search(win[2]))


def lookback(question: str, today: date) -> bool:
    """Whether the question asks what a day gone held ("what is on 14
    August"): the activity recap answers it (by the day each note was made)."""
    return (win := window(question, today)) is not None and win[1] < today


def on_a_day_ahead(question: str, today: date) -> bool:
    """Whether the question names one day that has not gone: the person's calendar, never the world's (audit 1222 c1)."""
    return (win := window(question, today)) is not None and today <= win[0] == win[1]


# --- events -----------------------------------------------------------------------------

def _times_of(r: dict, src: dict | None, start: date, end: date, now: datetime) -> list[Event]:
    """One reminder's lines: a repeat has one for each day it falls on, and only its stored time takes Done and Snooze."""
    title, shown = (study.title_of(str(src.get("content") or "")), composer_frame.name_of(src)) if src else ("", "")
    words, priority = str(r.get("text") or "").strip(), str(r.get("priority") or "")
    return [
        Event(at.date(), words, "reminder", r.get("entry_id"), title, said, priority, shown=shown, rid=r.get("id") if own else None, when=r["due_at"], minute=at.hour * 60 + at.minute, noun=due_summary.noun(r))
        for at, said, own in due_summary.times(r, start, end, now)
    ]


def _reminder_events(ctx: Ctx, start: date, end: date) -> tuple[list[Event], list[Event]]:
    coming: list[Event] = []
    overdue: list[Event] = []
    seen: set[tuple[str, datetime]] = set()
    for r in ctx.reminders:
        due = r.get("due_at")
        if not isinstance(due, datetime) or r.get("done"):
            continue
        #: The same words at the same minute are one line (audit 1028 E29).
        key = (" ".join(str(r.get("text") or "").split()).casefold(), due.replace(second=0, microsecond=0, tzinfo=None))
        if key in seen:
            continue
        seen.add(key)
        src = next((n for n in ctx.notes if n.get("id") == r.get("entry_id")), None)  #: its note is its link and citation (owner 2026-12-21)
        for ev in _times_of(r, src, start, end, ctx.now):
            (overdue if ev.day < ctx.now.date() else coming if start <= ev.day <= end else []).append(ev)
    return sorted(coming, key=lambda e: (e.day, e.minute)), overdue


def _anchor(note: dict, now: datetime) -> datetime:
    made = note.get("created_at")
    if isinstance(made, datetime):
        return made.replace(tzinfo=None) if made.tzinfo else made
    return now


def _plain(sentence: str) -> str:
    return study.clean(re.sub(r"^\s*(?:[-*+]|\d{1,2}[.)])\s+(?:\[[ xX]\]\s*)?", "", sentence)).strip()


def _sentence_day(sentence: str, anchor: datetime) -> date | None:
    """The day a sentence names, read against the day its note was written:
    its first date, whichever window is asked about."""
    spans = [x for x in recognise.recognise(sentence, now=anchor, tense="future") if not x.rank and x.kind in ("date", "datetime")]
    for i, span in enumerate(spans):
        after = spans[i + 1] if i + 1 < len(spans) else None
        if after is not None and _WEEKDAY_ONLY.match(span.text) and 0 <= after.start - span.end <= 2:
            #: "Friday 6 November" is 6 November, never this Friday (Z26).
            span = after
        value = span.value
        return value.date() if isinstance(value, datetime) else value if isinstance(value, date) else None
    return None


_WEEKDAY_ONLY = lazy_compile(r"^(?:on |this |next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day$", re.I)


#: Where a line written without full stops runs one thing into the next:
#: "landlord called back, plumber is coming thursday between 8 and 10".
_CLAUSE_SPLIT = lazy_compile(r"(,\s+|\s+and\s+|" + SENTENCE_END + r"\s+(?=[a-z]))")
#: A clause with a verb of its own is a thing that can be dated apart from
#: its neighbours; "Tuesday" or "3pm" after a comma, or the 10 of "between 8
#: and 10", is a detail of the last one.
_HAS_VERB = lazy_compile(r"\b(?:is|are|was|were|will|has|have|had|am|be|need|needs|needed|want|wants|must|should|got|get|gets|due|booked)\b|\b[a-z]{3,}(?:ed|ing)\b", re.I)
#: A feeling ("feeling pretty tired today") says how the writer is, not what is to be done, even when "today" dates it.
_MOOD = lazy_compile(r"^\W*(?:i(?:'|’)?m |i am |im )?(?:feeling|feel|felt|so|really|very|pretty)\b", re.I)


def _clauses(sentence: str) -> list[str]:
    """A sentence in the clauses that each have a verb; one with no such split stays whole."""
    parts = _CLAUSE_SPLIT.split(sentence)
    clauses: list[str] = []
    for text, joint in zip(parts[0::2], [*parts[1::2], ""]):
        if clauses and not _HAS_VERB.search(text):
            clauses[-1] += text + joint
        elif text.strip():
            clauses.append(text + joint)
        elif clauses:
            clauses[-1] += joint
    clauses = [c.strip().rstrip(",") for c in clauses]
    return clauses if len(clauses) > 1 else [sentence]


def _dated_lines(content: str):  # noqa: ANN202
    for line in content.splitlines():
        if line.strip() and not _DONE.match(line) and recognise_questions.dated_sentence(line) and not line.lstrip().startswith(("```", ">")):
            for sentence in _SENTENCE.split(line):
                if recognise_questions.dated_sentence(sentence):
                    yield from (c for c in _clauses(sentence) if recognise_questions.dated_sentence(c) and not _MOOD.match(c))


#: Reading a note's dates costs the recogniser; the same note is asked about
#: again by every plan, due and countdown turn. Keyed by the note's id, a hash
#: of its text and the day it was written, so an edit is a new key. Holds the
#: days of every dated sentence, whatever window is asked about later.
_DAYS_CACHE = text_memo.Rows(1200)


def _not_due(sentence: str, title: str) -> bool:
    """A day gone ("Wednesday bench 60kg." in a gym log, E20) or a habit ("Gym on Monday, Wednesday and Friday",
    bt-compcomp-1109 item 8): neither is a day that falls due. A one-off plan's "Friday: hand in the essay." is its
    arranged day, not the "Monday: push" habit (L-chat-321) it looks like."""
    if recognise_questions.logged_day(sentence, title):
        return True
    return recognise.recurring_schedule(sentence) and not (_ONE_OFF_PLAN.search(title or "") and _DAY_LINE.match(sentence))


_ONE_OFF_PLAN = lazy_compile(r"\b(?:plan|plans|agenda|to-?do|itinerary)\b", re.I)
_DAY_LINE = lazy_compile(r"\s*(?:[-*]\s*)?(?:mon|tues|wednes|thurs|fri|satur|sun)day\s*:", re.I)


def _sentence_case(text: str) -> str:
    """A clause lifted out of a line written in lower case: a capital to open it and on its weekdays."""
    text = re.sub(r"\b(mon|tues|wednes|thurs|fri|satur|sun)day\b", lambda m: m.group(0).capitalize(), text)
    return realise.opening(text)


def _note_days(note: dict, now: datetime) -> tuple[tuple[date, str], ...]:
    content = str(note.get("content") or "")
    anchor = _anchor(note, now)
    key = (note.get("id"), hash(content), anchor)
    hit = _DAYS_CACHE.get(key)
    if hit is not None:
        return hit
    found: list[tuple[date, str]] = []
    title = study.title_of(content)
    for sentence in _dated_lines(meeting_days.body(content)):
        if _not_due(sentence, title):
            continue
        if recognise_questions.told_as_past(sentence) and not re.search(r"\d{4}", sentence):
            #: "Slept badly on Tuesday." happened; its day is never ahead (Z26).
            continue
        day = _sentence_day(sentence, anchor)
        text = _plain(sentence.lstrip("# ") if sentence.strip().startswith("#") else sentence)
        #: "He is coming Wednesday" in the note titled "Plumber" is "Plumber is coming Wednesday" (R9-6).
        text = due_lines.with_subject(text, title)
        if day is not None and 3 <= len(text) <= 160:
            found.append((day, _sentence_case(text)))
    return _DAYS_CACHE.put(key, tuple(found))


def _note_events_of(note: dict, now: datetime, start: date, end: date) -> list[Event]:
    content = str(note.get("content") or "")
    title = study.title_of(content)
    shown = composer_frame.name_of(note)
    held = meeting_days.row(content)
    own = [Event(held[0], held[1], "note", note.get("id"), title, held[2], minute=held[3], shown=shown, noun=meeting_days.NOUN)] if held else []
    said = [Event(day, text, "note", note.get("id"), title, shown=shown) for day, text in _note_days(note, now)]
    gone = note.get("gone_days", {})
    return [kept for e in own + said if start <= e.day <= end and (kept := _still_on(e, gone.get(e.day), e in own))]


def _still_on(event: Event, gone, meeting: bool) -> Event | None:
    """The event less what moved off its day; a meeting note is one thing, gone when it is what moved."""
    if not gone:
        return event
    if meeting:
        return None if gone.takes(f"{event.title} {event.text}") else event
    left = gone.still(event.text)
    return None if left is None else event if left == event.text else replace(event, text=_sentence_case(left))


def note_events(ctx: Ctx, start: date, end: date) -> list[Event]:
    """The dated sentences of the notes that fall in [start, end]."""
    out: list[Event] = []
    for note in ctx.notes[:400]:
        if recognise_questions.dated_sentence(str(note.get("content") or "")):
            out += _note_events_of(note, ctx.now, start, end)
    return out


def _stems(text: str) -> set[str]:
    return set(study.content_stems(text))


def open_goal_days(goals: list[dict]) -> list[tuple[date, str]]:
    """`(target day, title)` for each open goal (not a list, not achieved) with a target day, soonest first:
    the agenda says the goal's own title, the words the Goals tab does (L-chat-281)."""
    days = [(d, str(g.get("title") or "").strip()) for g in goals or [] if g.get("kind") == "goal" and not g.get("done_at") and (d := _iso_day(g.get("target_date")))]
    return sorted(f for f in days if f[1])


def _iso_day(text: object) -> date | None:
    return date.fromisoformat(str(text)[:10]) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(text or "")) else None


def _goal_events(ctx: Ctx, start: date, end: date) -> tuple[list[Event], list[Event]]:
    """The open goals' target days as agenda events: those in [start, end] from today on, and those overdue."""
    found, today = open_goal_days(ctx.goals), ctx.now.date()
    return [Event(d, t, "goal") for d, t in found if d >= today and start <= d <= end], [Event(d, t, "goal") for d, t in found if d < today]


def events(ctx: Ctx, start: date, end: date) -> tuple[list[Event], list[Event]]:
    coming, overdue = _reminder_events(ctx, start, end)
    goal_coming, goal_overdue = _goal_events(ctx, start, end)
    return due_lines.merge(coming + goal_coming, note_events(ctx, start, end)), overdue + goal_overdue


def _events_now(ctx: Ctx, start: date, end: date) -> tuple[list[Event], list[Event], list[Event]]:
    """`events`, with the overdue items kept for a window from today on and dropped for one ahead:
    Overdue belongs to today, this week and a plain "what's due", never to a day ahead (L-chat-336).
    The third list is every overdue item, kept or not."""
    found, late = events(ctx, start, end)
    return found, (late if start <= ctx.now.date() <= end or start == ctx.now.date() else []), late


# --- the answers ------------------------------------------------------------------------

def _grouped(found: list[Event], today: date, limit: int = MAX_ITEMS, *, headed: bool = True) -> list[str]:
    """The items under a bold day heading each; `headed=False` for one day the answer's own head already names (W8B
    1111: "For Wednesday 11 November you have ..." then "**Wednesday 11 November**" said the day twice)."""
    lines: list[str] = []
    shown = 0
    last = None
    for ev in found:
        if shown >= limit:
            break
        if ev.day != last:
            lines += ["", f"**{_name(ev.day, today)}**"] if headed else [""]
            last = ev.day
        lines.append(ev.line())
        shown += 1
    if len(found) > shown:
        lines += ["", f"And {len(found) - shown} more."]
    return lines


def _range_words(start: date, end: date, said: str, today: date) -> str:
    if start == end:
        return _name(start, today)
    if said and said.lower() in ("this week", "next week", "this weekend", "this month", "next month") or said.startswith(("the next", "the rest")):
        return f"{said} ({_short(start)} to {_short(end)})"
    return f"{_short(start)} to {_short(end)}"


_WEEKDAYS = ("mon", "tues", "wednes", "thurs", "fri", "satur", "sun")


def _habit_events(ctx: Ctx, day: date, end: date, found: list[Event]) -> list[Event]:
    """The habits of the notes ("Gym on Monday, Wednesday and Friday at 7am", "every Tuesday") that fall on `day`,
    for a question about that one day, not among `found`: no deadline in a week's list, but what usually happens then (W8 B14)."""
    name = re.compile(rf"\b{_WEEKDAYS[day.weekday()]}day|\bevery (?:other )?day\b|\bdaily\b", re.I)
    out: list[Event] = []
    for note in ctx.notes[:400] if day == end else ():
        content = str(note.get("content") or "")
        if not recognise_questions.dated_sentence(content):
            continue
        title = study.title_of(content)
        for sentence in _dated_lines(content):
            if recognise_questions.names_one_week(sentence) or not recognise.recurring_schedule(sentence) or recognise_questions.logged_day(sentence, title):
                continue
            text = _plain(sentence)
            if name.search(sentence) and 3 <= len(text) <= 160:
                #: A habit, never a dated note: no "Remind me about Gym plan on 18 December" chip (L-chat-473).
                out.append(Event(day, text, "habit", note.get("id"), title))
    return [h for h in out if h.text not in {e.text for e in found}]


def _ahead(said: str) -> bool:
    """Whether the window is one the reminders path says: a weekend "this week" is said as the next seven days
    (L-chat-484) and is still that path's window (tests/test_due_in_ask_1018.py)."""
    return recognise.ahead_window("this week" if said == NEXT_SEVEN else said) is not None


def _part_of_day(ctx: Ctx, day: date, part: str) -> Reply:
    """"what's on tomorrow morning": that part of the day's own list (audit 1222 b1)."""
    found = events(ctx, day, day)[0]
    found += _habit_events(ctx, day, day, found)
    near = {0: "today", 1: "tomorrow"}.get((day - ctx.now.date()).days) or _long(day)
    return Reply("\n".join(day_part.lines(found, part, day_part.said(near, part), ctx.now)), cites=due_lines.cites(found))


def _due(ctx: Ctx, win: tuple[date, date, str], agenda: bool = False, due_only: bool = False) -> Reply | None:
    start, end, said = win
    found, overdue, late = _events_now(ctx, start, end)
    span = _range_words(start, end, said, ctx.now.date())
    if (usually := _habit_events(ctx, start, end, found)) and not (found or overdue):
        return Reply(due_lines.only_usually(span, usually))
    if not found and not overdue:
        return _empty_window(ctx, win, span, agenda, late)
    return _due_listing(ctx, win, span, (found, overdue, usually), due_only)


def _empty_window(ctx: Ctx, win: tuple[date, date, str], span: str, agenda: bool, late: list[Event]) -> Reply | None:
    start, end, said = win
    # The reminders path answers an empty window: it names a waiting
    # reminder outside it, or the next day the notes give
    # (tests/test_due_in_ask_1018.py). A window it does not know (a
    # weekday, "the next 7 days") has no such path, so it is said here.
    #: A day ahead whose only items are overdue is said as nothing due then, not the reminders table.
    if agenda:  #: "what's on today": nothing planned, never the recall's "you wrote nothing down" (L-chat-467).
        return _nothing_due(ctx, end, span, head=_nothing_on(start, end, said, span))
    return None if _ahead(said) and not late else _nothing_due(ctx, end, span)


def _due_listing(ctx: Ctx, win: tuple[date, date, str], span: str, items: tuple[list[Event], list[Event], list], due_only: bool) -> Reply:
    start, end, _said = win
    found, overdue, usually = items
    today = ctx.now.date()
    head = compose.frame("due", ctx.mood, count=realise.counted(len(found), "dated item"), span=span) if found else compose.frame("due_overdue", ctx.mood, span=span)
    lines = [compose.sentence_case(head), *_grouped(found, today, headed=start != end), *due_lines.usually_lines(usually)]
    lines += due_lines.later_lines(events(ctx, end + timedelta(days=1), end + timedelta(days=400))[0], found, _short) if due_only else []
    if overdue:
        lines += ["", "**Overdue**"] + realise.capped([e.line(overdue=True) for e in overdue], 5)
    if (end - start).days >= 3:
        lines += _next_reminder(ctx, end, found)
    return Reply("\n".join(lines), asks=[*due_lines.item_chips(found, today, MAX_ITEMS), *(["Plan my week"] if (end - start).days >= 3 else [])], cites=due_lines.cites(found), form=("due", found + overdue))


#: What goes on from "Nothing is overdue." or an empty reminders count (F5).
AHEAD_CHIPS = ["What's due this week?", "What's due next week?"]


def _overdue(ctx: Ctx) -> Reply:
    """The reminders past their day, oldest first; nothing else."""
    late = sorted(_reminder_events(ctx, ctx.now.date(), ctx.now.date())[1] + _goal_events(ctx, ctx.now.date(), ctx.now.date())[1], key=lambda e: (e.day, e.minute))
    if not late:
        return Reply("Nothing is overdue.", asks=AHEAD_CHIPS)
    n = len(late)
    lines = [f"{n} item{'s are' if n != 1 else ' is'} overdue:" if any(e.kind == "goal" for e in late) else f"{n} reminder{'s are' if n != 1 else ' is'} overdue:", ""]
    lines += [e.line(overdue=True) for e in late[:MAX_ITEMS]]
    if n > MAX_ITEMS:
        lines += ["", f"And {n - MAX_ITEMS} more."]
    return Reply("\n".join(lines), form=("due", late))


def _nothing_on(start: date, end: date, said: str, span: str) -> str:
    return realise.nothing_planned(said if said in ("today", "tomorrow") else f"on {_long(start)}" if start == end else span)


def _nothing_due(ctx: Ctx, end: date, span: str, head: str = "") -> Reply:
    lines = [head or compose.sentence_case(compose.frame("due_none", ctx.mood, span=span))]
    later, _o = events(ctx, end + timedelta(days=1), end + timedelta(days=3650))
    if later:
        #: `say_day` names a year that is not this one itself ("Friday 10 December 2027 2027").
        said_day = _long(later[0].day).removesuffix(f" {later[0].day.year}") + f" {later[0].day.year}"
        line = compose.sentence_case(compose.frame("next_due", ctx.mood, what=later[0].text.rstrip(". "), when=said_day))
        #: "Deadline: Monday 16 November 2026 for the launch (Monday 16 November 2026)" says the day twice; so does its date alone (L-chat-467).
        lines += ["", line.replace(f" ({said_day})", "") if said_day.split(" ", 1)[1].lower() in later[0].text.lower() else line]
    return Reply("\n".join(lines))


def _next_reminder(ctx: Ctx, end: date, found: list[Event]) -> list[str]:
    """A week question never leaves out a waiting reminder that falls after it."""
    if any(ev.kind == "reminder" for ev in found):
        return []
    later, _o = _reminder_events(ctx, end + timedelta(days=1), end + timedelta(days=3650))
    return ["", f"Next reminder waiting: {later[0].text} ({_long(later[0].day)} {later[0].day.year})."] if later else []



#: Open items the plan and "what is left" list; "what is left" counts every one and says "40 of 153 shown" (L-general-468).
OPEN_LIMIT = 40


def _tasks(ctx: Ctx, start: date, end: date) -> list[tuple[str, dict, bool]]:
    """(task, its note, whether it names a day outside the window) for every
    open item; one that names a day inside the window is a dated line already."""
    out: list[tuple[str, dict, bool]] = []
    for note in ctx.notes[:OPEN_LIMIT]:
        for task in study.open_tasks(str(note.get("content") or "")):
            day = _sentence_day(task, _anchor(note, ctx.now)) if recognise_questions.dated_sentence(task) else None
            if day is not None and start <= day <= end:
                continue
            out.append((task, note, day is not None))
            if len(out) >= OPEN_LIMIT:
                return out
    return out


def _busiest(found: list[Event], days: list[date], load: dict) -> str:
    busiest = max(days, key=lambda d: (load[d], -days.index(d)))
    free = [d for d in days if load[d] == 0 and d.weekday() < 5]
    #: One item is not a busy day (audit 1030 Z57: "Busiest day: Saturday with 1").
    said = f"Busiest day: {_long(busiest)}, with {realise.count_word(load[busiest])} items." if load[busiest] > 1 else ""
    return " ".join(s for s in (said, f"Free weekdays: {', '.join(realise.say_day(d, short=True) for d in free)}." if free else "") if s)


def _task_groups(tasks: list) -> list[str]:
    lines: list[str] = []
    for heading, rows in (("Open tasks with no day", [t for t in tasks if not t[2]]), ("Open tasks dated outside this time", [t for t in tasks if t[2]])):
        if rows:
            lines += ["", f"**{heading} ({len(rows)})**"]
            lines += [f"- {task} ([{composer_frame.name_of(note)}](#/notes/{note['id']}))" for task, note, _d in rows]
    return lines


def _units(undated: list) -> list[str]:
    """The open items grouped by their note, as one errand each: a shopping
    list is one trip, not four (audit 1030 Z57). A note's one item is said
    as itself, more as a task, "the four items on Shopping list", never the
    bare title (L-chat-340)."""
    by_note: dict[int, list] = {}
    for task, note, _d in undated:
        by_note.setdefault(note["id"], [note]).append(task)
    return [rows[1] if len(rows) == 2 else f"the {realise.count_word(len(rows) - 1)} items on {composer_frame.name_of(rows[0])}" for rows in by_note.values()]


def _spread_line(undated: list, days: list[date], load: dict) -> list[str]:
    """Each note's items on the lightest day, a day taking a second note only
    once every day has one; the weekdays when two or more are left, else
    every day (a Friday's "this week" is Friday to Sunday)."""
    weekdays = [d for d in days if d.weekday() < 5]
    work = weekdays if len(weekdays) > 1 else days
    placed: dict[date, list[str]] = {}
    for unit in _units(undated):
        day = min(work, key=lambda d: (load[d] + len(placed.get(d, ())), len(placed.get(d, ())), d))
        placed.setdefault(day, []).append(unit)
    said = "; ".join(f"{d:%A}: {', '.join(u)}" for d, u in sorted(placed.items()))
    if len(placed) == 1:
        day, units = next(iter(placed.items()))
        return ["", f"{day:%A} is the lightest day for {', '.join(units)}."]
    return ["", f"A way to spread them over the lighter days: {said}."]


def _task_lines(tasks: list, days: list[date], load: dict) -> list[str]:
    lines = _task_groups(tasks)
    undated = [t for t in tasks if not t[2]]
    if len(days) > 1 and undated:
        lines += _spread_line(undated, days, load)
    return lines


def _plan(ctx: Ctx, win: tuple[date, date, str]) -> Reply:
    start, end, said = win
    today = ctx.now.date()
    found, overdue, _late = _events_now(ctx, start, end)
    tasks = _tasks(ctx, start, end)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    load = {d: sum(1 for e in found if e.day == d) for d in days}
    span = _range_words(start, end, said, today)
    lines = [compose.sentence_case(compose.frame("plan", ctx.mood, span=span))]
    lines += _grouped(found, today, limit=10) if found else ["", "Nothing is dated in that time."]
    if overdue:
        lines += ["", "**Overdue**"] + realise.capped([e.line(overdue=True) for e in overdue], 4)
    if len(days) > 1 and found and (busy := _busiest(found, days, load)):
        lines += ["", busy]
    if tasks:
        lines += _task_lines(tasks, days, load)
    elif not found and not overdue:
        lines += ["", "No open tasks either. A clear stretch."]
    return Reply("\n".join(lines), asks=["What's due next week"] if said == "this week" else [], form=("plan_week", tasks, days, load, today, span))


def _gap_said(ctx: Ctx, subject: str, ev, today: date) -> str:  # noqa: ANN001
    """The sentence that says how far off an event is, in the unit asked for."""
    days, asked = (ev.day - today).days, ctx.asked or ctx.question
    away = recognise_questions.gap_words(today, ev.day, recognise_questions.unit_asked(asked)) if days > 1 else "tomorrow" if days else "today"
    named = composer_casing.own_casing(subject.strip(), [ev.shown or "", ev.title, ev.text])
    return event_fit.does_it(named, days, away, _long(ev.day), asked) or pick(ctx.seed, "until", (
        f"{compose.sentence_case(named)} is {away} away, on {_long(ev.day)}." if days > 1 else f"{compose.sentence_case(named)} is {away}, {_long(ev.day)}.",
        f"{_long(ev.day)} is when it falls, which is {away} from today." if days > 1 else f"That falls {away}: {_long(ev.day)}.",
    ))


def _until(ctx: Ctx, subject: str) -> Reply | None:
    wanted = _stems(subject) - _FILLER_STEMS
    if not wanted:
        return None
    today = ctx.now.date()
    far = today + timedelta(days=900)
    found, _o = events(ctx, today, far)
    #: The shared ranker orders the events by their note (audit 1029 rank 18): the note titled as the subject, then
    #: the one that defines it, keep their place; reminders and the rest stay in date order.
    by_id = {n.get("id"): n for n in ctx.notes}
    found = note_rank.lead_by(found, subject, lambda e: by_id.get(e.note_id) or {"content": ""})
    ev = event_fit.counting_down_to(found, wanted, today) or event_fit.ending(subject.strip(), found, today)
    if ev is None:
        return Reply(said) if (said := event_fit.no_day(subject, wanted, found, ctx.notes, today)) else None
    other = event_fit.also([e for e in found if wanted <= _stems(e.text)], ev, wanted)
    also = f"\n\nAlso dated: “{other.text}”, {_long(other.day)}." if other else ""
    return Reply(f"{_gap_said(ctx, subject, ev, today)}{event_fit.source(ev)}\n\n“{ev.text}”{also}")


def _plan_window(text: str, said: str, today: date) -> tuple[date, date, str]:
    win = window(said, today) or window(text, today)
    if win is not None and win[1] >= today:
        return win
    low = said.lower()
    if any(w in low for w in ("day", "today", "first", "focus", "start")):
        return today, today, "today"
    #: A weekend's "my week" is the coming seven days, as `window` reads "this
    #: week" there (audit 1031 C50).
    end = recognise_windows.week_bounds(today)[1]
    return today, end if (end - today).days > 1 else today + timedelta(days=6), "this week"


#: **One window for "what is due" with no time named** (audit 1030 Z27: "due
#: soon" said two weeks, "coming up" seven days, over different items). Both
#: readers take it from here: `composer_lists.window_of` too.
AHEAD_DAYS = 14
AHEAD_SAID = "the next two weeks"


def ahead_default(today: date) -> tuple[date, date, str]:
    """Today to two weeks on: "soon", "coming up", "what's on my plate"."""
    return today, today + timedelta(days=AHEAD_DAYS - 1), AHEAD_SAID


#: Each kind's stems, singular and plural: the stemmer reads "meetings" as "meetin" and "meeting" as "meet".
_KIND_OF = {stem: k for k in _KINDS for stem in (study.stem(k), study.stem(f"{k}s"))}
_KIND_STEMS = set(_KIND_OF)


def _kind_stems(stems: set[str]) -> set[str]:
    """Every stem of the kinds `stems` name ("meetin" brings "meet" too)."""
    kinds = {_KIND_OF[s] for s in stems if s in _KIND_OF}
    return {s for s, k in _KIND_OF.items() if k in kinds}


def _kind_due(ctx: Ctx, kinds: set[str], today: date) -> Reply | None:
    """"Any birthdays coming up": the dated lines about that kind, nearest first, as far as a year on (R9-8)."""
    found, _overdue = events(ctx, today, today + timedelta(days=366))
    kept = [e for e in found if _is_kind(e, kinds)]
    if not kept:
        return None
    noun = next(_KIND_OF[s] for s in kinds if s in _KIND_OF)
    head = f"{len(kept)} {noun}{'s' if len(kept) != 1 else ''} ahead in your notes:"
    return Reply("\n".join([head, *_grouped(kept, today)]), asks=due_lines.item_chips(kept, today, MAX_ITEMS))


def _meetings_asked(ctx: Ctx, text: str, today: date) -> Reply | None:
    """"What meetings do I have this week": the meetings alone, in the window named or all ahead, or that it has none and which is next."""
    if (asked := meeting_days.asked(text)) is None:
        return None
    win = window(text, today)
    if win is None and asked.group("when").strip():
        return None
    if win is None or win[2] == "coming up":
        return _meetings_ahead(ctx, today)
    stems = _kind_stems({study.stem("meeting")})
    kept = [e for e in events(ctx, *win[:2])[0] if _is_kind(e, stems)]
    if not kept:
        later = next((e for e in events(ctx, win[1] + timedelta(days=1), win[1] + timedelta(days=366))[0] if _is_kind(e, stems)), None)
        #: With no meeting at all, the day's own list says what there is instead.
        return later and Reply(f"No meeting is written for {win[2]}. The next, {_long(later.day)}:\n\n{later.line()}", cites=due_lines.cites([later]))
    span = re.sub(r"^To", "to", _range_words(*win, today))
    head = f"{'Yes. ' if asked.group('yes') else ''}{realise.counted(len(kept), 'meeting').capitalize()}, {span}:"
    text = "\n".join([head, *_grouped(kept, today, headed=win[0] != win[1])])
    return Reply(text, asks=due_lines.item_chips(kept, today, MAX_ITEMS), cites=due_lines.cites(kept))


def _is_kind(event: Event, stems: set[str]) -> bool:
    return bool(stems & (_stems(event.text) | _stems(event.noun)))


def _meetings_ahead(ctx: Ctx, today: date) -> Reply | None:
    """"share my meeting schedule", "what meetings are coming up": the dated meetings, or, with none, that said and
    the schedule itself, never the web or a stray meeting note (L-timeline-11)."""
    meetings = _kind_due(ctx, _kind_stems({study.stem("meeting")}), today)
    if meetings is not None:
        return meetings
    rest = _due(ctx, ahead_default(today))
    lead = "No meeting is dated ahead in your notes."
    return Reply(f"{lead} {rest.text}", rest.offer, rest.asks) if rest else Reply(lead)


def _subject_stems(text: str, win) -> set[str]:  # noqa: ANN001
    """The stems of a due question that are not its window: what is left is its subject."""
    leftover = {s for s in _stems(re.sub(r"[^\w\s']", " ", _SPAN_WORDS.sub(" ", text))) if s not in _FILLER_STEMS}
    if win is not None:
        #: The window's own words, said as the question did ("before Christmas": a holiday is no subject here).
        for phrase in [*(p for _s, _e, p in when_words.find(text.lower())), win[2]]:
            leftover -= _stems(re.sub(r"[^\w\s']", " ", phrase))
    #: The know-ahead shape has nothing after its day: "my notes say" is not a subject.
    return set() if _KNOW_AHEAD.match(text) else leftover


def _part_asked(ctx: Ctx, win, text: str) -> Reply | None:  # noqa: ANN001
    part = recognise_questions.part_of_a_day(text) if win and win[0] == win[1] else ""
    return _part_of_day(ctx, win[0], part) if part else None


def _due_about(ctx: Ctx, win, subject: set[str], today: date) -> Reply | None:  # noqa: ANN001
    """The dated items of a kind ("birthdays"), or that name a thing ("the car") when a reminder does; else the notes' to answer."""
    if subject <= _KIND_STEMS:
        return _meetings_ahead(ctx, today) if {_KIND_OF[k] for k in subject} == {"meeting"} else _kind_due(ctx, _kind_stems(subject), today)
    kept = [e for e in events(ctx, *(win[:2] if win else (today, today + timedelta(days=366))))[0] if subject <= _stems(e.text)]
    return Reply("\n".join([due_lines.about_head(kept), *_grouped(kept, today)]), cites=due_lines.cites(kept)) if any(e.kind == "reminder" for e in kept) else None


def _due_reply(ctx: Ctx, text: str, today: date) -> Reply | None:
    if schedule := _SCHEDULE.match(text):
        return _meetings_ahead(ctx, today) if schedule.group("meet") else _due(ctx, ahead_default(today))
    win = window(text, today)
    leftover = _subject_stems(text, win) - plan_kinds.LIST_STEMS
    if leftover or (win is None and ctx.open_ids):  # with a note open, "what is the deadline?" is the notes' (composer_open)
        return None if ctx.open_ids else _due_about(ctx, win, leftover, today)
    #: A bare "coming up" names no day: it is the one default window (Z27), though `window` reads it as seven days.
    named = win if win and win[2] != "coming up" else None
    return _part_asked(ctx, win, text) or _due(ctx, named or ahead_default(today), agenda=not _DUE_PATH.search(text), due_only=bool(due_lines.DUE_ONLY.match(text)))


#: The asks whose empty window the reminders path says ("Nothing is due, and no reminder is waiting").
_DUE_PATH = lazy_compile(r"\b(?:due|overdue|deadlines?|reminders?|coming up|upcoming)\b", re.I)


# --- what is left ----------------------------------------------------------------------

PHRASES = {
    "when_head": (
        "Your reminder for {what} is {when}.",
        "{what} is on your reminders for {when}.",
        "You set a reminder for {what}: {when}.",
    ),
    "when_note": (
        "Your note [{title}](#/notes/{id}) says: “{text}”",
        "[{title}](#/notes/{id}) has it too: “{text}”",
    ),
}


def _open_tasks(ctx: Ctx, limit: int = OPEN_LIMIT) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    for note in ctx.notes:
        out += [(task, note) for task in study.open_tasks(str(note.get("content") or ""))]
        if len(out) >= limit:
            break
    return not_done_later(ctx.notes, out[:limit])


def not_done_later(notes: list[dict], tasks: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    """Leaves out an unticked line a later note records as done: "what is
    left" agrees with "is X still on my list" (fable-eye F15). A sentence is
    read with its first letter made a capital, so capitals are not compared. The
    notes are read only when there is an open line to check."""
    if not tasks:
        return tasks
    from tessellate.ai.composer_read import read_note  # noqa: PLC0415

    views = [v for i, n in enumerate(notes) if (v := read_note(n, i))]
    by_id = {v.note.get("id"): v for v in views}
    done: set[tuple[object, str]] = set()
    for nid in {note.get("id") for _, note in tasks}:
        if view := by_id.get(nid):
            done |= {(nid, study.clean(task_line.LEAD.sub("", s.text)).casefold()) for s in view.sentences if composer_done.recorded_later(views, view, s)}
    return [(task, note) for task, note in tasks if (note.get("id"), task.casefold()) not in done]


def _open_reminders(ctx: Ctx) -> list[dict]:
    rows = [r for r in ctx.reminders if isinstance(r.get("due_at"), datetime) and not r.get("done")]
    return sorted(rows, key=lambda r: r["due_at"])


def _reminder_line(r: dict, today: date) -> str:
    due = r["due_at"]
    late = ", overdue" if due.date() < today else ""
    return f"- {str(r.get('text') or '').strip()} ({_short(due.date())}, {clock_words.clock_time(due)}{late})"


def _not_reminded(reminders: list[dict], tasks: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """A reminder and a checklist line with the same words are one thing to do (G14 b)."""
    said = {study.clean(str(r.get("text") or "")).lower() for r in reminders}
    return [(task, where) for task, where in tasks if study.clean(task).lower() not in said]


#: "my to-do list" names the to-do note when there is one (its own items, L103); else every open item.
_TODO_LIST = re.compile(r"\bto[- ]?do list\b", re.I)


def _has_todo_note(ctx: Ctx) -> bool:
    first = lambda n: re.sub(r"^#+\s*", "", str(n.get("title") or str(n.get("content") or "").split("\n", 1)[0]).strip())  # noqa: E731
    return any(re.fullmatch(r"to[- ]?do", first(n), re.I) for n in ctx.notes[:300])


_FOLLOW_UP = re.compile(r"\bfollow(?:ing)? up\b", re.I)


def _left(ctx: Ctx) -> Reply | None:
    if ctx.open_ids:
        return None  # with a note open, that note's own list (composer_open)
    today = ctx.now.date()
    reminders = _open_reminders(ctx)
    if callable(ctx.older_open) and (older := ctx.older_open()):
        ctx = replace(ctx, notes=[*ctx.notes, *older])  # every open item is counted, not only the pool's
    found = _open_tasks(ctx, limit=len(ctx.notes) * 1000)
    tasks = _not_reminded(reminders, open_work.linked(found, ctx.open_more, composer_frame.name_of))  # every open item is counted; OPEN_LIMIT are listed
    owed, needed = _said_besides(ctx, reminders, found)
    head = _left_head(ctx, [(len(reminders), "reminder"), (len(owed), "promise"), (len(needed), "other thing"), (len(tasks), "unticked checklist item")])
    #: What to follow up on is in the notes ("applied on 5 December"), so promises alone are no whole answer to it.
    if not head or not (reminders or tasks) and _FOLLOW_UP.search(ctx.question):
        return Reply(compose.say("left_none", ctx.mood), empty=True)
    lines = [head]
    for name, rows in (("Reminders", [_reminder_line(x, today) for x in reminders]), ("Promises", owed), ("From your notes", needed)):
        lines += ["", f"**{name}**", *realise.capped(rows, MAX_ITEMS)] if rows else []
    if tasks:
        lines += ["", "**Open checklist items**"]
        lines += [f"- {task} ({where})" for task, where in tasks[:OPEN_LIMIT]]
        lines += ["", f"{OPEN_LIMIT} of {len(tasks)} shown."] if len(tasks) > OPEN_LIMIT else []
    return Reply("\n".join(lines))


def _open_list(ctx: Ctx, text: str) -> Reply | None:
    return None if _TODO_LIST.search(text) and _has_todo_note(ctx) else _left(ctx)


def _said_besides(ctx: Ctx, reminders: list[dict], found: list) -> tuple[list[str], list[str]]:
    """The open promises and the needs the notes name that no reminder or tick box listed already is."""
    return ctx.open_said(
        [{"kind": "reminder", "id": r.get("id"), "entry_id": r.get("entry_id"), "text": str(r.get("text") or "")} for r in reminders]
        + [{"kind": "checklist", "id": note.get("id"), "text": task} for task, note in found]
    ) if callable(ctx.open_said) else ([], [])


def _left_head(ctx: Ctx, kinds: list[tuple[int, str]]) -> str:
    """How many of each kind are open, in one sentence; "" for none."""
    #: Never a zero clause ("0 reminders and 6 unticked items"): what is open is said alone.
    counts = [realise.counted(n, what) + (" you need to do" if what == "other thing" else "") for n, what in kinds if n]
    if not counts:
        return ""
    *others, last = counts
    if not others:
        return compose.sentence_case(f"{last} {'is' if sum(n for n, _ in kinds) == 1 else 'are'} still open.")
    return compose.sentence_case(compose.frame("left", ctx.mood, r=", ".join(others), t=last))


def _when_is(ctx: Ctx, subject: str) -> Reply | None:
    """"When is my exam": a reminder that names it first, then the note's own
    sentence. Left to the notes' reader when no reminder does."""
    wanted = _stems(subject) - _FILLER_STEMS - _LIGHT_STEMS
    if not wanted:
        return None
    mine = [r for r in _open_reminders(ctx) if wanted <= _stems(str(r.get("text") or ""))]
    if not mine:
        return None
    today = ctx.now.date()
    mine.sort(key=lambda r: event_fit.fit(str(r.get("text") or ""), wanted))
    due = mine[0]["due_at"]
    when = due_summary.when(mine[0], _name(due.date(), today))
    lines = [due_summary.when_line(mine[0], _name(due.date(), today)) if due_summary.is_event(mine[0]) else pick(ctx.seed, "whenhead", PHRASES["when_head"]).format(what=str(mine[0].get("text") or "").strip(), when=when)]
    far = today + timedelta(days=900)
    #: The note's own sentence, not the merged list: `_merge` folds a note
    #: line that matches its reminder into one, which would hide the note
    #: ("Exam on 12 November, hall B" beside the reminder "Exam").
    found = note_events(ctx, today - timedelta(days=30), far)
    seen = next((e for e in found if wanted <= _stems(e.text + " " + e.title)), None)
    if seen is not None:
        lines.append(pick(ctx.seed, "whennote", PHRASES["when_note"]).format(title=seen.shown or seen.title, id=seen.note_id, text=seen.text))
    return Reply("\n\n".join(lines))


def _when_reply(ctx: Ctx, text: str) -> Reply | None:
    when = _WHEN_IS.match(text) or _WHEN_IS_ALT.match(text)
    if when:
        return _when_is(ctx, when.group("t"))
    if (doing := _WHEN_DO.match(text)):
        return _when_is(ctx, doing.group("t"))
    nxt = _WHEN_IS_NEXT.match(text)
    return _when_is(ctx, nxt.group("t") or nxt.group("t2")) if nxt else None


def _written_from(text: str, today: date) -> bool:
    """"Anything from September", "notes from the last week of September": a
    window said with "from" that is already over asks what was written then
    (the recall's), never what is coming up."""
    low = text.lower()
    for start, _end, phrase in when_words.find(low):
        if phrase.startswith("from ") or low[:start].rstrip().endswith(" from"):
            gone = when_words.span(phrase, today, "past")
            return bool(gone and gone[1] < today)
    return False


#: "what do I know about tomorrow": a day that has not come holds no notes
#: written then; what the notebook knows of it is what is on it. Only a day
#: named relative to now, never a holiday or a month (those are topics, C3).
_KNOW_AHEAD = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:what do i know|what can you tell me|tell me|anything|what have i got|what is there|what(?:'s|’s) there|what do my notes have|"
    r"what (?:do|does) my (?:notes?|notebook|diary|journal) (?:say|tell me|show|have))\s+"
    r"(?:about|on|for|regarding)\s+(?:the )?" + recognise.AHEAD_DAY_WORDS + r"\W*$", re.I)


#: "share my meeting schedule with me", "show me my calendar" (L-timeline-11): the schedule is the dated items ahead.
_SCHEDULE = re.compile(
    rf"^{request_words.PLAN_LEAD}(?:share|show|go over|go through|walk me through|read(?: out)?|tell me|give me|what(?:'s|’s| is) (?:on|in))?\s*(?:me\s+)?"
    r"(?:my|the)\s+(?:(?P<meet>meeting)\s+|work\s+)?(?:schedule|calendar|agenda|diary|planner)(?:\s+with me)?(?:\s+please)?\W*$", re.I)


def asks_schedule(text: str) -> bool:
    """"go over my meeting schedule": the schedule, not a summary of notes about it."""
    return bool(_SCHEDULE.match(" ".join((text or "").split())))


def _asks_due(text: str, today: date) -> bool:
    """"What is due", or a bare span ("the next 7 days"), or "what's on" with a window."""
    if _SCHEDULE.match(text):
        return True
    if _KNOW_AHEAD.match(text):
        win = window(text, today)
        return win is not None and win[1] >= today
    if _DUE.match(text):
        #: "what was due on 14 November": a named day gone is still a day's dated items (L-chat-472).
        return not lookback(text, today) or _named_day_gone(text, today)
    win = window(text, today)
    return bool((_SPAN_WORDS.search(text) or _BUSY.match(text) or plan_kinds.KIND_WINDOW.match(text)) and win is not None and win[1] >= today and not _written_from(text, today))


#: The in-my-to-do ask (`_IN_TODO`) names the to-do note (R3-8), not the next two weeks' dated items.
_IN_TODO = lazy_compile(r"^(?:what(?:'s|’s| is| are)?|show me|read me)\s+(?:in|inside)\s+(?:my |the |our )?(?:to-?do|todo|to do)(?:\s+(?:list|note))?\W*$", re.I)


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.question or "").split())
    if not text or len(text) > 200 or _IN_TODO.match(text):
        return None
    #: "what's been happening" looks back: the activity recap's, not "nothing dated ahead".
    if question_noise.catching_up(text):
        return None
    if (meetings := _meetings_asked(ctx, text, ctx.now.date())) is not None:
        return meetings
    if day := composer_event_verdict.day_question(text):
        #: "are we meeting on Tuesday" asks of the day: its list, led by Yes or by what is missing.
        #: Nothing dated in the window is the answer too: never a meeting note from another day (CHAT_PLAN, placed 2026-10-30, item 3).
        reply = _answer_text(ctx, day) or Reply("")
        return Reply(f"{composer_event_verdict.lead(text, reply.text)} {reply.text}".strip(), reply.offer, reply.asks)
    #: As typed first; then with the casual wrapper and text-speak off ("whats on tmrw", R9-8, R9-14).
    return _answer_text(ctx, text) or (_answer_text(ctx, spelled) if (spelled := rephrase(text)) and spelled != text else None)


def _answer_text(ctx: Ctx, text: str) -> Reply | None:
    #: "schedule a reminder" or "a study session for Saturday at 2pm" starts one; it is not a plan to lay out (INBOX 1668 a, L-chat-464).
    #: "schedule lunch with Priya on Thursday at 1pm" puts one thing in the calendar (b1, 2026-12-22).
    if reminder_parser.canonical_ask(text) != text or reminder_parser.session_ask(text) or act_registry.schedules(text):
        return None
    today = ctx.now.date()
    if _BARE_ON.match(text):
        return _due(ctx, ahead_default(today))
    if _LEFT.match(text):
        return _open_list(ctx, text)
    if _OVERDUE.match(text):
        return _overdue(ctx)
    until = _UNTIL.match(text)
    if until and not recognise_questions.is_duration_of_doing(text):
        return _until(ctx, until.group("t"))
    if (reply := _when_reply(ctx, text)) is not None:
        return reply
    plan = _PLAN.match(text)
    if plan:
        return _plan_reply(ctx, text, plan, today)
    return _due_reply(ctx, text, today) if _asks_due(text, today) else None


def _plan_reply(ctx: Ctx, text: str, plan: re.Match, today: date) -> Reply | None:
    """The plan a `_PLAN` match asks for; None for a topic to organise, which is no week (L-chat-32)."""
    if _topic_target(plan):
        return None
    if plan.group("st") is not None:
        return replace(laid := _plan(ctx, ahead_default(today)), text=f"I cannot write a plan without a model, so this is what your notes already hold.\n\n{laid.text}")  # L-chat-948: no model writes a plan
    if plan.group("imp") or plan.group("imp2"):
        return _plan(ctx, (today, today, "today"))
    return _plan(ctx, _plan_window(text, " ".join(g for g in plan.groups() if g) or "this week", today))
