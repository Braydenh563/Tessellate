"""A question about a number the person keeps, answered from `kept_numbers` with no model: "what is dad's blood
pressure", "how has the boiler pressure changed", "my 5k times", "average sleep this month".

Silence is the rule. Every word of the question must be the number's name, an asking word below or a time phrase; one
word left over ("too high", "normal", "why") and the question is another reader's, or the model's. Money is never
answered here: the money reader owns it (`chat_extra.money_events`).

What is said is the arithmetic of what was written, each day linked to its note, and never a judgement of it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from tessellate.ai import kept_numbers, kept_numbers_words, realise, recognise_windows
from tessellate.ai.kept_numbers import Reading, Series
from tessellate.core.lazyre import lazy_compile

#: The words that ask, by what they ask for; the first form named wins.
_FORMS = (
    ("best", frozenset("best pb record".split())),
    ("low", frozenset("lowest smallest least fewest shortest fastest quickest min minimum".split())),
    ("high", frozenset("highest biggest largest most longest slowest max maximum peak".split())),
    ("average", frozenset("average averages averaged mean typically usually normally".split())),
    ("chart", frozenset("chart graph plot draw".split())),
    ("change", frozenset("change changed changes changing going gone been trend trending progress progressing progressed over history falling rising".split())),
    ("list", frozenset("show list all every times readings numbers entries values results".split())),
)
_ASKS = frozenset("what whats what's how hows how's when which is are was were do did does has have tell give latest last current recent".split())
#: Words a question may hold beside its form and the name.
_ALSO = kept_numbers._FILLER | frozenset(
    "s like much many long far fast heavy time value number per any there us many ever written noted kept wrote write log logged am down up with please can could you see "
    "average most track tracking".split())  # fmt: skip
_KNOWN = _ALSO | _ASKS | frozenset().union(*(said for _, said in _FORMS))
_TOKEN = lazy_compile(r"[^\W_]+(?:\.\d+)?(?:['’][^\W\d_]+)?")
#: How a thing is done, not how it went: "how to change the boiler pressure", "how do I check it".
_HOW_TO = lazy_compile(
    r"\bhow\s+(?:to|can|could|should|would|might|must|shall)\b"
    r"|\bhow\s+do(?:es)?\s+(?:i|you|we|one|people)\s+(?:\w+ly\s+)?(?:check|read|take|test|measure|weigh|log|record|note|track|get|keep|write|change|set|show|see|"
    r"graph|chart|plot|draw|list|find|add|tell|know|work|run|swim|ride|make|use)\b", 2)
#: "what did I read", "have you read": the name is what was done, not a number.
_DONE = lazy_compile(r"\b(?:did|do|does|have|has|had)\s+(?:i|you|we|he|she|they)\s+(?:(?:ever|just|already|even)\s+)?([^\W\d_]+)", 2)
#: What the notes say of a thing, not its number: "what did I write about weight", "anything about my sleep".
_NOTED = lazy_compile(
    r"(?<!^what )(?<!^how )\babout\b"
    r"|\bwhat(?:['’]?ve|\s+have|\s+did|\s+do|\s+had)?\s+(?:i|we)\s+(?:(?:ever|already|just|last)\s+)?(?:writ|wrote|not[ei]|say|said|log|jot|record|put|ke[ep])", 2)
#: How far a verb went is a sum over the notes (`composer_sum`), not one reading.
_SUM = lazy_compile(r"\bhow\s+far\s+(?:did|do|does|have|has|had)\b", 2)
#: "what is blood pressure" asks what the thing is. "the", "my", "Dad's" or "now" makes it the number kept.
_WHAT_IS = lazy_compile(r"^\W*what(?:['’]?s|\s+is|\s+are)\s+(?:an?\s+)?(?!an?\b)", 2)
_KEPT_ONE = frozenset("my mine our the his her their its this these now latest current currently today last recent".split())
_WHOSE = lazy_compile(r"[^\W\d_]['’]s?\s|\b[^\W\d_]{3,}(?<!s)s\s+\w", 2)
#: Words that ask for something no reading says.
_ELSEWHERE = kept_numbers_words.ADVICE | frozenset("who whose where why".split())
_MINE = lazy_compile(r"\b(?:my|mine|i|me)\b", 2)
_HOW_MANY = lazy_compile(r"\bhow\s+many\b", 2)
_POSSESSIVE = lazy_compile(r"['’]s?$")
#: As many readings as one answer lists before "And N more".
LISTED = 12
#: Two points are a sentence, not a picture.
CHART_FROM = 3
CHART_ROWS = 200
#: The notes one answer lists under itself, beside the ones it names.
SOURCES = 40
_MOST = frozenset(("most", "recent"))


@dataclass(frozen=True)
class Answer:
    text: str
    #: What `ask-chart.js` draws, or None.
    chart: dict | None
    #: The notes it stands on: {"note_id", "sentence"}.
    rows: list[dict]
    series: Series


@dataclass(frozen=True)
class _Asked:
    form: str
    topic: frozenset[str]
    #: (first day, last day, the words) of the one time named.
    window: tuple[date, date, str] | None


def _elsewhere(text: str, form: str, topic: frozenset[str], window: tuple | None) -> bool:
    """Whether the words are for another reader: what a thing is, a word no reading answers, or what was done."""
    if _ELSEWHERE.intersection(topic) or form == "now" and window is None and _what_it_is(text):
        return True
    done = None if "how" in text.lower() else _DONE.search(text)
    return bool(done) and topic == frozenset(kept_numbers.name_words(done.group(1))) and topic != {"weight"}


def _asked(question: str, today: date) -> _Asked | None:
    """What a question asks for and the words left for the name, or None when it asks nothing this module answers."""
    text = " ".join((question or "").split())
    if not text or len(text) > 160 or any(asked.search(text) for asked in (_HOW_TO, _NOTED, _SUM)):
        return None
    timed = _timed(text, today)
    if timed is None:
        return None
    window, text = timed
    form, topic = _read(text)
    return _Asked(form, topic, window) if form and topic and not _elsewhere(text, form, topic, window) else None


def _what_it_is(text: str) -> bool:
    said = _WHAT_IS.match(text)
    rest = text[said.end():] if said else ""
    return bool(said) and not _KEPT_ONE.intersection(rest.lower().replace("?", " ").split()) and not _WHOSE.search(rest)


def _read(text: str) -> tuple[str, frozenset[str]]:
    """What is asked for ("" for nothing) and the words left over, which should be a name."""
    words = _joined([_POSSESSIVE.sub("", w.lower()) for w in _TOKEN.findall(text)])
    if _MOST <= set(words):
        words.remove("most")  # "most recent" is the latest, not the highest
    form = next((name for name, said in _FORMS if said.intersection(words)), "now" if _ASKS.intersection(words) else "")
    return form, frozenset(t for w in words if w and w not in _KNOWN for t in kept_numbers.name_words(w))


def _joined(words: list[str]) -> list[str]:
    """A distance typed apart is one word: "5 km" is "5km"."""
    out: list[str] = []
    for word in words:
        if out and word in kept_numbers.KILOMETRES and out[-1].replace(".", "").isdigit():
            out[-1] += word
        else:
            out.append(word)
    return out


def _timed(text: str, today: date) -> tuple[tuple[date, date, str] | None, str] | None:
    """The one time a question names and the question without it; None for two (a comparison, or a plan) or one ahead."""
    named = recognise_windows.find(text)
    if not named:
        return None, text
    start, end, phrase = named[0]
    span = recognise_windows.span(phrase, today, "past")
    if span is None or len(named) > 1 or span[0] > today:
        return None
    return (span[0], min(span[1], today), _capital(phrase)), f"{text[:start]} {text[end:]}"


def _capital(phrase: str) -> str:
    """A month or a weekday keeps its capital however it was typed."""
    return " ".join(w.capitalize() if w.lower() in _PROPER else w for w in phrase.split())


_PROPER = frozenset(date(2024, m, 1).strftime(f).lower() for m in range(1, 13) for f in ("%B", "%b")) | frozenset(date(2024, 1, d).strftime(f).lower() for d in range(1, 8) for f in ("%A", "%a"))


def _head(series: Series) -> str:
    """The word the name is a kind of: "pressure" in "Boiler pressure". "How is the boiler" names no number."""
    words = kept_numbers.name_words(series.write_as.lstrip("~"))
    return next((w for w in reversed(words) if w in series.ordinary), series.ordinary[-1])


def _single(words) -> frozenset[str]:  # noqa: ANN001
    """One spelling for "dads", "dad's" and "dad"; "press" keeps its end."""
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words)


def match(kept: list[Series], topic: frozenset[str], *, mine: bool = False) -> Series | None:
    """The one series the words name: all of its name, or a part of it no other shares ("blood pressure", when only
    Dad's is kept). A name two series share is not guessed, and neither is "my": a word left out may be whose it is."""
    kept = [s for s in kept if s.dimension != "money"]
    topic = _single(topic)
    for series in kept:
        names = _single(series.ordinary)
        distance = any(n[0].isdigit() for n in names)
        if names == topic - (kept_numbers.RUN_WORDS if distance else frozenset()):
            return series
    if mine:
        return None
    inside = [s for s in kept if topic < _single(s.ordinary) and _single((_head(s),)) <= topic]
    return inside[0] if len(inside) == 1 else None


# --- saying it ------------------------------------------------------------------------------


def day_words(reading: Reading, today: date, *, link: bool = True) -> str:
    """ "today", "yesterday" or "on Tuesday 15 December", linked to the note it was written in."""
    gap = (today - reading.at.date()).days
    said = {0: "today", 1: "yesterday"}.get(gap) or realise.say_day(reading.at.date(), today)
    said = _linked(said, reading) if link else said
    return said if gap in (0, 1) else f"on {said}"


def _linked(said: str, reading: Reading) -> str:
    return f"[{said}](#/notes/{reading.note_id})"


def _readings(readings: list[Reading], today: date, stretch: str = "") -> str:
    if stretch:  # its days are named already
        return f"{len(readings)} readings"
    return f"{len(readings)} readings since {realise.say_day(readings[0].at.date(), today, weekday=False)}"


def _end_said(series: Series, word: str, reading: Reading, today: date, link: bool) -> str:
    gap = (today - reading.at.date()).days
    day = {0: "today", 1: "yesterday"}.get(gap) or realise.say_day(reading.at.date(), today, weekday=False)
    return f"{word} {series.shown(reading)} ({_linked(day, reading) if link else day})"


def _ends(series: Series, today: date, *, link: bool = True) -> str:
    found, (low, high) = kept_numbers.facts(series), kept_numbers.ends(series)
    return f"{_end_said(series, low, found['low'], today, link)}, {_end_said(series, high, found['high'], today, link)}"


def summary(series: Series, today: date, *, link: bool = True) -> str:
    """The one sentence about a series wherever it is shown: how often, since when, and its two ends."""
    return f"{_readings(series.readings, today)}: {_ends(series, today, link=link)}."


def _now(series: Series, today: date) -> str:
    latest = series.readings[-1]
    return f"**{series.label}** was {series.shown(latest)} {day_words(latest, today)}. {summary(series, today)}"


def _change(series: Series, today: date, stretch: str) -> str:
    first, latest = series.readings[0], series.readings[-1]
    if first.values == latest.values:
        lead = f"**{series.label}**{stretch} was {series.shown(latest)} {day_words(latest, today)}, the same as {day_words(first, today)}."
    else:
        lead = f"**{series.label}**{stretch} went from {series.shown(first)} {day_words(first, today)} to {series.shown(latest)} {day_words(latest, today)}."
    found, words = kept_numbers.facts(series), kept_numbers.ends(series)
    if {found["low"].values, found["high"].values} == {first.values, latest.values}:
        in_turn = words if found["low"].values == first.values else words[::-1]
        return f"{lead} Those are the {in_turn[0]} and {in_turn[1]} of {_readings(series.readings, today, stretch)}."
    return f"{lead} {_readings(series.readings, today, stretch)}: {_ends(series, today)}."


def _list(series: Series, today: date, window: tuple | None) -> str:
    rows = [f"- {day_words(r, today).removeprefix('on ')}: {series.shown(r)}" for r in reversed(series.readings)]
    rows = [line[:3] + line[3].upper() + line[4:] for line in rows]
    asked = f", {window[2]}" if window else ""
    return "\n".join([f"**{series.label}**{asked}:", "", *realise.capped(rows, LISTED)])


def _end(series: Series, form: str, today: date, stretch: str) -> str:
    found, words = kept_numbers.facts(series), kept_numbers.ends(series)
    if form == "best":  # only where the best is the number's own end: a time run against the clock, a weight lifted
        form = "low" if words[0] == "fastest" else "high"
    reading, word = (found["low"], words[0]) if form == "low" else (found["high"], words[1])
    whose = "Your" if series.ordinary[-1][0].isdigit() or words[0] == "fastest" else "The"
    when = day_words(reading, today)
    return f"{whose} {word} **{series.label}**{stretch} is {series.shown(reading)}, {when}, out of {_readings(series.readings, today, stretch)}."


def _average(series: Series, today: date, stretch: str) -> str:
    values = tuple(sum(v) / len(v) for v in zip(*(r.values for r in series.readings), strict=True))
    return f"**{series.label}**{stretch} averages {series.say(values)} over {_readings(series.readings, today, stretch)}: {_ends(series, today)}."


_SLOWER = frozenset(("slowest",))
_FASTER = frozenset(("fastest", "quickest"))


def _form(asked: _Asked, question: str, series: Series) -> str | None:
    """The form this series can answer: "fastest" is the lowest of a time and nothing of a weight; "best" is only a
    clocked time's or a lifted weight's, a best blood pressure being a judgement."""
    words = set(question.lower().split())
    clocked = series.clocked()
    if words & (_SLOWER | _FASTER) and not clocked:
        return None
    if asked.form == "best" and not (clocked or series.dimension == "mass" and "weight" not in series.ordinary):
        return None
    if asked.form == "now" and not asked.window and series.dimension in ("count", "number") and series.unit and _HOW_MANY.search(question):
        return None  # a total, or a day's: the last one written is neither
    return asked.form


def chart(series: Series, *, source: str = "") -> dict | None:
    """The readings as a line `ask-chart.js` draws: one point a reading, its axis around the values and not from nought."""
    rows = series.readings[-CHART_ROWS:]
    if len(rows) < CHART_FROM:
        return None
    size = series.size()
    points = []
    for r in rows:
        point = {"label": r.at.date().isoformat(), "value": round(r.values[0] / size, 3), "text": series.shown(r), "note": r.note_id}
        if len(r.values) > 1 and series.dimension == "pair":
            point["value2"] = round(r.values[1] / size, 3)
        points.append(point)
    return {"title": series.label, "kind": "line", "by": "day", "rows": points, "columns": ["When", series.label], "floor": True,
            "tick": "clock" if series.clocked() else "", "series": series.key, "source": source or f"from {len({r.note_id for r in rows})} notes"}


def topic(question: str, now: datetime) -> frozenset[str]:
    """The words of the name a question asks after, none when it asks after no number: read before the notes are."""
    asked = _asked(question, now.date())
    return asked.topic if asked else frozenset()


def answer(kept: list[Series], question: str, now: datetime) -> Answer | None:
    """The answer to `question`, or None when it is not about one of `kept`."""
    today = now.date()
    asked = _asked(question, today)
    whole = match(kept, asked.topic, mine=bool(_MINE.search(question))) if asked else None
    form = _form(asked, question, whole) if whole else None
    if form is None:
        return None
    series, form = _within(whole, form, asked.window) if asked.window else (whole, form)
    text = _say(series, form, today, asked.window)
    drawn = chart(series) if form in ("chart", "change", "list") else None
    stands_on = _shown_for(series) if form not in ("now", "one", "none") else series.readings[-1:]
    return Answer(text, drawn, [{"note_id": r.note_id, "sentence": r.words} for r in _each_note(stands_on)], whole)


def _within(series: Series, form: str, window: tuple) -> tuple[Series, str]:
    """The series over the days asked about, and what can be said of so many readings."""
    first, last, _said = window
    inside = [r for r in series.readings if first <= r.at.date() <= last]
    if not inside:
        return series, "none"
    return series.of(inside), "one" if len(inside) == 1 else "list" if form == "now" else form


def _for(said: str) -> str:
    """ "in March", "this week", "last night" as typed; "on Friday" for a bare day."""
    first = said.split(" ", 1)[0]
    return f"{'on' if first.lower() in _DAYS else 'in'} {said}" if first.lower() in _PROPER else said


_DAYS = frozenset(date(2024, 1, d).strftime(f).lower() for d in range(1, 8) for f in ("%A", "%a"))


def _shown_for(series: Series) -> list[Reading]:
    """The readings an answer over the whole series points at: the ones it names, then the newest, `SOURCES` at most
    (two thousand weighings were a megabyte of sources under one sentence)."""
    named = kept_numbers.facts(series)
    first = [r for r in series.readings[:-SOURCES] if r in (named["first"], named["low"], named["high"])]
    return [*first, *series.readings[-SOURCES:]]


def _each_note(readings: list[Reading]) -> list[Reading]:
    seen: dict[int, Reading] = {}
    for r in reversed(readings):
        seen.setdefault(r.note_id, r)
    return list(seen.values())


def _say(series: Series, form: str, today: date, window: tuple | None) -> str:
    #: The stretch asked about, so a lowest or an average of a month never reads as the lowest of all.
    stretch = f" {_for(window[2])}" if window else ""
    if form == "one":
        only = series.readings[-1]
        if window and window[0] != window[1]:
            return f"**{series.label}** is written down once{stretch}: {series.shown(only)}, {day_words(only, today)}."
        return f"**{series.label}** was {series.shown(only)} {day_words(only, today)}."
    if form == "none":
        latest = series.readings[-1]
        return f"No **{series.label}** is written down{stretch}. The latest was {series.shown(latest)} {day_words(latest, today)}."
    if form == "now":
        return _now(series, today)
    if form == "list":
        return _list(series, today, window)
    if form == "average":
        return _average(series, today, stretch)
    return _change(series, today, stretch) if form in ("change", "chart") else _end(series, form, today, stretch)
