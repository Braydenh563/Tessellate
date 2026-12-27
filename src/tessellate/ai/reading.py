"""One typed reading per input (CHAT_PLAN "The deterministic foundation",
module 2; decisions 47 to 49).

`read(text, *, now, context)` is the one parse chat, search, quick add and the
palette share: the `Reading` says what the words are (an act with its slots, a
utility, a question with its window, small talk, nothing), the spans
`recognise` read in them, how sure the reading is, and which reader decided.
No surface parses twice; `GET /read` serves it to the page (Brief 66's chips).

Confidence decides behaviour (decision 48), by the bands in `BANDS`:

- sure: act, or answer;
- likely: act, and say what was read (`Reading.said`);
- unsure: ask one question naming both readings, or the one missing slot
  ("Remind you when?"), never a guess (`Reading.question`);
- none: the repair ladder (`repair`, decision 49).

Nothing here reads a date or a unit itself: every such word is a span from
`ai/recognise.py` (decision 46; `tests/test_one_reader.py`).
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from tessellate.ai import act_registry, event_span
from tessellate.ai import recognise as rec
from tessellate.ai import recognise_reminders, screensaver_asks
from tessellate.ai.recognise_repeats import limit_said, rule_words
from tessellate.core.request_words import PLACES
from tessellate.core.database import UNCATEGORISED
from tessellate.core.listing import listed
from tessellate.core import text_memo
from tessellate.core.calendar_words import MONTHS, WEEKDAYS, localised_days
from tessellate.core import bare_hours

#: The bands of decision 48, highest first: a reading is in the first band
#: whose floor its confidence reaches. Set 2026-10-10 by the eval
#: `tests/fixtures/composer/reading_1010.json` (42 rows, each with the band a
#: person would expect; `tests/test_reading.py`): at these floors every row
#: lands in its band (42 of 42). The scores in `SCORES` sit 0.1 or more from
#: every floor, so a score moved by one step of `SCORES` cannot change band
#: by accident.
BANDS: tuple[tuple[str, float], ...] = (("sure", 0.85), ("likely", 0.6), ("unsure", 0.3), ("none", 0.0))

#: What each kind of reading scores. One table, so the policy reads in one
#: place: an act or utility with every slot filled is sure; a question that
#: names a window is likely (the window is said back); a missing slot or two
#: readings of one phrase is unsure; a key-mash or empty input is none.
SCORES: dict[str, float] = {
    "act": 0.95,
    "utility": 0.95,
    "about_app": 0.95,
    "smalltalk": 0.95,
    "question": 0.95,
    "question_window": 0.75,
    "act_read_by_locale": 0.75,
    "ambiguous": 0.45,
    "missing_slot": 0.45,
    "no_content": 0.15,
    "unknown": 0.1,
    "empty": 0.0,
}

_TIME_KINDS = frozenset({"date", "datetime", "time", "range", "recurrence"})
#: Spans that say a time of day as well as a day (a repeat always has one: 9:00 unless said).
_CLOCKED = frozenset({"datetime", "time", "recurrence"})
#: Fields where the whole input is one dated thing (quick add, decision 50):
#: read as the item's words and its time, and the one question each asks
#: when no time was said. Other surfaces ("note", "palette") read as chat does.
DATED_SURFACES = {"reminder": "Remind you when?", "meeting": "When is it?", "timeline": "When was it?", "event": "When is it?"}


def band_of(confidence: float) -> str:
    for name, floor in BANDS:
        if confidence >= floor:
            return name
    return "none"


@dataclass
class Reading:
    """What one input says: `intent` (an act's name such as "reminder" or
    "tag", or "utility", "question", "about_app", "smalltalk", "unknown",
    "empty"), its `slots`, the `spans` read in it, `confidence` (0 to 1),
    and `source`, the reader that decided ("commands", "reminder",
    "utilities", "intent", "query", "none"). `question` is the one question
    an unsure reading asks; `said` is what a likely one says it read."""

    intent: str
    slots: dict = field(default_factory=dict)
    spans: list = field(default_factory=list)
    confidence: float = 0.0
    source: str = "none"
    question: str | None = None
    said: str | None = None
    #: The tool in `ai/tools` this reading reaches with no model (decision 59,
    #: step 1): an act's own tool, a utility's, or the one its words name.
    tool: str | None = None

    @property
    def band(self) -> str:
        return band_of(self.confidence)

    def json(self) -> dict:
        return {
            "intent": self.intent,
            "slots": {k: _plain(v) for k, v in self.slots.items()},
            "spans": [s.json() for s in self.spans],
            "confidence": self.confidence,
            "band": self.band,
            "source": self.source,
            "question": self.question,
            "said": self.said,
            "tool": self.tool,
        }


def _plain(value: object) -> object:
    if isinstance(value, datetime):
        return value.isoformat(timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def _known(context: dict, now: datetime) -> dict:
    """Dates the context names, as `recognise` takes them: the next birthday
    from a stored one ("on my birthday" was None everywhere: engine probe)."""
    out = {}
    born = context.get("birthday")
    if born:
        try:
            day = date.fromisoformat(str(born))
        except ValueError:
            day = None
        if day is not None:
            for year in (now.year, now.year + 1):
                try:
                    candidate = day.replace(year=year)
                except ValueError:
                    candidate = date(year, 2, 28)
                if candidate >= now.date():
                    out["my birthday"] = candidate
                    break
    return out


def _ambiguity(spans: list, chosen: list) -> tuple | None:
    """(the reading, the other) when a span the reading uses has a second reading."""
    for span in chosen:
        other = next((s for s in spans if s.rank > 0 and (s.start, s.end) == (span.start, span.end)), None)
        if other is not None:
            return span, other
    return None


def _weigh(reading: Reading, used: list, context: dict) -> Reading:
    """Lower a complete reading whose time words read two ways: likely when
    the person's locale settled it (and say so), unsure otherwise (ask)."""
    two = _ambiguity(reading.spans, used)
    if two is None:
        return reading
    first, other = two
    if context.get("locale"):
        reading.confidence = min(reading.confidence, SCORES["act_read_by_locale"])
        reading.said = f"Read as {first.read_as}."
    else:
        reading.confidence = min(reading.confidence, SCORES["ambiguous"])
        reading.question = f"Do you mean {first.read_as} or {other.read_as}?"
    return reading


def _reminder_slots(text: str, spans: list, now: datetime, locale: str | None, known: dict,
                    tense: str = "future") -> tuple[dict, list]:
    """Slots for a reminder read from a whole sentence (quick add), and the spans they used."""
    parsed = recognise_reminders.parse_reminder_text(text, now, locale=locale, known=known, tense=tense)
    used = [s for s in spans if s.rank == 0 and s.kind in _TIME_KINDS]
    if parsed is None:
        return {"text": rec.strip_lead(text.strip()) or text.strip(), "due_at": None}, used
    slots = {"text": parsed["text"], "due_at": parsed["due_at"], "priority": parsed["priority"]}
    slots.update({k: parsed[k] for k in ("ask", "confirm") if k in parsed})
    if parsed.get("recurring"):
        slots["recurring"] = parsed["recurring"]  # an end or a day left out: the span alone says neither
        _say_the_whole_repeat(text, spans, parsed["recurring"])
    if tense == "future" and "ask" in parsed and (both := recognise_reminders.both_reminders(text, now, locale)):
        #: Two questions, one answer: a field that can save both says so, any other asks for them one at a time.
        slots["both"] = f"{recognise_reminders.two_said(both, now.date())} Add again to save both."
        slots["ask"] = f"{recognise_reminders.two_said(both, now.date())} Add them one at a time."
    return slots, used


def _say_the_whole_repeat(raw: str, spans: list, rule: str) -> None:
    """A repeat's chip says the days it leaves out and where it ends, not only the words that started it, and those
    words are no day of their own beside it ("every Friday except on 25 December")."""
    if any(part in rule for part in ("BYMONTH=", "BYSETPOS=", "HOLIDAYS=", "NOTON=", "UNTIL=")):
        for repeat in [s for s in spans if s.kind == "recurrence"]:
            bare = ";".join(p for p in rule.split(";") if not p.startswith(("BYMONTH=", "HOLIDAYS=", "NOTON=", "UNTIL=")))
            whole = rule_words(rule)
            said = whole if "BYSETPOS=" in rule else repeat.read_as + whole.removeprefix(rule_words(bare))
            spans[spans.index(repeat)] = replace(repeat, read_as=said)
            if repeat.rank == 0:
                _drop_said(raw, spans, repeat)


def _drop_said(raw: str, spans: list, repeat) -> None:  # noqa: ANN001
    """The spans without what was read inside the words that limit `repeat`."""
    left = raw
    while words := limit_said(left, (repeat.start, repeat.end), repeat.value):  # an end and a day left out are two
        at = left.index(words)
        left = left[:at] + " " * len(words) + left[at + len(words):]
        spans[:] = [s for s in spans if s.kind == "recurrence" or not at <= s.start < at + len(words)]


def _repeat_slots(slots: dict, spans: list) -> None:
    """The repeat a reminder carries, as the store says it, and a monthly
    offer for a bare day of the month ("pay rent on the 1st", engine probe)."""
    repeat = next((s for s in spans if s.kind == "recurrence" and s.rank == 0), None)
    if repeat is not None:
        slots["repeat"] = repeat.value
        stored = recognise_reminders.stored_repeat(repeat.value)
        if stored:
            slots.setdefault("recurring", stored)
        return
    if any(s.rank == 0 and rec.day_of_month(s) for s in spans):
        slots["offer_recurring"] = "monthly"


def tool_of(text: str, reading: Reading) -> str | None:
    """The tool a sentence reaches with no model (decision 59, step 1): the
    words that name one tool (`act_registry.TOOL_CUES`), else the act's own
    tool, else the utility's, else a question's search or the Guide's."""
    if reading.intent == "empty":
        return None
    low = " ".join(text.lower().split())
    for tool, pattern in act_registry.TOOL_CUES:
        if re.search(pattern, low):
            return tool
    if reading.intent in act_registry.ACT_TOOLS:
        return act_registry.ACT_TOOLS[reading.intent]
    if reading.intent == "utility":
        return act_registry.UTILITY_TOOLS.get(str(reading.slots.get("kind")), "calculate")
    if reading.intent == "about_app":
        return "search_help"
    if reading.intent == "question":
        return "search_notes"
    return None


def _resolving(body):  # noqa: ANN001, ANN202
    """`body` (the one reading), with the tool the reading reaches named
    (`tool_of`). With `context["turns"]` (the chat's last turns, {"text",
    "objects"?}), a spoken reference ("and delete it", "same for Tuesday",
    "the other one") is read as the sentence it stands for (`follow`), and
    says so (decision 59, steps 1 and 3)."""

    @functools.wraps(body)
    def resolved_read(text: str, *, now: datetime, context: dict | None = None) -> Reading:
        turns = (context or {}).get("turns")
        resolved = follow(str(text or ""), turns, now) if turns else None
        said = resolved[0] if resolved else text
        reading = body(said, now=now, context=context)
        if resolved is not None:
            reading.slots["follows"] = resolved[1]
            reading.said = reading.said or f"Read as \u201c{said}\u201d."
        reading.tool = tool_of(str(said or ""), reading)
        return reading

    return resolved_read


@_resolving
def read(text: str, *, now: datetime, context: dict | None = None) -> Reading:
    """The one reading of `text` on the person's clock `now`. `context` may
    carry `locale` (the date order, the temperature scale), `surface`
    (a key of `DATED_SURFACES` reads the whole input as one dated item, as
    quick add does),
    `tense` and `birthday`."""
    context = dict(context or {})
    raw = str(text or "").strip()
    if not raw:
        return Reading("empty", confidence=SCORES["empty"])
    locale = context.get("locale") or "en-GB"
    known = _known(context, now)
    surface = context.get("surface")
    #: A timeline entry is something that happened: "on 3 october" is the one before.
    tense = context.get("tense") or ("past" if surface == "timeline" else None)
    dated = surface in DATED_SURFACES
    spans = rec.recognise(raw, now=now, locale=context.get("locale"), tense=tense, known=known, bare_hours=dated)

    if dated:
        return _read_dated(raw, surface, spans, now, locale, known, tense or "future", context)

    from tessellate.ai import commands, intent, utilities

    act = commands.read(raw, now, context.get("locale"))
    if act is not None:
        return _read_act(act, spans, context)

    kind = utilities.kind_of(raw)
    if kind and kind != "until_note":
        return Reading("utility", {"kind": kind}, spans, SCORES["utility"], "utilities")

    routed = intent.classify(raw)
    if routed == intent.SMALLTALK:
        if intent.is_mash(raw):
            return Reading("unknown", {}, spans, SCORES["unknown"], "intent")
        return Reading("smalltalk", {}, spans, SCORES["smalltalk"], "intent")
    if routed == intent.ABOUT_APP:
        return Reading("about_app", {}, spans, SCORES["about_app"], "intent")

    return _read_question(raw, spans, now, locale, context)


def _half(raw: str, spans: list, due: datetime | None) -> dict | None:
    """The press that turns a guessed morning into the evening, or back (`bare_hours.other_half`)."""
    clocks = [(s.start, s.end) for s in spans if s.rank == 0 and s.kind in _CLOCKED | {"number"}]
    return bare_hours.other_half(raw, clocks, due.hour) if due else None


def _read_event(raw: str, now: datetime, locale: str, known) -> Reading:  # noqa: ANN001
    """A line on the calendar's sheet, which has a day and a time of its own: only a doubt is asked (`event_span`)."""
    slots, spans = event_span.read(raw, now.replace(tzinfo=None), locale=locale, known=known)
    ask, confirm = slots.pop("ask", ""), slots.pop("confirm", "")
    if slots["clock_said"] and slots["end_at"] is None and (half := _half(raw, spans, slots["due_at"])):
        slots["half"] = half
    return Reading("event", slots, spans, SCORES["ambiguous" if ask or confirm else "act"], "reminder", question=ask or confirm or None)


def _read_dated(raw: str, surface: str, spans: list, now: datetime, locale: str, known, tense: str, context: dict) -> Reading:
    """A line on a surface that dates what it holds (quick add, the timeline): one reminder-shaped reading."""
    if tense != "past":
        with bare_hours.heard_in(raw):
            spans = rec.spans_to_come(spans, now)
    if surface == "event":
        return _read_event(raw, now, locale, known)
    slots, used = _reminder_slots(raw, spans, now, locale, known, tense)
    _repeat_slots(slots, spans)
    ask, confirm = slots.pop("ask", ""), slots.pop("confirm", "")
    if slots["due_at"] is None:
        return Reading(surface, slots, spans, SCORES["missing_slot"], "reminder", question=ask or DATED_SURFACES[surface])
    if surface != "timeline" and not any(s.rank == 0 and (s.kind in _CLOCKED or s.kind == "range" and s.value[2] == "time") for s in spans):
        #: A day with no time is asked, never filled with 9:00 (decision 50).
        day = slots["due_at"]
        return Reading(surface, slots, spans, SCORES["missing_slot"], "reminder",
                       question=localised_days(f"What time on {WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}?"))
    if half := _half(raw, spans, slots["due_at"]):
        slots["half"] = half
    if confirm:
        return Reading(surface, slots, spans, SCORES["ambiguous"], "reminder", question=confirm)
    return _weigh(Reading(surface, slots, spans, SCORES["act"], "reminder"), used, context)


def _read_act(act: dict, spans: list, context: dict) -> Reading:
    """A command the app can carry out, with the slots it named."""
    slots = {k: v for k, v in act.items() if k != "intent"}
    if act["intent"] == "reminder":
        _repeat_slots(slots, spans)
        if not act.get("time_given"):
            slots["due_at"] = None
            return Reading("reminder", slots, spans, SCORES["missing_slot"], "commands", question=act.get("ask") or "Remind you when?")
    used = [s for s in spans if s.rank == 0 and s.kind in _TIME_KINDS]
    return _weigh(Reading(act["intent"], slots, spans, SCORES["act"], "commands"), used, context)


def _read_question(raw: str, spans: list, now: datetime, locale: str, context: dict) -> Reading:
    """Anything else is a question about the notes."""
    from tessellate.search import query

    understood = query.understand(raw, now, locale)
    slots = {
        "subject": understood.subject,
        "since": understood.since,
        "until": understood.until,
        "when_phrase": understood.when_phrase,
        "time_only": understood.time_only,
        "filters": {k: v for k, v in understood.filters.items() if v},
        "phrases": understood.phrases,
        "excluded": understood.excluded,
    }
    if not query.search_terms(understood.subject) and not understood.has_range and not understood.has_operators:
        return Reading("question", slots, spans, SCORES["no_content"], "query")
    reading = Reading("question", slots, spans, SCORES["question"], "query")
    if understood.has_range:
        reading.confidence = SCORES["question_window"]
        if understood.since and understood.until and understood.since != understood.until:
            reading.said = f"Read as notes from {rec._day_words(understood.since)} to {rec._day_words(understood.until)}."
        elif understood.since:
            reading.said = f"Read as notes from {rec._day_words(understood.since)}."
    used = [s for s in spans if s.rank == 0 and s.kind in _TIME_KINDS]
    return _weigh(reading, used, context)


# --- the repair ladder (decision 49): one contract for every surface ----------------


@dataclass(frozen=True)
class Repair:
    """What a surface does when a reading is not sure enough to act on.

    `step`: "ask" (one question), "no_match" (the closest thing and what can
    be done), "no_input" (wait: say nothing), "error" (the model stopped:
    keep the composed answer on screen and say so). `line` is the one line
    to show, None for "no_input"; `keep` is the answer that stays."""

    step: str
    line: str | None
    keep: str | None = None


NO_MATCH = "I could not read that as a question or something to do."
#: The one line for the ladder's "error" step, read by chat (`chat_said.MODEL_STOPPED_NOTE`) and by `repair`.
MODEL_STOPPED = "The model stopped before it could answer, so this is Atlas's answer from your notes."


def repair(reading: Reading | None, *, error: str | None = None, composed: str | None = None,
           closest: str | None = None) -> Repair | None:
    """The ladder's step for `reading`, or None when it is sure or likely
    enough to act on. Chat, Ask, quick add, search and the palette all call
    this, so the same miss is handled the same way everywhere."""
    if error:
        return Repair("error", MODEL_STOPPED, composed)
    if reading is None or reading.intent == "empty":
        return Repair("no_input", None)
    band = reading.band
    if band in ("sure", "likely"):
        return None
    if band == "unsure" and reading.question:
        return Repair("ask", reading.question)
    from tessellate.ai import act_registry

    lead = f"The closest I have is {closest}. " if closest else f"{NO_MATCH} "
    return Repair("no_match", lead + act_registry.capability_short())  # one line: Chat's whole list is markup


#: The reading without the reference step, for the turns a reference leans on.
_read = read.__wrapped__

#: How much of an earlier turn is read to lean on it: its subject and intent
#: are in its head, and reading all of a 19k-character turn on every question
#: made the wait grow with history (ten such turns, 5.1 s; deep audit 1212
#: harness row 8).
_TURN_SCAN = 600


@text_memo.lru(64)
def _turn_read(text: str, now: datetime) -> Reading:
    """An earlier turn's reading, read once per question: `follow` and
    `cited_follow` both lean on the same turns."""
    return _read(text[:_TURN_SCAN], now=now)


# --- spoken follow-ups over the last turns (decision 59, step 3; decision 58's context) ----

#: How many turns back a spoken reference may lean (decision 58: the last five).
FOLLOW_TURNS = 5

#: "undo that" right after a tick (composer-r6 E7): the tick taken back, in words.
_UNDO_THAT = r"^(?:and |ok |okay )?(?:please )?(?:undo|take back|revert|reverse|put back)(?: (?:that|it|this|that tick|the tick|the last tick))?[.?!]*$"
_AGAIN = r"^(?:and |ok |okay )?(?:same again|again|do (?:that|it) again|one more time|repeat that)[.?]*$"
#: `follow` folds whitespace and strips the trailing mark first, so single
#: spaces and an unqualified tail keep these linear (CodeQL).
_SAME_FOR = r"^(?:and |ok |okay |now |then )?(?:(?:the )?same (?:for|on)|what about|how about|and for|and on) (?P<x>.+)$"
_PRONOUN = (r"^(?:and |then |now |ok |okay |also |please )*(?P<verb>delete|bin|pin|unpin|open|summarise|summarize|rename|move|tag)"
            r"\s+(?:that one|this one|that note|this note|the note|it|that)\b(?P<rest>.*)$")
_OTHER = r"\bthe other(?: one| note)?\b"
_TOO = r"^(?:and |also )?(?:the )?(?P<x>.+?)(?: note)? (?:too|as well)$"
#: A sentence that names its own note ("delete the note about lentil soup")
#: stands alone: the follow-on subject never rides along (sweep 1028b W1).
_OWN_SUBJECT = r"\b(?:about|called|named|titled|regarding|concerning)\s+\S"


#: The verbs a spoken reference says about the note just answered with (audit 1029
#: C44): "open it", "tell me more about that", "remind me about it".
_REFER_HEAD = (r"(?:delete|bin|pin|unpin|open|show(?: me)?|summari[sz]e|rename|move|tag|untag|read|explain|link|unlink|compare|"
               r"tell me more about|more about|remind me about|what(?:'s| is) in|what does)")
_REFER_FILLER = r"(?:(?:and|then|now|ok|okay|also|please|can you|could you)\s+)*"
_REFER_IT = re.compile(rf"^{_REFER_FILLER}(?P<head>{_REFER_HEAD})\s+(?P<it>it|that one|this one|that note|that|this|the note)\b(?P<rest>.*)$")
_REFER_THE = re.compile(rf"^{_REFER_FILLER}(?P<head>{_REFER_HEAD})\s+(?:the\s+)?(?P<x>[a-z0-9' -]{{2,40}}?)(?: note)?$")
_REFER_MORE = re.compile(r"^(?:and |ok |okay )*(?:tell me more|more|go on|what else|keep going|carry on)$")
_REFER_SMALL = frozenset("the a an of to in on and or for my your note notes".split())


#: A place in the answer ("the second one", "number 2", "the last"), with or
#: without a verb; what follows it is only a particle and its object ("to Run
#: log"), so "the second world war" names its own subject and is left alone
#: (audit 1028 E14).
_REFER_NTH = re.compile(
    rf"^{_REFER_FILLER}(?:(?P<head>{_REFER_HEAD}|what about|how about)\s+)?(?:the\s+)?"
    r"(?:(?P<word>first|second|third|fourth|fifth|last|1st|2nd|3rd|4th|5th)|(?:number|no\.?|#)\s*(?P<digit>[1-5]))"
    r"(?:\s+(?:one|note|result|source|item|entry))?(?P<rest>(?:\s+(?:to|with|as|into|from|and)\b.*)?)$"
)
#: "which of those is first", "which one is newest": the cited notes, compared.
_COMPARE_WORD = {"first": "oldest", "earliest": "oldest", "latest": "newest", "most recent": "newest"}
_REFER_WHICH = re.compile(
    rf"^{_REFER_FILLER}which (?:of (?:those|these|them)|one|one of those|one of these) (?:is|was|has) (?:the )?"
    r"(?P<adj>first|earliest|oldest|newest|latest|most recent|cheapest|biggest|largest|smallest|longest|shortest|cheaper|sooner|older|newer|longer|shorter|bigger|smaller|earlier|later)$"
    rf"|^{_REFER_FILLER}which (?:is|was) (?P<adj2>cheaper|sooner|older|newer|longer|shorter|bigger|smaller|earlier|later) of (?:those|these|them)$"
)
_REFER_GROUP = re.compile(rf"^{_REFER_FILLER}(?P<head>compare)\s+(?:those|them|these|both|the two|the \w+ of them)$")


def _joined(titles: list[str], last: str) -> str:
    """The titles as the sides of a comparison, comma-listed: a title is cut at its own comma, which would
    otherwise make more sides than there are notes (the note is still named by its first words)."""
    sides = [title.split(",")[0].strip() or title for title in titles]
    return listed(sides, last)


def _follow_place(low: str, raw: str, titles: list[str]) -> str | None:
    """"Pin the second one", "the last one", "which of those is first",
    "compare those": the sentence with the cited notes named."""
    nth = _REFER_NTH.match(low)
    if nth:
        place = PLACES[nth["word"]] if nth["word"] else int(nth["digit"]) - 1
        if place == -1 and len(titles) < 2:
            place = 0
        if place >= len(titles):
            return None
        head = (low[nth.start("head"):nth.end("head")] if nth["head"] else "")
        head = head if head and head not in ("what about", "how about") else "tell me more about"
        return f"{head} the {titles[place]} note{raw[nth.start('rest'):]}"
    group = _REFER_GROUP.match(low)
    if group and len(titles) > 1:
        return f"compare {_joined(titles[:4], 'and')}"
    which = _REFER_WHICH.match(low)
    if which and len(titles) > 1:
        adj = which["adj"] or which["adj2"]
        return f"which is {_COMPARE_WORD.get(adj, adj)}, {_joined(titles[:4], 'or')}"
    return None


def _cited_titles(turns: list[dict]) -> list[str]:
    """The notes the newest turn that cited any named, leading one first."""
    for turn in reversed(turns):
        objects = [str(o).strip() for o in turn.get("objects") or [] if str(o).strip()]
        if objects:
            return objects
    return []


def _follow_referent(raw: str, low: str, turns: list[dict]) -> str | None:
    """"Open it", "tell me more about the starter", "what else": the sentence
    with its referent named, the leading note the previous answer cited
    (or, for "the X", the cited note whose title holds X). A follow-on never
    searches its own words; with nothing cited there is no referent."""
    titles = _cited_titles(turns)
    if not titles:
        return None
    if _REFER_MORE.match(low):
        return f"tell me more about the {titles[0]} note"
    placed = _follow_place(low, raw, titles)
    if placed:
        return placed
    pron = _REFER_IT.match(low)
    if pron:
        head = low[pron.start("head"):pron.end("head")]
        return f"{head} the {titles[0]} note{raw[pron.start('rest'):]}"
    named = _REFER_THE.match(low)
    if named:
        wanted = {w for w in re.findall(r"[a-z0-9]+", named["x"]) if w not in _REFER_SMALL}
        for title in titles:
            if wanted and wanted <= set(re.findall(r"[a-z0-9]+", title.lower())):
                return f"{low[named.start('head'):named.end('head')]} the {title} note"
    return None


def _the(done: dict) -> str:
    """The note an act named, as a phrase a sentence can take: "note 12" as it is, a title as "the X note"."""
    return done["about"] if done.get("note_id") is not None else f"the {done['about']} note"


def _other(done: dict) -> str:
    return f"note {done['other_id']}" if done.get("other_id") is not None else f"the {done['other']} note"


#: What takes an act back, said as the sentence that does it (B24, L223): "undo" after a tick, an untick, a
#: pin, an unpin, a tag, an untag, a link, an unlink or a reminder. A rename or a move cannot be said (the old
#: title or category is not in the sentence), so "undo" after those is still the help line about the keys.
_INVERSE = {
    "complete": lambda d: f"untick {d['about']}",
    "uncomplete": lambda d: f"tick off {d['about']}",
    "pin": lambda d: f"unpin {_the(d)}",
    "unpin": lambda d: f"pin {_the(d)}",
    "tag": lambda d: f"remove the tag {', '.join(d['tags'])} from {_the(d)}" if d.get("tags") else None,
    "untag": lambda d: f"tag {_the(d)} with {', '.join(d['tags'])}" if d.get("tags") else None,
    "link": lambda d: f"unlink {_the(d)} from {_other(d)}" if d.get("other") or d.get("other_id") is not None else None,
    "unlink": lambda d: f"link {_the(d)} to {_other(d)}" if d.get("other") or d.get("other_id") is not None else None,
    "reminder": lambda d: f"cancel the {d['said']} reminder" if d.get("said") else None,
}


def _untick_of(turn: dict, now: datetime) -> tuple[str, str] | None:
    """The sentence that takes the last turn back when it ticked, unticked, pinned, unpinned, tagged,
    untagged, linked, unlinked or set a reminder, else None (so "undo" after anything else is still the help
    line about the keys)."""
    from tessellate.ai import commands

    ran = commands.read(str(turn.get("text") or ""), now)
    inverse = _INVERSE.get(ran["intent"]) if ran else None
    try:
        said = inverse(ran) if inverse else _put_back(ran)
    except KeyError:
        said = None
    return (said, "undo") if said else None


def _put_back(ran: dict | None) -> str | None:
    """A rename or a move said back as the sentence that restores the old title or category: the old value
    is not in the sentence typed, so it comes from the log of Undo steps the cards kept (L-chat-29, 33)."""
    from tessellate.ai import consent_store

    if not ran or ran["intent"] not in ("rename", "move"):
        return None
    named = {w for w in re.findall(r"[a-z0-9]+", str(ran.get("about") or "").lower()) if w not in ("note", "the", "my")}
    for kept in consent_store.undo_log():  # newest first: the last act, then the ones before it, across a restart
        words = set(re.findall(r"[a-z0-9]+", str(kept["title"]).lower()))
        if ran.get("note_id") not in (None, kept["note_id"]) or (not ran.get("note_id") and not named <= words):
            continue
        if ran["intent"] == "move":
            return f"move note {kept['note_id']} to {kept['category'] or UNCATEGORISED}"
        return f"rename note {kept['note_id']} to {kept['title']}"
    return None


def cited_follow(text: str, turns: list[dict] | None, now: datetime) -> str | None:
    """`text` with its "it", "that", "the X" or bare "more" named as the
    leading note the last answer cited, else None. The same on every path,
    model up or down, so the one note is meant either way (decision 75)."""
    turns = _leaned_on(turns, now)
    raw = " ".join(str(text or "").split())
    return _follow_referent(raw, raw.lower().rstrip("?."), turns) if turns and raw else None


_POINTER = re.compile(r"(?:the |that |this )?(?:it|that|this|them|those|these|one|note)(?: ones?| notes?)?")


def _turn_object(turn: dict, now: datetime) -> str | None:
    """What a turn was about: the object its words named (an act's note or a
    question's subject), else the first object its answer named."""
    got = _turn_read(str(turn.get("text") or ""), now)
    about = got.slots.get("about") or got.slots.get("subject")
    #: "show me that note" names nothing of its own: the turn before it does.
    if about and not _POINTER.fullmatch(str(about).strip().lower()):
        return str(about)
    objects = turn.get("objects") or []
    return str(objects[0]) if objects else None


def _swap_object(text: str, old: str, new: str) -> str:
    return re.sub(re.escape(old), new, text, count=1, flags=re.I) if re.search(re.escape(old), text, re.I) else text


def _day_phrase(new, old) -> str:  # noqa: ANN001
    """`new` (a date span) said so `recognise` reads it back exactly, keeping
    the clock of `old` when the old span had one ("same for Tuesday" after
    "on Friday at 9" is Tuesday at 9)."""
    if new.kind != "date" or not isinstance(new.value, date):
        return new.text
    day = new.value
    said = f"on {WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"
    if old.kind in _CLOCKED and isinstance(old.value, datetime):
        said += f" at {old.value:%H:%M}"
    return said


def _follow_last(raw: str, turn: dict, now: datetime) -> str | None:
    """What only the last turn can complete: a slot it left open, or a word more about the screensaver."""
    return _follow_slot(raw, turn, now) or screensaver_asks.follow(raw, str(turn["text"]))


def follow(text: str, turns: list[dict] | None, now: datetime) -> tuple[str, str] | None:
    """A spoken reference resolved against the last `FOLLOW_TURNS` turns
    (each {"text", "objects"?}, oldest first): (the sentence it stands for,
    the kind: "again", "other", "pronoun", "date", "subject"), or None for a
    sentence that stands on its own. Dates are `recognise` spans, never read
    here (decision 46)."""
    turns = _leaned_on(turns, now)
    raw = " ".join(str(text or "").split())
    if not turns or not raw:
        return None
    low = raw.lower().rstrip("?.")
    slot = _follow_last(raw, turns[-1], now)
    if slot:
        return slot, "slot"
    if re.match(_AGAIN, low):
        return str(turns[-1]["text"]), "again"
    if re.match(_UNDO_THAT, low):
        return _untick_of(turns[-1], now)
    if _acted_on(low, turns[-1]):
        return _follow_made(raw, low, turns[-1])
    cited = _follow_referent(raw, low, turns)
    if cited:
        return cited, "pronoun"
    if re.search(_OWN_SUBJECT, low) and not re.match(_SAME_FOR, low):
        return None
    if re.search(_OTHER, low):
        return _follow_other(raw, low, turns, now)
    pronoun = re.match(_PRONOUN, low)
    if pronoun:
        return _follow_pronoun(raw, pronoun, turns, now)
    same = re.match(_SAME_FOR, low) or re.match(_TOO, low)
    return _follow_same(raw[same.start("x"):same.end("x")], turns, now) if same else None


_MADE_NEW = re.compile(r"^make a new note:?\s*“([^”]+)”", re.I)


def _acted_on(low: str, last: dict) -> bool:
    """A pronoun verb said right after an act the person confirmed (L-chat-731)."""
    return bool(str(last.get("done_act") or "").strip() and re.match(_PRONOUN, low))


def _follow_made(raw: str, low: str, last: dict) -> tuple[str, str] | None:
    """"Delete it" right after a confirmed act: "it" is the note that act made
    or renamed, ahead of any note the answer before cited. An act that made no
    note names nothing, so the composer asks which."""
    ran = str(last["done_act"]).strip().rstrip(".")
    quotes = re.findall(r"“([^”]+)”", ran)
    made = _MADE_NEW.match(ran)
    if made:
        title = made.group(1)
    elif re.match(r"rename the note", ran, re.I) and quotes:
        title = quotes[-1]
    elif re.match(r"[a-z]+ the note", ran, re.I) and quotes:
        title = quotes[0]
    else:
        return None
    pron = re.match(_PRONOUN, low)
    return f"{pron['verb']} the {title.rstrip('…').strip()} note{raw[pron.start('rest'):]}", "pronoun"


def _leaned_on(turns: list[dict] | None, now: datetime) -> list[dict]:
    """The last turns with words, less small talk: "thanks" between is not a
    turn to lean on (INBOX 741's rule)."""
    turns = [t for t in (turns or []) if str(t.get("text") or "").strip()][-FOLLOW_TURNS:]
    return [t for t in turns if _turn_read(str(t["text"]), now).intent not in ("smalltalk", "unknown")]


_BARE_NEW = re.compile(r"^\s*(?:a |make a |add a |create a |write a |start a )?(?:new )?note[.!]?\s*$", re.I)
_ASKING = re.compile(r"^\s*(?:what|when|where|who|why|how|which|show|find|open|list|do|did|is|are|can|tell)\b", re.I)


def _follow_slot(raw: str, turn: dict, now: datetime) -> str | None:
    """"Friday at 3" after "remind me to call the dentist", which was asked
    for its time (decision 50): the reminder with the time said, when the
    reply is a time and nothing else."""
    from tessellate.ai import capability, commands

    before = str(turn["text"])
    #: A bare ask ("add a task") after a question is a new ask, never the words or the time of it.
    if capability.open_ended(raw):
        return None
    #: A bare "new note" asked "What should the note say?": the reply is its text (L-chat-733). One already
    #: filled by `composer_suggest.fill_slot` is left, or the note opened "Note: ".
    if _BARE_NEW.match(before) and not raw.rstrip().endswith("?") and not _ASKING.match(raw) and not raw.lower().startswith("note:"):
        return f"note: {raw.strip()}"
    waiting = commands.read(before, now)
    if not waiting or waiting["intent"] != "reminder" or waiting.get("time_given"):
        return None
    #: Rebuilt from what is to be done, so a time already gone ("tonight at
    #: 8", said at ten) does not ride along with the new one.
    joined = f"{'add a task to' if waiting.get('task') else 'remind me to'} {waiting.get('said') or ''} {raw}"
    filled = commands.read_typed(joined, now)
    if filled and filled.get("time_given") and filled.get("said") == waiting.get("said"):
        return joined
    return None


def _follow_other(raw: str, low: str, turns: list[dict], now: datetime) -> tuple[str, str] | None:
    """"The other one": the object a turn's answer named that the turn did not."""
    for turn in reversed(turns):
        objects = [str(o) for o in turn.get("objects") or []]
        named = _turn_object(turn, now)
        #: The chat sends whole titles ("Passport renewal") where the turn
        #: named a subject ("passport"): a title holding it is the named one.
        others = [o for o in objects if not named or named.lower() not in o.lower()]
        if len(objects) < 2 or not others:
            continue
        standing = re.sub(r"^(?:and |what about |how about )?" + _OTHER + r"[?.]*$", "", low).strip()
        if not standing:
            return (_swap_object(str(turn["text"]), named, others[0]) if named else str(turn["text"])), "other"
        return re.sub(_OTHER, f"the {others[0]} note", raw, count=1, flags=re.I), "other"
    return None


def _follow_pronoun(raw: str, pronoun: re.Match, turns: list[dict], now: datetime) -> tuple[str, str] | None:
    """"Delete it": the act on the newest turn's object."""
    for turn in reversed(turns):
        obj = _turn_object(turn, now)
        if obj:
            return f"{pronoun['verb']} the {obj} note{raw[pronoun.start('rest'):]}", "pronoun"
    return None


def _follow_same(said: str, turns: list[dict], now: datetime) -> tuple[str, str] | None:
    """"Same for Tuesday" (a new day for the newest dated turn) or "the gym
    note too" (a new object for the newest turn that named one)."""
    dated = any(s.rank == 0 and s.kind in _TIME_KINDS for s in rec.recognise(said, now=now))
    for turn in reversed(turns):
        before = str(turn["text"])
        if dated:
            redated = _redate(before, said, now)
            if redated:
                return redated, "date"
            continue
        obj = _turn_object(turn, now)
        if obj and obj.lower() in before.lower():
            return _swap_object(before, obj, re.sub(r"^the | note$", "", said, flags=re.I)), "subject"
    return None


def _redate(before: str, said: str, now: datetime) -> str | None:
    """`before` with its day replaced by the day in `said`, read in the old
    day's tense: "what about Tuesday" after "what did I write on Monday" is
    the Tuesday past."""
    old = [s for s in rec.recognise(before, now=now) if s.rank == 0 and s.kind in _TIME_KINDS]
    if not old:
        return None
    then = old[0].value.date() if isinstance(old[0].value, datetime) else old[0].value
    tense = "past" if isinstance(then, date) and then < now.date() else None
    new = [s for s in rec.recognise(said, now=now, tense=tense) if s.rank == 0 and s.kind in _TIME_KINDS]
    if not new:
        return None
    return before[: old[0].start] + _day_phrase(new[0], old[0]) + before[old[0].end:]


act_registry.reader = read
