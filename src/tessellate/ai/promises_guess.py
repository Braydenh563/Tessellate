"""A guess about how something will turn out: "I reckon this takes 5 weeks", "I bet it rains Saturday".

`ai/promises_read.py` hands each sentence here; Promises asks, once its day has passed, how it turned out. Errs on
the side of saying nothing, like `ai/promises_doubt.py`. A guess is the writer's own (not "Sam thinks"), has doubt or
a wager in it (a bare "we will finish" is a plan), is about what has not happened, and names a day or a length of
time: with neither there is no day to ask on, and none is invented.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from tessellate.ai import recognise
from tessellate.core.calendar_words import MONTH_ALT_LOWER, MONTHS_LOWER

_I = re.IGNORECASE


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, _I)


#: One pass over a note before it is split: a note with none of these holds no guess.
WORTH = _rx(
    r"\b(?:reckon(?:ing)?|bet|betting|think|guess(?:ing)?|suspect(?:ing)?|expect|imagine|doubt|estimat(?:e|ing)|figure|predict(?:ing)?|prediction|"
    r"probably|likely|odds|chances|should|wager|money|give it|i[’']d say|quid|tenner|fiver|bucks|pounds|dollars|euros)\b|[£$€]\d"
)

#: "5 quid says it snows": a stake that does the saying is the writer's own wager, not somebody's word.
_STAKE = r"(?:[£$€] ?\d+|\b(?:\d+|a|one|five|ten) (?:quid|pounds|bucks|dollars|euros|tenner|fiver)|\ba (?:tenner|fiver)) (?:says|that)\b"
_STAKED = _rx(_STAKE)
#: A wager or a named prediction: any clause after it can be marked.
_WAGER = _rx(
    r"\bI(?:'d|’d|'ll|’ll| would| will)? (?:bet|wager)\b(?! (?:[£$€\d]|on\b))|\bI(?:'m|’m| am) betting\b|\bmy (?:bet|prediction|guess|estimate)\b"
    r"|\bmy money(?:'s|’s| is) on\b|\bI predict\b|^(?:prediction|guess|bet)\s*:|^bet (?=(?:it|they|he|she|we|that|the)\b)|" + _STAKE
)
#: A dare, not a guess: a wager on what the listener can or will do.
_DARE = _rx(r"\bbet (?:that )?you (?:can(?:['’]?t|not)?|could(?:n['’]?t)?|won['’]?t|wouldn['’]?t|daren['’]?t|dare)\b")
#: Words of doubt: what follows must still look ahead.
#: The subject may be left off a first word: "Reckon it'll be a month".
_THINK = _rx(
    r"^(?:reckon(?:ing)?|(?:I )?guessing|betting)\b|\bI(?:'m|’m| am) (?:guessing|reckoning|estimating|predicting|suspecting)\b|"
    r"\bI(?: also| still| really| do)? (?:reckon|think|guess|suspect|expect(?! you\b)|imagine|doubt|estimate|figure)\b|\bI(?:'d|’d| would) (?:say|guess)\b"
    r"|\b(?:odds are|chances are|I give it)\b"
)
_LIKELY = _rx(r"\b(?:probably|likely)\b")
#: An estimate with no other doubt word: "this should take a week".
_SHOULD = _rx(r"\bshould(?:n't|n’t| not)? (?:only )?(?:take|cost|last|be (?:done|ready|finished|complete))\b")
_AHEAD = _rx(
    r"\b(?:will|won['’]t|going to|gonna|likely to|takes?|costs?|needs?)\b|['’]ll\b|\b(?:before|by) |\b(?:rains|snows|wins|loses|arrives|comes|gets|passes|fails|dries|sells)\b"
)
#: "I'll", "we will", "probably going to": the writer's own doing, which is a plan unless it is about how it turns out.
_ADVERBS = r"(?: (?:probably|likely|definitely|also|just|then|most|still))*"
_OWN = _rx(
    rf"(?:\b(?:I|we)(?:{_ADVERBS} (?:will|should)|'ll|’ll|(?:'m|’m| am|'re|’re| are){_ADVERBS} (?:going to|gonna|likely to))"
    rf"|^(?:(?:most )?(?:probably|likely) )?(?:going to|gonna)){_ADVERBS} (?P<verb>[a-z]+)\b"
)
_OUTCOMES = frozenset("finish be take cost need get pass fail win lose end run make miss manage reach hit find hear sell".split())

#: Nobody's guess, or not one: a question, a condition, a wish.
_NOT = _rx(
    r"\?|^(?:if|when|maybe|perhaps|what if|could|would|does|do you|will)\b|\b(?:if|unless|whether|hope|hoping|hopefully|wish|wonder|wondering|"
    r"love it|want|fingers crossed|recipe)\b"
    #: An estimate that is a document, not a guess.
    r"|\bmy estimate(?:'s|’s| is)? (?:attached|enclosed|due|below|above)\b"
)
#: Already happened, or about now.
_PAST = _rx(
    r"\b(?:was|were|did|had|thought|reckoned|guessed|bet it'd|yesterday|last (?:week|month|year|night))\b|\byou(?:'re|’re| are| must)\b"
)
#: Somebody else's word. "I think" is the writer's; "Sam thinks", "she said" and "Priya's guess" are not.
_THEIRS = _rx(
    r"\b(?:says|said|thinks|reckons|bets|believes|predicts|guesses|expects|suspects|reckoned|told|wrote|according to|forecast(?:s|ers)?)\b"
    r"|\b[a-z]+['’]s (?:guess|bet|prediction|estimate|view)\b"
)
_QUOTED = re.compile(r"[\"“][^\"”]*[\"”]")

_WORDS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)} | {"a": 1, "an": 1, "a couple of": 2, "a few": 3}
_COUNT = r"(?P<n>\d{1,3}|a couple of|a few|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
#: What leads to a length of time: the thing taking it, or the guess being the length itself ("my estimate is 3 weeks").
_LEADS = r"(?:takes?|taking|lasts?|needs?|give it|within|should be|(?:'ll|’ll| will) (?:only )?be|my (?:guess|estimate|bet|prediction)(?:'s|’s| is))"
_SPAN = _rx(
    r"(?:\b|(?<=['’ ]))" + _LEADS + r"\b[^,.;]{0,30}?\b" + _COUNT + r"[- ](?P<unit>minute|hour|day|week|fortnight|month|year)s?\b"
    r"|\b(?:a|an) " + _COUNT.replace("?P<n>", "?P<n2>") + r"[- ](?P<unit2>day|week|month|year)[- ]job\b"
)
_DAYS_IN = {"minute": 0, "hour": 0, "day": 1, "week": 7, "fortnight": 14}
_PERIOD = _rx(r"\b(?P<which>this|next) (?P<unit>week|month|year)\b")
_MONTH = _rx(rf"\b(?P<how>by|in|before) (?P<month>{MONTH_ALT_LOWER})\b(?! \d)")
_YEAR = _rx(r"\bin (?P<year>20\d\d)\b")


def _end_of(year: int, month: int) -> date:
    year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    return date(year, month, calendar.monthrange(year, month)[1])


def _later(start: date, n: int, unit: str) -> date:
    if unit in _DAYS_IN:
        return start + timedelta(days=n * _DAYS_IN[unit])
    months = start.month - 1 + n * (12 if unit == "year" else 1)
    year, month = start.year + months // 12, months % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


#: "2 weeks after Friday", "a month, starting in June": the length runs from the day named, not from the writing.
_FROM = _rx(r"\b(?:after|from|starting(?: on| in)?)\b(?P<rest>[^,.;]+)")


#: "2 weeks after Friday", "a month, starting in June": the length runs from the day named, not from the writing.
_FROM = _rx(r"\b(?:after|from|starting)\b(?P<rest>[^,.;]+)")


def when(sentence: str, written: datetime) -> date | None:
    """The day a guess can be marked: the day it names, else the end of the span it gives from when it was written."""
    span = _SPAN.search(sentence)
    if span and (anchor := _FROM.search(sentence)):
        month = next((i for i, word in enumerate(MONTHS_LOWER, 1) if re.search(rf"\bin {word}\b", anchor.group("rest"), _I)), None)
        begins = date(written.year + (month < written.month), month, 1) if month else _named(anchor.group("rest"), written)
        if begins is not None:
            return _spanned(span, begins)
    named = _named(sentence, written)
    if named is not None or not span:
        return named
    return _spanned(span, written.date())


def _spanned(m: re.Match[str], start: date) -> date:
    n = (m.group("n") or m.group("n2")).lower()
    return _later(start, int(n) if n.isdigit() else _WORDS[n], (m.group("unit") or m.group("unit2")).lower())


def _named(sentence: str, written: datetime) -> date | None:
    """The day or period the words name, on or after the writing."""
    start = written.date()
    if m := _MONTH.search(sentence):
        month = MONTHS_LOWER.index(m.group("month").lower()) + 1
        if m.group("how").lower() == "in":
            return _end_of(start.year + (month < start.month), month)
        return date(start.year + (month <= start.month), month, 1)
    if m := _PERIOD.search(sentence):
        ahead = m.group("which").lower() == "next"
        unit = m.group("unit").lower()
        if unit == "week":
            return start + timedelta(days=6 - start.weekday() + 7 * ahead)
        if unit == "month":
            return _end_of(start.year, start.month + ahead)
        return date(start.year + ahead, 12, 31)
    if m := _YEAR.search(sentence):
        year = int(m.group("year"))
        return date(year, 12, 31) if year >= start.year else None
    for _from, _to, phrase in recognise.find(sentence):
        said = recognise.resolve(phrase, written)
        if said is not None and said.date() >= start:
            #: A weekend is asked about after its Sunday, not on it.
            return said.date() + timedelta(days=said.weekday() == 5 and "weekend" in phrase.lower())
    return None


def _doubted(sentence: str) -> bool:
    """Whether it is put as a guess about what is ahead, and is more than the writer's own plan."""
    if _WAGER.search(sentence):
        return not _DARE.search(sentence)
    if not (_SHOULD.search(sentence) or ((_THINK.search(sentence) or _LIKELY.search(sentence)) and _AHEAD.search(sentence))):
        return False
    own = _OWN.search(sentence)
    if own and own.group("verb").lower() not in _OUTCOMES:
        return False
    return not re.search(r"\b(?:you|we) should\b", sentence, _I)


def read(sentence: str, written: datetime) -> date | None:
    """The day to ask how `sentence` turned out, or None when it is no guess."""
    #: Most sentences hold none of the cues: they are not read four more times to find that out.
    if not WORTH.search(sentence):
        return None
    said = _QUOTED.sub(" ", sentence)
    if _NOT.search(said) or _PAST.search(said) or _THEIRS.search(_STAKED.sub(" ", said)) or not _doubted(said):
        return None
    return when(said, written)
