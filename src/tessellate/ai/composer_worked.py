"""Figures worked out from what a note writes, shown with their working and the note (L-chat-8402): how far to a
goal, how a series of results has changed, a figure or a day that changes, and the sums in `composer_worked_sums`.
A question the notes give no figures for returns None, so the ordinary readers answer it.
"""

from __future__ import annotations

import math
import re
from datetime import date
from typing import NamedTuple

from tessellate.ai import composer_worked_sums, recognise
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.ai.composer_worked_base import AMOUNT, best, live, noise, number, reply, said, sentences, stems, title
from tessellate.core.calendar_words import MONTH_ANY, MONTHS, MONTHS_LOWER, day_said
from tessellate.core.lazyre import lazy_compile

#: "26 Dec", "3 March 2027".
_DAY = rf"(?P<d>\d{{1,2}})(?:st|nd|rd|th)? (?P<m>{MONTH_ANY})\b(?: (?P<y>\d{{4}}))?"
_DAY_AT = lazy_compile(_DAY, re.I)


def _month(word: str) -> int:
    return MONTHS_LOWER.index(next(m for m in MONTHS_LOWER if m.startswith(word.lower()[:3]))) + 1


def _past_day(found: re.Match, today: date) -> date | None:
    """A result's day: this year unless that is still to come."""
    try:
        month, day = _month(found["m"]), int(found["d"])
        if found["y"]:
            return date(int(found["y"]), month, day)
        return date(today.year if date(today.year, month, day) <= today else today.year - 1, month, day)
    except (ValueError, StopIteration):
        return None


def _ahead_day(found: re.Match, today: date) -> date | None:
    """A day a change is made from: the next one, unless it says its year."""
    try:
        month, day = _month(found["m"]), int(found["d"])
        if found["y"]:
            return date(int(found["y"]), month, day)
        return date(today.year + (date(today.year, month, day) < today), month, day)
    except (ValueError, StopIteration):
        return None


# --- how far to a goal ----------------------------------------------------------------------------------------

_GOAL_ASK = lazy_compile(
    r"\bhow (?:far|close|near)\b|\bhow (?:much|many)\b(?=.*\b(?:more|left|to go|short|further|need|until|till)\b)"
    r"|\b(?:am i|are we) (?:on track|there yet)\b|\b(?:will|am|are|can|shall) (?:i|we) (?:going to )?(?:hit|reach|make|meet|get (?:to|there))\b", re.I)
_BY_ASK = lazy_compile(r"^(?:and )?(?:will|am|are|can|shall) (?:i|we)\b", re.I)
_GOAL = lazy_compile(rf"\b(?:goal|target|aim)\b(?: (?:is|of|to reach))?[\s:]*(?:about )?{AMOUNT}\s?(?P<unit>kg|lbs?|stone|km|miles|hours?|minutes?|mins?|seconds?|%)?", re.I)
_NEED = lazy_compile(rf"\b(?:need|pass mark is|to pass)\b[\s:]*{AMOUNT}(?: out of (?P<of>\d+)| marks?| points?)?(?= |\.|$)", re.I)
_PASS_ASK = lazy_compile(r"\b(?:pass\w*|marks?|score|points?)\b", re.I)
_SCORED = lazy_compile(rf"\b(?:scored|score was|got|managed)\b[\s:]*{AMOUNT}", re.I)
_LEVEL = lazy_compile(rf"\b(?:is at|at|saved|so far|currently|now|balance(?: is)?|raised|stands at|have)\b[\s:]*(?:about )?{AMOUNT}(?![\d:])(?!\s?(?:am|pm)\b)", re.I)
_HELD = lazy_compile(rf"{AMOUNT} (?:saved|in savings|banked|put (?:away|aside)|so far)\b", re.I)
_WEIGHED = lazy_compile(rf"{_DAY}\W{{0,3}}(?P<v>\d{{2,3}}(?:\.\d+)?) ?(?P<unit>kg|lbs?|stone)\b", re.I)
_RATE = lazy_compile(rf"(?:\b(?:putting|saving|adding|paying)\b[^.]{{0,20}}?)?{AMOUNT}\s*(?:a|per|each|every) (?P<per>week|month)\b", re.I)
_SAVING = lazy_compile(r"\bsav(?:e|ed|ing|ings)\b", re.I)
_BY_MONTH = lazy_compile(rf"\b(?:by|before) (?:the (?:start|end) of )?(?P<m>{MONTH_ANY})\b", re.I)
#: Words that ask for a distance and name no note.
_GOAL_NOISE = noise(
    "far close near much many more left go short further need until till goal target aim hit reach make meet get track there yet off away still will going "
    "money save saving savings by before month week lose gain pass mark marks score point points extra high higher am are kg pound pounds weight weigh fund funds last time than previous compared "
    + " ".join(MONTHS_LOWER))


def _level(note: dict, aim_line: str, mass: bool, today: date) -> tuple[float, str, str, float | None] | None:
    """`(where it is now, the sentence, when, where it began)`: the latest dated weighing for a weight, else the
    figure the note says it is at."""
    lines = sentences(note)
    if mass:
        seen = [(day, float(m["v"]), s) for s in lines for m in _WEIGHED.finditer(s) if (day := _past_day(m, today))]
        if seen:
            seen.sort(key=lambda row: row[0])
            day, value, line = seen[-1]
            return value, line, f" on {day_said(day, today)}", seen[0][1]
    for line in lines:
        if line != aim_line and (m := _LEVEL.search(line) or _HELD.search(line)):
            return number(m["n"]), line, "", None
    return None


def _scored(note: dict, aim_line: str) -> tuple[float, str, str, None] | None:
    return next(((number(m["n"]), s, "", None) for s in sentences(note) if s != aim_line and (m := _SCORED.search(s))), None)


def _narrowed_by_hint(held: list, low: str) -> list:
    """"My goal weight" is the note that weighs, "the savings goal" the one that saves."""
    for hints, held_by in ((("weigh", "kg"), r"\b(?:kg|lbs?|stone|weigh\w*)\b"), (("sav", "fund"), r"\b(?:sav\w*|fund)\b")):
        if any(h in low for h in hints):
            held = [r for r in held if re.search(held_by, str(r[0].get("content")), re.I)]
    return held


def _goal_in(ctx: Ctx, question: str) -> tuple[dict, str, re.Match, bool] | None:
    """`(note, sentence, match, whether it is a pass mark)` of the goal asked about, or None."""
    marks = bool(_PASS_ASK.search(question))
    pattern = _NEED if marks else _GOAL
    held = [(n, s, m) for n in live(ctx) for s in sentences(n) if (m := pattern.search(s))]
    if not held:
        return None
    held = _narrowed_by_hint(held, question.lower())
    wanted = stems(question) - _GOAL_NOISE
    #: Every other word asked is in the note, or "the car fund" reads the bike's.
    held = [r for r in held if wanted <= stems(str(r[0].get("content")))]
    return (*held[0], marks) if len({r[0]["id"] for r in held}) == 1 or (wanted and held) else None


def _months_to(month: int, today: date) -> int:
    return (month - today.month) % 12


#: "How far" alone is a distance run or driven: a goal is asked by its own words, or by what is still needed for a named thing.
_GOAL_CUE = lazy_compile(r"\b(?:goals?|targets?|aim|fund|sav\w+|weigh\w*|pass\w*|marks?|score|points?|need|more|left|to go|short|on track|hit|reach|there)\b", re.I)
_UNTIL_DAY = lazy_compile(r"\bhow (?:many (?:days|weeks|months|sleeps)|long) (?:is it )?(?:until|till|to)\b", re.I)


class _Goal(NamedTuple):
    """The figures a goal question is worked from."""

    note: dict
    line: str
    found: re.Match
    marks: bool
    unit: str
    mass: bool
    aim: float
    cur: str
    money: bool


def _sign_in(note: dict) -> str:
    """The currency sign the note writes its first signed figure with, or ""."""
    return next((m["cur"] for s in sentences(note) if (m := re.search(AMOUNT, s)) and m["cur"]), "")


def _read_goal(ctx: Ctx, question: str) -> _Goal | None:
    if not (_GOAL_ASK.search(question) and _GOAL_CUE.search(question)) or _UNTIL_DAY.search(question):
        return None
    if not (held := _goal_in(ctx, question)):
        return None
    note, line, found, marks = held
    unit = "" if marks else (found.groupdict().get("unit") or "")
    if unit and unit.rstrip("s") not in ("kg", "lb", "stone", "%"):
        return None  # a distance or a stretch of time to reach is a sum of what was done (`composer_money`)
    mass = unit.rstrip("s") in ("kg", "lb", "stone")
    cur = found["cur"] or _sign_in(note)
    money = not marks and not mass and (bool(cur) or bool(_SAVING.search(f"{note.get('content')} {question}")))
    return _Goal(note, line, found, marks, unit, mass, number(found["n"]), cur, money)


def _say_no_level(g: _Goal) -> Reply:
    if g.money:
        return reply(f"Your savings goal is {said(g.aim, g.cur)}, but no note says how much you have saved.", (g.note, g.line))
    return reply(f"Your goal is {said(g.aim, g.cur)}{' ' + g.unit if g.unit else ''}, but no note says where you are now.", (g.note, g.line))


def _say_marks(g: _Goal, now: float, left: float, cited: list) -> Reply:
    out_of = f" out of {g.found['of']}" if g.found["of"] else ""
    if left <= 0:
        return reply(f"**No more needed**: you scored {said(now)} and need {said(g.aim)}{out_of}.", *cited)
    return reply(f"**{said(left)} more**: you need {said(g.aim)}{out_of} and scored {said(now)} last time.", *cited)


def _say_savings(question: str, g: _Goal, now: float, left: float, cited: list) -> Reply:
    if left <= 0:
        return reply(f"You have reached your {said(g.aim, g.cur)} savings goal, with {said(now, g.cur)} saved.", *cited)
    what = "savings goal" if _SAVING.search(g.line) or _SAVING.search(str(g.note.get("content"))) or _SAVING.search(question) else "goal"
    return reply(f"You are {said(left, g.cur)} short of your {said(g.aim, g.cur)} {what}, with {said(now, g.cur)} saved.", *cited)


def _say_measure(g: _Goal, now: float, left: float, when: str, cited: list) -> Reply:
    tail = f" {g.unit}" if g.unit else ""
    if left <= 0:
        return reply(f"You have reached your goal of {said(g.aim)}{tail}: {said(now)}{tail}{when}.", *cited)
    return reply(f"**{said(left)}{tail} to go**: {said(now)}{tail}{when}, against a goal of {said(g.aim)}{tail}.", *cited)


def goal(ctx: Ctx, question: str) -> Reply | None:
    if not (g := _read_goal(ctx, question)):
        return None
    level = _scored(g.note, g.line) if g.marks else _level(g.note, g.line, g.mass, ctx.now.date())
    if level is None:
        return _say_no_level(g)
    now, now_line, when, began = level
    cited = [(g.note, now_line)] + ([(g.note, g.line)] if g.line != now_line else [])
    down = began is not None and g.aim < began or (g.mass and began is None and g.aim < now)
    left = now - g.aim if down else g.aim - now
    if g.marks:
        return _say_marks(g, now, left, cited)
    if _BY_ASK.match(question) and not g.mass:
        return _by(ctx, question, g.note, g.cur, g.aim, now, cited)
    if g.money:
        return _say_savings(question, g, now, left, cited)
    return _say_measure(g, now, left, when, cited)


def _by(ctx: Ctx, question: str, note: dict, cur: str, aim: float, now: float, cited: list) -> Reply | None:
    """"Will I hit it by June" at the amount the note says goes in: yes or no, with what it reaches."""
    today = ctx.now.date()
    rate = next(((s, m) for s in sentences(note) if (m := _RATE.search(s))), None)
    if now >= aim:
        return reply(f"**Yes**, you are already at {said(now, cur)} of {said(aim, cur)}.", *cited)
    if not rate:
        return reply(f"You are {said(aim - now, cur)} short of {said(aim, cur)}, and no note says how much you add each month.", *cited)
    step, per = number(rate[1]["n"]), rate[1]["per"].lower()
    cited = [*cited, (note, rate[0])]
    month = _BY_MONTH.search(question) or _BY_MONTH.search(str(note.get("content")))
    if not month:
        count = math.ceil((aim - now) / step)
        return reply(f"At {said(step, cur)} a {per} you get to {said(aim, cur)} in about {count} {per}s, from {said(now, cur)} now.", *cited)
    target = _month(month["m"])
    months = _months_to(target, today)
    paid = months if per == "month" else months * 52 // 12
    reach = now + step * paid
    name = MONTHS[target - 1]
    working = f"{said(now, cur)} + {paid} × {said(step, cur)} is about {said(reach, cur)} by {name}"
    if reach >= aim:
        return reply(f"**Yes**: {working}, enough for {said(aim, cur)}.", *cited)
    need = f" You would need about {said(math.ceil((aim - now) / paid), cur)} a {per}." if paid else ""
    return reply(f"**No**: {working}, {said(aim - reach, cur)} short of {said(aim, cur)}.{need}", *cited)


# --- a series of results kept in one note ------------------------------------------------------------------

_CHANGE_ASK = lazy_compile(
    r"\bhow (?:much|many|far)\b.*\b(?:faster|quicker|slower|better|worse|heavier|lighter|improv\w*|taken off|lost|gained|dropped|changed)\b"
    r"|\b(?:did|have|am|was|is|are)\b.*\b(?:faster|quicker|slower|better|worse|improv\w*|heavier|lighter)\b"
    r"|\b(?:what'?s|what is|how has) .*\b(?:change|changed|improv\w*)\b", re.I)
_CLOCK = lazy_compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_TIMED = lazy_compile(r"\b\d+(?:\.\d+)? ?(?:seconds?|secs?|minutes?|mins?|hours?)\b", re.I)
_MEASURED = lazy_compile(r"(?<![\d:.])(?P<v>\d+(?:\.\d+)?) ?(?P<unit>kg|lbs?|stone|km|miles|reps|points|marks|%)(?![\w])", re.I)
_DISTANCE = lazy_compile(r"\b\d+(?:\.\d+)? ?(?:km|k|m|metres?|miles?|lengths)\b", re.I)
_SCORE = lazy_compile(r"\b(?:score[d]?|got|mock|test|paper)\b\D{0,12}?(?P<v>\d+)\b(?! ?(?:kg|km|am|pm|[A-Z]))", re.I)
_LAST = lazy_compile(r"\b(?:last|previous|before)\b", re.I)
_VERB_FORMS = {"ran": "run", "swam": "swim", "rode": "ride", "lifted": "lift", "swimming": "swim", "running": "run", "runs": "run", "swims": "swim"}
_CHANGE_NOISE = noise(
    "much many far faster quicker slower better worse heavier lighter improved improvement improving improve taken off lost gained dropped changed change "
    "time times did do have am than one been get got last previous before since start lately recently result results week month year ago one how has at")


def _value(sentence: str) -> tuple[str, float, str] | None:
    """`(as written, figure, kind)` of one dated result: a time, a measure or a score."""
    body = _DAY_AT.sub(" ", sentence)
    if m := _CLOCK.search(body):
        parts = [int(p) for p in m.group(0).split(":")]
        return m.group(0), float(sum(p * 60 ** i for i, p in enumerate(reversed(parts)))), "time"
    if m := _TIMED.search(body):
        got = next((x for x in recognise.measures(m.group(0)) if x[0] == "time"), None)
        if got:
            return m.group(0), got[1], "time"
    if m := _MEASURED.search(body):
        return m.group(0), float(m["v"]), m["unit"].lower().rstrip("s")
    if m := _SCORE.search(body):
        return m["v"], float(m["v"]), "score"
    return None


def _series(note: dict, today: date) -> list[tuple[date, str, float, str, str]]:
    """`(day, value as written, figure, kind, sentence)` of the note's dated results of one kind, oldest first."""
    rows = []
    for sentence in sentences(note):
        found = list(_DAY_AT.finditer(sentence))
        if len(found) == 1 and (day := _past_day(found[0], today)) and (value := _value(sentence)):
            rows.append((day, *value, sentence))
    kinds = [r[3] for r in rows]
    rows = [r for r in rows if r[3] == max(set(kinds), key=kinds.count)] if rows else []
    return sorted(rows, key=lambda r: r[0]) if len(rows) > 1 else []


def _span(value: float, kind: str) -> str:
    if kind != "time":
        return f"{said(value)}" if kind == "score" else f"{said(value)} {kind}"
    minutes, seconds = divmod(int(round(value)), 60)
    return " ".join(p for p in (f"{minutes} min" if minutes else "", f"{seconds} s" if seconds or not minutes else "") if p)


_KINDS_ASKED = ((r"\b(?:faster|quicker|slower)\b", ("time",)), (r"\b(?:heavier|lighter)\b", ("kg", "lb", "stone")))


def _plain_verbs(text: str) -> str:
    return " ".join(_VERB_FORMS.get(w, w) for w in re.findall(r"[a-z0-9']+", text))


def _series_asked(ctx: Ctx, question: str, words: str) -> tuple[dict, list] | None:
    """The note and dated results the change is asked of, or None."""
    low = question.lower()
    #: "Heavier than last month" is two stretches compared (`composer_money`), not one series.
    if not _CHANGE_ASK.search(question) or not re.search(r"\b(?:i|my|me)\b", low) or re.search(r"\bthan (?:last|the previous) (?:week|month|year)\b", low):
        return None
    wanted = stems(words) - _CHANGE_NOISE
    held = [(n, rows) for n in live(ctx) if (rows := _series(n, ctx.now.date()))]
    if wanted:
        #: "Ran" in the note is the "run" asked about.
        read = [{**n, "content": _plain_verbs(str(n.get("content")).lower())} for n, _r in held]
        #: Every other word asked is in the note, or "better to pay off the card" reads a running log.
        read = [plain for plain in read if wanted <= stems(plain["content"])]
        top = best(read, wanted)
        held = [(n, rows) for n, rows in held if top and n["id"] == top["id"]]
    elif not _LAST.search(low):
        return None  # "how much better is it" names nothing
    return held[0] if held else None


def _direction(kind: str, up: bool) -> str:
    if kind == "time":
        return "slower" if up else "faster"
    if kind == "score":
        return "better" if up else "worse"
    return "up" if up else "down"


def _yes_or_no(low: str, kind: str, word: str) -> str | None:
    """"Yes" or "No" where the question put it as one ("did I run faster"), else None."""
    asked = re.search(r"\b(faster|quicker|slower|better|worse|heavier|lighter)\b", low)
    if not (asked and re.match(r"(?:did|have|am|was|is|are)\b", low)):
        return None
    good = {"faster": "faster", "quicker": "faster", "slower": "slower", "better": "better" if kind == "score" else "faster", "worse": "worse" if kind == "score" else "slower",
            "heavier": "up", "lighter": "down"}[asked[1]]
    return "Yes" if good == word else "No"


def change(ctx: Ctx, question: str) -> Reply | None:
    low = question.lower()
    words = _plain_verbs(low)
    if not (held := _series_asked(ctx, question, words)):
        return None
    note, rows = held
    first, latest = rows[-2 if _LAST.search(low) else 0], rows[-1]
    kind = latest[3]
    asked_kinds = next((kinds for words_, kinds in _KINDS_ASKED if re.search(words_, low)), None)
    if asked_kinds and kind not in asked_kinds:
        return None  # "heavier" is no question for a log of times
    gap = abs(latest[2] - first[2])
    today = ctx.now.date()
    length = _DISTANCE.search(latest[4])
    now = f"{latest[1]}{f' for {length.group(0)}' if length and length.group(0) != latest[1] else ''} on {day_said(latest[0], today)}"
    then = f"{first[1]} on {day_said(first[0], today)}"
    cited = [(note, latest[4]), (note, first[4])]
    if not gap:
        return reply(f"No change: {now}, and {then}.", *cited)
    word = _direction(kind, latest[2] > first[2])
    if lead := _yes_or_no(low, kind, word):
        thing = next((w for w in re.findall(r"[a-z]+", words) if w in ("run", "swim", "ride", "row", "walk", "lift")), "result")
        return reply(f"{lead}, your latest {thing} was {word}: {now}, against {then} ({_span(gap, kind)}).", *cited)
    return reply(f"**{_span(gap, kind)} {word}**: {then}, {now}.", *cited)


# --- a figure or a day that changes ------------------------------------------------------------------------

_PRICE_ASK = lazy_compile(r"^(?:and )?(?:how much|what(?:'?s| is| will| are| would)?)\b(?!.*\b(?:spent|spend|total|owes?)\b)", re.I)
_TO_FIGURE = lazy_compile(
    rf"\b(?:goes|going|go|gone|rises?|rising|increas\w*|drops?|dropping|falls?|chang\w*|moves?)(?: up| down)? to {AMOUNT}(?P<rate> (?:a|per|each) \w+)?"
    rf"[^.]*?\b(?:from|on|starting)\b (?:the )?{_DAY}", re.I)
_STANDS = lazy_compile(rf"\b(?:is|are|at|costs?)\b[\s:]*{AMOUNT}(?P<rate> (?:a|per|each) \w+)?", re.I)
_WHEN_ASK = lazy_compile(r"^(?:and )?(?:when(?:'?s| is| does| will| do| are)|what (?:day|date)(?: is| does| will)?)\b", re.I)
_MOVED = lazy_compile(r"\b(?:moved|postponed|rescheduled|pushed back|brought forward|put back|delayed)\b", re.I)
_NEW_DAY = lazy_compile(rf"\b(?:to|now|it is|it'?s)\s+(?:now\s+|be\s+)?(?:on\s+)?(?:\w+day,? )?{_DAY}(?P<at> at [\d:.]+ ?(?:am|pm)?)?", re.I)
_OLD_DAY = lazy_compile(rf"\b(?:from|not)\s+(?:the )?{_DAY}", re.I)
_CHANGE_STOP = noise("much cost costs paying pay will be going now what when is are does do the my our open opens opening day date price fee bill next rate")
_ASKED_MONTH = lazy_compile(rf"\bin (?P<m>{MONTH_ANY})\b", re.I)


def _stated_change(notes: list[dict], wanted: set, today: date) -> tuple[dict, str, re.Match, date] | None:
    """The newest note that says the asked figure goes to another from a day."""
    return next(((n, s, m, day) for n in notes for s in sentences(n)
                 if (m := _TO_FIGURE.search(s)) and (day := _ahead_day(m, today)) and wanted <= stems(f"{title(n)} {s}")), None)


def _standing_figure(notes: list[dict], wanted: set, changed: dict) -> tuple[dict, str, re.Match] | None:
    """What another note says the figure is, before the change."""
    return next(((n, s, m) for n in notes for s in sentences(n) if n["id"] != changed["id"] and (m := _STANDS.search(s)) and wanted <= stems(f"{title(n)} {s}")), None)


def _say_in_month(month: int, day: date, today: date, new: str, was: str, cited: list) -> Reply | None:
    """"In April": the figure of that month; None when it is the old one and no note says what that is."""
    when = date(today.year + (month < today.month), month, 1)
    if when >= day.replace(day=1):
        return reply(f"**{new}** in {MONTHS[when.month - 1]}: it changes on {day_said(day, today)}.", *cited)
    return reply(f"**{was}** in {MONTHS[when.month - 1]}: it only changes to {new} on {day_said(day, today)}.", *cited) if was else None


def _say_as_of_today(day: date, today: date, new: str, was: str, cited: list) -> Reply:
    start = day_said(day, today)
    if day <= today:
        return reply(f"**{new}**, since {start}{f' (it was {was})' if was else ''}.", *cited)
    return reply(f"**{was}** now, changing to **{new}** from {start}.", *cited) if was else reply(f"**{new}** from {start}.", *cited)


def figure_changed(ctx: Ctx, question: str) -> Reply | None:
    """"How much is my rent" where a note says it changes from a day: what it is then, or now and the change to come."""
    if not _PRICE_ASK.match(question):
        return None
    month = _ASKED_MONTH.search(question)
    wanted = stems(_ASKED_MONTH.sub(" ", question)) - _CHANGE_STOP
    if not wanted:
        return None
    today = ctx.now.date()
    notes = live(ctx)
    if not (change_said := _stated_change(notes, wanted, today)):
        return None
    note, line, found, day = change_said
    old = _standing_figure(notes, wanted, note)
    cur, rate = found["cur"] or "", found["rate"] or (old[2]["rate"] if old else "") or ""
    new = f"{said(number(found['n']), cur)}{rate}"
    was = f"{said(number(old[2]['n']), old[2]['cur'] or cur)}{old[2]['rate'] or rate}" if old else ""
    cited = [(note, line)] + ([(old[0], old[1])] if old else [])
    if month:
        return _say_in_month(_month(month["m"]), day, today, new, was, cited)
    return _say_as_of_today(day, today, new, was, cited)


def day_moved(ctx: Ctx, question: str) -> Reply | None:
    """"When is it now" where a note says it moved: the new day, and the one it had."""
    if not _WHEN_ASK.match(question):
        return None
    wanted = stems(question) - _CHANGE_STOP
    if not wanted:
        return None
    for note in live(ctx):  # newest first
        for line in sentences(note):
            #: "Moved: it is now 12 January" leans on the title and the line before it for its subject.
            if wanted <= stems(f"{title(note)} {line}") and (_MOVED.search(line) or _MOVED.search(title(note))) and (new := _NEW_DAY.search(line)):
                old = _OLD_DAY.search(line)
                was = f", moved from {old['d']} {MONTHS[_month(old['m']) - 1]}" if old else ", moved"
                return reply(f"**{new['d']} {MONTHS[_month(new['m']) - 1]}{new['at'] or ''}**{was}.", (note, line))
    return None


_READERS = (day_moved, figure_changed, goal, change, *composer_worked_sums.READERS)
#: The cheap test before the notes are loaded: a question none of the readers could take.
_ASKS = lazy_compile(
    r"^(?:and |so )?what (?:did|have) (?:i|we) (?:get|got|give|gave|given|buy|bought)\b|\b(?:how (?:much|many|far|close|near|long)|when|what (?:day|date)|goal|target|total|altogether|in all|add up|come to|owes?|owed|owing|half|halve\w*|double\w*|triple|treble"
    r"|faster|quicker|slower|better|worse|heavier|lighter|improv\w*|on track|each|per (?:head|person)|split|nights|recipe|costs?|for (?:\d+|two|three|four|five|six)|what(?:'?s| is| will)\b(?=.*\b(?:rent|fees?|price|cost|bills?|charge|rate|subscriptions?|premium|fare|paying|outgoings|chang\w*)\b)|(?:will|can|am|are) (?:i|we)|bills|outgoings|direct debits|standing orders|(?:every|each|a|per) month)\b", re.I)


def asks(question: str) -> bool:
    return bool(_ASKS.search(question or ""))


def answer(ctx: Ctx) -> Reply | None:
    #: As typed, then as the talk before reads it: "double it" is "double mum's soup", "and mum?" what mum was given.
    said = dict.fromkeys(" ".join(q.split()).rstrip(" ?!.") for q in (ctx.asked, ctx.question) if q)
    return next((out for text in said if asks(text) for reader in _READERS if (out := reader(ctx, text))), None)
