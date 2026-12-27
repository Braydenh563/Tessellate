"""What needs no model and no note: more arithmetic, dates, word counts and a
small study glossary (INBOX 1351).

`utilities.py` already answers a sum, a unit, the time, a plain "15% of 240",
the mean of a list. This adds the next rung of what a student asks:

- percentages the other way round and the change between two ("what percent
  is 30 of 120", "percentage change from 80 to 100"), a price after a discount
  or a rise ("20% off 80", "add 15% to 50"), a tip and a split;
- the mark still needed ("I have 65 on coursework worth 40%, what do I need on
  the exam to get 50 overall");
- date arithmetic ("what day is 3 weeks from friday", "100 days ago", "days
  between 1 november and 25 december");
- word counts of a named note or of pasted text;
- `define X` for a study term the notes do not hold, from `data/study_terms.json`
  (the person's own notes always come first).

Every answer is worked here by rule and says how the question was read. The
numbers are ours; the only words are the app's (the composer's `computed` kind).
"""

from __future__ import annotations

import functools
import json
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path

from tessellate.ai import arithmetic, realise, recognise, study, utilities
from tessellate.ai import recognise_questions
from tessellate.ai.utilities import NUMBER
from tessellate.core import cjk
from tessellate.core.calendar_words import WEEKDAYS
from tessellate.ai import composer_compose as compose
from tessellate.ai.composer_study import Ctx, Reply, topic_notes
from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:so|ok|okay|hey|please|pls|can you|could you|quick question|tell me)[, ]+)*"
_PCT_OF_WHAT = re.compile(rf"{_LEAD}(?:what|how much)(?:'s| is)? (?:percent(?:age)?|%) (?:is |of )?{NUMBER}(?: out)? (?:of|out of|in|over|from) {NUMBER}\W*$|"
                          rf"{_LEAD}(?:what(?:'s| is) )?{NUMBER} (?:out of|over|/) {NUMBER} (?:as|is what|in) (?:a )?(?:percent(?:age)?|%)\W*$|"
                          rf"{_LEAD}(?:what )?percent(?:age)? (?:is|was) {NUMBER} (?:of|out of|over) {NUMBER}\W*$|"
                          rf"{_LEAD}{NUMBER}\s*/\s*{NUMBER} as a (?:percent(?:age)?|%)\W*$", re.I)
_PCT_CHANGE = re.compile(rf"{_LEAD}(?:what(?:'s| is) )?(?:the )?(?:percent(?:age)?|%)(?: (?:change|increase|decrease|difference|rise|drop|growth))? (?:change )?(?:from|between) {NUMBER} (?:to|and) {NUMBER}\W*$|"
                         rf"{_LEAD}(?:how much)? (?:percent(?:age)? )?(?:did|has|have) .{{0,30}}?(?:go|gone|grow|grown|rise|risen|fall|fallen|drop|dropped|change|changed|increase|increased|decrease|decreased) from {NUMBER} to {NUMBER}\W*$", re.I)
_DISCOUNT = lazy_compile(rf"{_LEAD}(?:what(?:'s| is) )?(?:{NUMBER}\s*%\s*(?:off|discount(?:ed)?(?: from| on| off)?)\s*(?:of |on |from )?\$?£?€?{NUMBER}|{NUMBER} with (?:a )?{NUMBER}\s*%\s*(?:off|discount)|"
                       rf"\$?£?€?{NUMBER}\s*(?:minus|less|-)\s*{NUMBER}\s*%|(?:take|knock|reduce|discount)\s*{NUMBER}\s*%\s*(?:off|from|of)\s*\$?£?€?{NUMBER})\W*$", re.I)
_RISE = lazy_compile(rf"{_LEAD}(?:what(?:'s| is) )?(?:(?:add|plus|increase|raise)\s*{NUMBER}\s*%\s*(?:to|on|onto)\s*\$?£?€?{NUMBER}|\$?£?€?{NUMBER}\s*(?:plus|\+|with)\s*{NUMBER}\s*%|\$?£?€?{NUMBER} increased by {NUMBER}\s*%|increase \$?£?€?{NUMBER} by {NUMBER}\s*%)\W*$", re.I)
_TIP = lazy_compile(rf"{_LEAD}(?:what(?:'s| is) )?(?:a |the )?{NUMBER}\s*%\s*tip (?:on|for|of)\s*\$?£?€?{NUMBER}\W*$|{_LEAD}tip (?:of )?{NUMBER}\s*%\s*(?:on|for)\s*\$?£?€?{NUMBER}\W*$|{_LEAD}(?:what(?:'s| is) )?(?:the )?tip (?:on|for|of)\s*\$?£?€?{NUMBER}\s*(?:at|with|of)\s*{NUMBER}\s*%\W*$", re.I)
_SPLIT = re.compile(rf"{_LEAD}(?:split|divide|share)\s*\$?£?€?{NUMBER}\s*(?:between|among|by|across|into|over)\s*(\d+)(?: people| ways)?\W*$|{_LEAD}\$?£?€?{NUMBER}\s*(?:split|divided|shared)\s*(?:between|among|by|across)\s*(\d+)(?: people| ways)?\W*$", re.I)
_NEED = re.compile(
    rf"{_LEAD}(?:what|how much|how many|which)\b.*\b(?:need|require|have to (?:get|score|make)|must (?:get|score))\b.*?(?:to (?:get|reach|pass with|score|make|finish with|end with|hit)|for|so that i (?:get|have|end up with))\s*{NUMBER}\s*%?\s*(?:overall|in total|total|for the (?:module|unit|course|class)|in the (?:module|unit|course|class)|final|on average)?"
    rf".*?(?:if|when|given|with|and)\s+(?:i(?:'ve| have| got| scored)?|my\b.*?\bis|so far)?\s*(?:got|scored|have|on|of|is)?\s*{NUMBER}\s*%?\s*(?:so far|already)?.*?(?:worth|weighted|weighting|counts? for|which is|being|is)\s*{NUMBER}\s*%", re.I)

_DAYQ = lazy_compile(
    rf"{_LEAD}what(?:'s| is| was| will be| would be)? (?:the )?(?P<kind>day|date|weekday)\b(?: of the week)?"
    #: A date or day wanted, not a question that merely starts "what date(s) ...": "what dates do I have in
    #: December" asks for the notes' dates (round 3, R3-5).
    rf"(?: is| was| will it be| would it be| will| would| is it going to be)?(?: it| that)?\s*(?:in |on )?(?!\s*(?:do|does|did|have|has|are|am|can|could|i|we|you|there)\b)(?P<rest>.+?)(?:\s+(?:be|fall|land)(?:\s+on)?)?\W*$", re.I)
_UNIT = r"(?:(?:working |work |business |week)days?|workdays|days|weeks|months)"
_WORKED = lazy_compile(r"work|business|weekday", re.I)
_BETWEEN = lazy_compile(rf"{_LEAD}(?:how many |how much )?(?P<unit>{_UNIT}|nights)?\s*(?:are there |is there |have i got |do i have )?(?:between|from)\s+(?P<a>.+?)\s+(?:and|to|until|till)\s+(?P<b>.+?)\W*$", re.I)
_COUNTDOWN = lazy_compile(
    rf"{_LEAD}(?:how (?:many|much) (?P<u>{_UNIT}|sleeps)(?: (?:are there|is there|do i have|have i got|are left|is left|left|to go|remain|remaining))?|how long|(?P<u2>{_UNIT}|sleeps)(?: left| to go)?)"
    r"\s+(?:until|till|'til|before|to|to go until|left until|left till)\s+(?P<d>.+?)\W*$", re.I)
#: "If the deadline is 15 January, how many working days do I have": the day is given with the ask.
_GIVEN_DAY = lazy_compile(rf"{_LEAD}if (?:the |my |our |an? )?[\w' -]{{2,40}}? (?:is|falls)(?: on| due)? (?P<d>.+?),? how many (?P<u>{_UNIT})(?: (?:do|have) (?:i|we)(?: have| got)?| are there| is that)?(?: left| to go)?\W*$", re.I)
_OFFSET_Q = lazy_compile(rf"{_LEAD}(?:what(?:'s| is| was)|when is|when was) (?P<rest>(?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|twelve|a couple of|a few) (?:days?|weeks?|fortnights?|months?|years?) .+?)\W*$", re.I)
_WORDS = lazy_compile(rf"{_LEAD}(?:how many (?:words|characters|letters|sentences)(?: are| is| long)?(?: there)?|what(?:'s| is) the (?:word|character) count|(?:the )?word count|(?:the )?reading time|char(?:acter)? count|how (?:long|big) is(?= (?:this|that|my|the) (?:note|doc(?:ument)?|text|essay|draft|page)\b| [\x22\u201c'])|count (?:the )?words)\s*(?:in|of|for|is|on)?\s*(?P<t>.*)$", re.I)
_QUOTED = lazy_compile(r"[\"“](.+)[\"”]|:\s*(.{12,})$", re.S)
_DEFINE = lazy_compile(
    rf"{_LEAD}(?:define\s+(?P<c>.+)|what does (?P<a>.+?) mean|(?:what(?:'s| is| are) (?:the )?(?:meaning|definition) of|meaning of|definition of)\s+(?P<d>.+)|"
    rf"what(?:'s| is| are) (?:a |an |the )?(?P<b>.+)|what do you mean by (?P<e>.+)|explain (?P<f>.+))$", re.I)


def _n(raw: str) -> float:
    return float(raw.replace(",", ""))


def _said(value: float) -> str:
    return arithmetic.spoken(value) if value == int(value) or abs(value) >= 1e6 else f"{round(value, 2):g}"


def _computed(text: str, read: str) -> Reply:
    #: The person's own "12 november" is said back with its capital, in the
    #: answer and in the note on how it was read (audit 1028 E21).
    return Reply(f"{recognise.proper_days(text)}\n\n_Read as {recognise.proper_days(read)}._")


def _percent(match: re.Match) -> Reply | None:
    a, b = [float(g.replace(",", "")) for g in match.groups() if g][:2]
    if b == 0:
        return Reply("A share of zero is not a number, so there is no percentage to give.")
    return _computed(f"{_said(a)} is {_said(a / b * 100)}% of {_said(b)}.", f"{_said(a)} divided by {_said(b)}, times 100")


def _change(match: re.Match) -> Reply | None:
    a, b = [float(g.replace(",", "")) for g in match.groups() if g][:2]
    if a == 0:
        return Reply("A change from zero has no percentage: there is nothing to measure it against.")
    pct = (b - a) / abs(a) * 100
    word = "an increase" if pct > 0 else "a decrease" if pct < 0 else "no change"
    return _computed(f"From {_said(a)} to {_said(b)} is {word}" + (f" of {_said(abs(pct))}%." if pct else "."), f"({_said(b)} minus {_said(a)}) divided by {_said(a)}, times 100")


def _priced(match: re.Match, up: bool) -> Reply | None:
    nums = [float(g.replace(",", "")) for g in match.groups() if g]
    if len(nums) < 2:
        return None
    text = match.group(0).lower()
    #: Which of the two is the price: the one with the percent sign after it is the rate.
    first, second = nums[0], nums[1]
    rate, price = (first, second) if re.search(rf"{re.escape(str(int(first)) if first == int(first) else str(first))}\s*%", text) and not re.search(rf"{re.escape(str(int(second)) if second == int(second) else str(second))}\s*%", text) else (second, first)
    result = price * (1 + rate / 100) if up else price * (1 - rate / 100)
    amount = price * rate / 100
    word = "plus" if up else "less"
    return _computed(f"{_said(price)} {word} {_said(rate)}% is {_said(result)}.", f"{_said(rate)}% of {_said(price)} is {_said(amount)}, {'added to' if up else 'taken off'} the {_said(price)}")


def _tip(match: re.Match) -> Reply:
    nums = [float(g.replace(",", "")) for g in match.groups() if g]
    rate, bill = nums[0], nums[1]
    if match.lastindex == 6:
        bill, rate = nums[0], nums[1]  # "tip on 60 at 15%": the bill comes first
    tip = bill * rate / 100
    return _computed(f"A {_said(rate)}% tip on {_said(bill)} is {_said(round(tip, 2))}, so {_said(round(bill + tip, 2))} in all.", f"{_said(rate)}% of {_said(bill)}")


def _split(match: re.Match) -> Reply | None:
    groups = [g for g in match.groups() if g]
    total, people = float(groups[0].replace(",", "")), int(groups[1])
    if people < 1:
        return None
    return _computed(f"{_said(total)} split {people} ways is {_said(round(total / people, 2))} each.", f"{_said(total)} divided by {people}")


def _needed(match: re.Match) -> Reply | None:
    target, have, weight = [float(g.replace(",", "")) for g in match.groups() if g][:3]
    if not 0 < weight < 100:
        return None
    rest = 100 - weight
    need = (target - have * weight / 100) / (rest / 100)
    if need > 100:
        text = f"You would need {_said(round(need, 1))}% on the rest, which is more than the 100% available, so {_said(target)} overall is out of reach on those numbers."
    elif need <= 0:
        text = f"You already have {_said(target)} overall, whatever the rest scores: your {_said(have)}% on the {_said(weight)}% already gets there."
    else:
        text = f"You need {_said(round(need, 1))}% on the remaining {_said(rest)}% to finish on {_said(target)}% overall."
    return _computed(text, f"{_said(have)}% on work worth {_said(weight)}%, aiming for {_said(target)}% overall, so ({_said(target)} minus {_said(round(have * weight / 100, 2))}) divided by {_said(rest / 100)}")


# --- dates ------------------------------------------------------------------------------

def _long(day: date) -> str:
    return realise.localised_days(f"{day:%A} {day.day} {day:%B %Y}")


def _resolve(phrase: str, today: date) -> date | None:
    phrase = phrase.strip(" ,.?")
    if not phrase or phrase in ("now", "today", "this day"):
        return today
    got = recognise.resolve(phrase, datetime.combine(today, time(10)))
    return got.date() if got else None


def _offset_reply(moved: dict, today: date) -> Reply:
    n, unit, target = moved["n"], moved["unit"], moved["target"]
    what = f"{n} {unit}{'s' if n != 1 else ''}"
    said, anchor = moved["said"], moved["anchor"]
    own = said in ("ago", "from now", "from today", "hence", "later", "earlier", "in", "away") and not anchor
    when = {"in": "from today", "hence": "from today", "away": "from today", "later": "from today"}.get(said, said) if own else f"{said} {anchor}"
    based = f" ({_long(moved['base'])})" if anchor and anchor.lower() not in ("today", "now") else ""
    verb = "was" if target < today else "is"
    return _computed(f"{what.capitalize()} {when}{based} {verb} {_long(target)}.", f"{what} {'before' if moved['sign'] < 0 else 'after'} {_long(moved['base'])}")


#: "14 March", "March 14th", "14 March 2027": a plain calendar date, whose weekday is asked.
_PLAIN_DATE = lazy_compile(r"^(?:\d{1,2}(?:st|nd|rd|th)?\s+[a-z]{3,9}|[a-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?)(?P<year>,?\s+\d{4})?$", re.I)


def _weekday_of(rest: str, target: date, today: date) -> Reply:
    """"14 March 2027 is a Sunday.", and when the year was not said, which one was assumed (audit E23):
    the sentence does not repeat itself as its own reading."""
    said = f"That {'was' if target < today else 'is'} {_long(target)}."
    if _PLAIN_DATE.match(rest).group("year"):
        return Reply(said)
    return Reply(realise.localised_days(f"{said}\n\n_Read as the {'last' if target < today else 'next'} {realise.say_day(target, today, weekday=False)}._"))


#: "is 14 March 2027 a Sunday", "when is 14 March 2027": the calendar's, not what was written then (audit 1222 c1).
_IS_A_DAY = lazy_compile(r"^\W*(?:(?:is|was|will) (?P<rest>.+?) (?:be )?(?:on )?an? (?P<day>[a-z]+day)|when(?:'s|’s| is| was) (?P<when>.+?))\W*$", re.I)


def _is_a_day(text: str, today: date) -> Reply | None:
    m = _IS_A_DAY.match(text)
    rest = (m["rest"] or m["when"]).strip() if m else ""
    target = _resolve(rest, today) if _PLAIN_DATE.match(rest) else None
    if target is None:
        return None
    said = _weekday_of(rest, target, today)
    if m["when"]:
        return said
    asked = m["day"].capitalize()
    return Reply(f"{'Yes' if WEEKDAYS[target.weekday()] == asked else 'No'}. {said.text}") if asked in WEEKDAYS else None


def _day_question(text: str, today: date) -> Reply | None:
    if said := _is_a_day(text, today):
        return said
    found = _DAYQ.match(text)
    if not found:
        return None
    rest = found["rest"].strip()
    moved = recognise_questions.day_offset(rest, today)
    if moved:
        return _offset_reply(moved, today)
    if rest.lower() in ("it", "today", "now", "this"):
        return None
    target = _resolve(rest, today)
    if target is None:
        return None
    if _PLAIN_DATE.match(rest):
        return _weekday_of(rest, target, today)
    if rest.lower() in ("tomorrow", "yesterday", "tonight"):
        return Reply(f"{rest.capitalize()} {'was' if target < today else 'is'} {_long(target)}.")
    return _computed(f"{rest.capitalize()} {'was' if target < today else 'is'} {_long(target)}.", f"{rest} as {_long(target)}")


def _between(text: str, today: date) -> Reply | None:
    found = _BETWEEN.match(text)
    if not found or not re.search(r"\b(?:days|weeks|months|nights|many|much)\b", text, re.I):
        return None
    a, b = _resolve(found.group("a"), today), _resolve(found.group("b"), today)
    if a is None or b is None:
        return None
    low, high = sorted((a, b))
    unit = (found.group("unit") or "days").lower()
    if _WORKED.match(unit):  # both days are worked, so the first counts too
        low -= timedelta(1)
    words = _gap_words(low, high, unit)
    low = min(a, b)
    return _computed(f"From {_long(low)} to {_long(high)} is {words}.", f"the days from {_long(low)} to {_long(high)}")


def _gap_words(low: date, high: date, unit: str) -> str:
    """The gap between two days in the unit asked: days with their weeks,
    weeks to a decimal, or whole months and the days left over."""
    days = (high - low).days
    if _WORKED.match(unit):
        worked = sum((low + timedelta(n)).weekday() < 5 for n in range(1, days + 1))
        return f"{worked} working day{'s' if worked != 1 else ''} (Monday to Friday, public holidays not taken out)"
    weeks, rest = divmod(days, 7)
    if unit.startswith("week"):
        return f"{days / 7:.1f} weeks ({days} days)"
    if unit == "months":
        months = (high.year - low.year) * 12 + high.month - low.month - (1 if high.day < low.day else 0)
        return f"{months} month{'s' if months != 1 else ''} and {(high - recognise_questions.shift_day(low, months, 'month', 1)).days} days ({days} days)"
    tail = f" ({weeks} week{'s' if weeks != 1 else ''}" + (f" and {rest} day{'s' if rest != 1 else ''}" if rest else "") + ")" if days >= 14 else ""
    return f"{days} day{'s' if days != 1 else ''}{tail}"


def _countdown_words(today: date, target: date, unit: str) -> str:
    low, high = sorted((today, target))
    return _gap_words(low, high, "days" if unit == "sleeps" else unit)


def _countdown(text: str, today: date, mood: compose.Mood) -> Reply | None:
    """"How many days until 12 Dec", "weeks until christmas": the dates are
    read by the recogniser; a subject it does not know (an exam) is left to
    the notes."""
    found = _COUNTDOWN.match(text) or _GIVEN_DAY.match(text)
    if not found:
        return None
    unit = (found.group("u") or found.groupdict().get("u2") or "days").lower()
    target = _resolve(found.group("d"), today)
    if target is None:
        return None
    key = "today" if target == today else "until" if target > today else "until_past"
    words = _countdown_words(today, target, unit)
    line = compose.frame(key, mood, when=_long(target), words=words)
    return _computed(line, f"the days from today to {found.group('d').strip()}")


def _since(text: str, today: date, mood: compose.Mood) -> Reply | None:
    asked = recognise_questions.since_question(text)
    if not asked:
        return None
    unit, phrase = asked
    ago = recognise_questions.days_since(phrase, datetime.combine(today, time(10)))
    if ago is None:
        return None
    target = date.fromordinal(today.toordinal() - ago)
    words = _countdown_words(today, target, unit)
    line = compose.frame("since", mood, when=_long(target), words=words)
    return _computed(line, f"the days from {phrase} to today")


def _offset_question(text: str, today: date) -> Reply | None:
    """"What is 3 weeks before 12 dec": the recogniser's offset, no "day" word needed."""
    found = _OFFSET_Q.match(text)
    moved = recognise_questions.day_offset(found["rest"].strip(), today) if found else None
    return _offset_reply(moved, today) if moved else None


# --- word counts and definitions ---------------------------------------------------------

_READ_TIME = re.compile(rf"{_LEAD}(?:what(?:'s| is) )?(?:the )?reading time (?:for|of) {NUMBER} words\W*$|{_LEAD}how long (?:to read|does it take to read) {NUMBER} words\W*$", re.I)
_AS_DECIMAL = re.compile(rf"{_LEAD}(?:what(?:'s| is) )?{NUMBER}\s*/\s*{NUMBER} (?:as a decimal|in decimals?|as decimal)\W*$", re.I)


def _reading(match: re.Match) -> Reply:
    words = int(float(next(g for g in match.groups() if g).replace(",", "")))
    return _computed(f"{words:,} words take about {utilities.reading_time(words).replace(' read', '') or 'a few seconds'} to read.", f"{words:,} words at {utilities.READING_WPM} words a minute")


def _decimal(match: re.Match) -> Reply | None:
    top, bottom = (float(g.replace(",", "")) for g in match.groups() if g)
    if not bottom:
        return None
    return _computed(f"{_said(top)}/{_said(bottom)} is {round(top / bottom, 6):g} as a decimal.", f"{_said(top)} divided by {_said(bottom)}")


def _pasted_count(text: str, mood: compose.Mood) -> Reply | None:
    quoted = _QUOTED.search(text)
    body = ((quoted.group(1) or quoted.group(2)) if quoted else "") or ""
    if not body.strip():
        return None
    words = cjk.word_count(body)
    return _computed(compose.frame("count_text", mood, words=f"{words} word{'s' if words != 1 else ''}", chars=f"{len(body)} characters",
                                 read=utilities.reading_time(words) or "a few seconds"), "the text you gave")


def _document_count(ctx: Ctx, topic: str) -> Reply | None:
    """"How many words is test-checklist": the live document whose title is the topic (hyphens are spaces), measured as a note is (L-chat-744)."""
    if not callable(ctx.documents_read) or not topic:
        return None
    wanted = study.content_stems(re.sub(r"[-_]+", " ", topic))
    for d in ctx.documents_read():
        title = study.content_stems(re.sub(r"[-_]+", " ", d["title"]))
        if wanted and title and wanted == title:
            counted = utilities.counts(d["content"])
            words = counted["words"]
            read = f", {_read_said(counted['read'])}" if counted["read"] else ""
            label = str(d["title"]).replace("[", "(").replace("]", ")")
            return Reply(f"Your document [**{label}**](#/docs/{d['id']}) has {words} word{'s' if words != 1 else ''}, {counted['chars']} characters{read}.")
    return None


def _note_count(ctx: Ctx, topic: str) -> Reply | None:
    said = _document_count(ctx, topic)
    if said is not None and not any(study.content_stems(re.sub(r"[-_]+", " ", study.title_of(str(n.get("content") or "")))) == study.content_stems(re.sub(r"[-_]+", " ", topic)) for n in ctx.notes):
        return said  # a document titled as asked outranks a note that only mentions the words
    if re.match(r"^(?:my notes|all my notes|everything|the notebook|my notebook)$", topic, re.I) or not topic and not ctx.open_ids:
        return None
    notes = topic_notes(topic, ctx)
    if not notes:
        return None
    body = str(notes[0].get("content") or "")
    stated = _stated_length(notes, topic)
    if stated:
        return stated
    counted = utilities.counts(body)
    sents = len(study.sentences(body))
    words = counted["words"]
    read = f", {_read_said(counted['read'])}" if counted["read"] else ""
    detail = f"{counted['chars']} characters and about {sents} sentence{'s' if sents != 1 else ''}{read}"
    return Reply(compose.frame("count_note", ctx.mood, link=f"[**{study.title_of(body)}**](#/notes/{notes[0]['id']})",
                             words=f"{words} word{'s' if words != 1 else ''}", detail=detail))


#: A length a note gives for a thing ("must be 1500 words"), not the note's own.
_STATED_WORDS = lazy_compile(r"(?<![\w.,])\d[\d,]*\s?(?:k\s)?words\b", re.I)


def _stated_length(notes: list, topic: str) -> Reply | None:
    """"How many words is the essay": the length a note states for the essay
    beats the outline note's own count (L-chat-319); "this note" is counted."""
    if not topic or re.match(r"^(?:this|that|the|my)?\s*(?:note|text|page)$", topic, re.I):
        return None
    asked = set(re.findall(r"[a-z]{3,}", topic.lower())) - {"the", "my", "this", "that", "draft"}
    for note in notes[:3]:
        for sentence in study.sentences(str(note.get("content") or "")):
            found = _STATED_WORDS.search(sentence)
            if found and asked & set(re.findall(r"[a-z]+", sentence.lower())):
                link = f"[**{study.title_of(str(note.get('content') or ''))}**](#/notes/{note['id']})"
                return Reply(f"Your notes say {found.group(0)}, in {link}: {sentence.strip()}")
    return None


def _read_said(compact: str) -> str:
    """The footer's "under a min", "4 min read" and "1.5h read" as a phrase in a sentence: "under a minute",
    "a 4-minute read", "a 1.5-hour read" (R3-37)."""
    if compact.startswith("under"):
        return "under a minute"
    if compact.endswith("h read"):
        return f"a {compact[:-len('h read')]}-hour read"
    return f"a {compact.split(' ')[0]}-minute read"


def _word_count(ctx: Ctx, text: str) -> Reply | None:
    found = _WORDS.match(text)
    if not found:
        return None
    return _pasted_count(text, ctx.mood) or _note_count(ctx, (found.group("t") or "").strip(" .?"))


#: Aliases kept in code, not in `study_terms.json`, so the data file holds no
#: work-marker words (L-chat-243): term -> extra aliases.
_CODE_ALIASES = {"deferral": ("deferred exam",)}


@functools.lru_cache(maxsize=1)
def glossary() -> dict[str, dict]:
    path = Path(__file__).parent / "data" / "study_terms.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    table: dict[str, dict] = {}
    for row in rows:
        table[row["term"].lower()] = row
        for alias in (*row.get("aliases", []), *_CODE_ALIASES.get(row["term"], ())):
            table[alias.lower()] = row
    return table


def _define(ctx: Ctx, text: str) -> Reply | None:
    found = _DEFINE.match(text)
    if not found:
        return None
    term = next((g for g in found.groups() if g), "").strip(" ?.!")
    term = re.sub(r"^(?:a|an|the)\s+", "", term, flags=re.I).strip()
    if not term or len(term.split()) > 4:
        return None
    row = glossary().get(term.lower())
    if row is None:
        return None
    needle = term.lower()
    if any(needle in str(n.get("content") or "").lower() for n in ctx.notes):
        return None
    mood = ctx.mood
    return Reply(compose.head("define", mood, term=f"**{row['term']}**", meaning=row["meaning"]) + "\n\n" + compose.frame("define_src", mood, asked=term))


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.question or "").split())
    if not text or len(text) > 240:
        return None
    today = ctx.now.date()
    for pattern, work in ((_PCT_OF_WHAT, _percent), (_PCT_CHANGE, _change), (_TIP, _tip), (_READ_TIME, _reading), (_AS_DECIMAL, _decimal), (_SPLIT, _split), (_NEED, _needed)):
        found = pattern.match(text)
        if found:
            return work(found)
    found = _DISCOUNT.match(text)
    if found:
        return _priced(found, up=False)
    found = _RISE.match(text)
    if found:
        return _priced(found, up=True)
    return (_word_count(ctx, text) or _day_question(text, today) or _between(text, today) or _countdown(text, today, ctx.mood)
            or _since(text, today, ctx.mood) or _offset_question(text, today) or _define(ctx, text))
