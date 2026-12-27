"""Turn a natural-language reminder into structured fields (Magic Add).

Reuses the local utility model, the same one the digest/janitor use, so
nothing leaves the machine. Parsing is best-effort: if the model is unavailable
or returns something unusable, callers get the question to ask (`ask`, with no
`due_at`): a time nobody said is never saved.

The `now` handed in is the user's local wall-clock time, not the server's UTC:
"this evening" is meaningless against the wrong clock, and getting it wrong put
every relative reminder hours out.
"""

from __future__ import annotations

import difflib
import json
import re
from datetime import datetime, timedelta

from tessellate.core.calendar_words import MONTH_ALT_LOWER, WEEKDAYS_LOWER
from tessellate.ai import presets
from tessellate.ai import recognise, recognise_reminders
from tessellate.ai.recognise_days import ahead
from tessellate.ai.recognise_rules import _rule_parts, next_occurrence

PRIORITIES = ("low", "normal", "high")

# --- clock-level phrases, resolved without asking a model ------------------------
#
# "in half an hour" is a lookup, not a language problem: the common "in ..."
# shapes are read by rule first and the model is the fallback, so Magic Add
# works with Ollama off. The reading is `ai/recognise.py`'s (CHAT_PLAN
# decision 46: one reader); `relative_delta` is kept here by name for callers.
# Wall-clock phrases ("tomorrow morning") are `when.parse_reminder_text`'s,
# which every caller tries next.

relative_delta = recognise.relative_delta


def _tidy(text: str, phrase: str) -> str:
    """The reminder text with the time phrase, and the "remind me (to)" it
    stranded, taken out: "remind me in 20 minutes to check the oven" fires as
    "Check the oven"."""
    without = recognise.strip_lead(" ".join(text.replace(phrase, " ").split()).strip(" ,.;:-"))
    if not without:
        return text.strip() or "Reminder"
    return without[0].upper() + without[1:]


def _with_clock(text: str, phrase: str, due: datetime, now: datetime) -> tuple[datetime, str]:
    """"In 2 days at 3pm": the offset lands on a day and the time said beside
    it is the time. Only a day-sized offset takes one ("in 20 minutes at 3pm"
    is not a sentence)."""
    if due - now < timedelta(days=1):
        return due, phrase
    for span in recognise.recognise(text, now=now, tense="future", bare_hours=True):
        if span.rank == 0 and span.kind == "datetime" and phrase in span.text and len(span.text) > len(phrase):
            return span.value, span.text
    return due, phrase


def parse_relative(text: str, now: datetime) -> dict | None:
    """A reminder from an "in ..." phrase ("in 20 minutes", "in 1.5 hours",
    "in 6 months"), with no model involved."""
    text = recognise_reminders.said_plainly(text)
    found = relative_delta(text)
    if found is not None:
        due, phrase = ahead(now, found[0]), found[1]
    else:
        months = recognise.relative_months(text, now)
        if months is None:
            return None
        due, phrase = months
    due, phrase = _with_clock(text, phrase, due, now)
    #: "in 20 minutes and pay rent on friday": two times are asked here too.
    ask = recognise_reminders.what_to_ask(text, now)
    return {
        "text": _tidy(text, phrase)[:500],
        "due_at": None if ask else due,
        "priority": "normal",
        "source": "rule",
        **({"ask": ask} if ask else {}),
    }

_SYSTEM = (
    "You convert a short natural-language reminder into JSON. "
    "The current date and time is {now}. "
    'Reply with ONLY a JSON object of the form '
    '{{"text": string, "due_at": ISO-8601 date-time or null, "priority": one of '
    '"low"/"normal"/"high"}}. '
    "That time is the user's own local clock, answer on the same clock, and "
    "resolve relative times (tomorrow, this evening, next week, in 2 hours) "
    "against it. If a time of day is given but no date, choose the next time "
    "that is still in the future. If no day or time is given, due_at is null. "
    "If no priority is given, use normal. Keep the reminder "
    "text short and imperative."
)


def read_by_rule(text: str, now: datetime, locale: str | None = None, *, pair: bool = False) -> dict | None:
    """Magic Add's reading with no model: the sentence as heard (misspellings
    and hedges put right), by the "in ..." reader, then the wall-clock reader,
    and the words made a task. Two reminders in one sentence are a question, or
    with `pair` the first of them with the second as `also`. None when no rule finds a time. The route and
    the table of hard phrasings (`tests/test_reminder_magic_hard_2210.py`) both
    read through this."""
    from tessellate.ai import when

    heard_text = heard(text)
    if pair and (both := recognise_reminders.both_reminders(heard_text, now, locale)):
        first, second = ({**one, "text": worded(one["text"])} for one in both)
        return {**first, "also": second}
    parsed = parse_relative(heard_text, now)
    if parsed is None:
        parsed = recognise_reminders.asked(when.parse_reminder_text(heard_text, now, locale=locale))
    if parsed is None:
        return None
    parsed["text"] = worded(parsed["text"])
    _already_started(parsed, text, now)
    _bounded(parsed, text, now)
    return parsed


def anchored(rule: str, month: int, day: int, at: datetime) -> str:
    """The rule with the start's day written into it, when a shorter month put `at` before it: a repeat from the 31st
    that next falls on 29 February is still on the 31st, and a reminder made from `at` alone would forget that."""
    parts = _rule_parts(rule)
    if day <= 28 or at.day >= day or parts.get("FREQ") not in ("MONTHLY", "YEARLY"):
        return rule
    if parts.keys() & {"BYDAY", "BYMONTHDAY", "BYSETPOS"}:
        return rule
    if parts["FREQ"] == "YEARLY":
        parts["BYMONTH"] = str(month)
    parts["BYMONTHDAY"] = str(day)
    return ";".join(f"{key}={value}" for key, value in parts.items())


#: A repeat said for a stretch ("every day this week") ends with it; "from this week" only starts there.
_STRETCH = re.compile(r"(?<!from )(?<!starting )\b(?:this|for the|(?:the )?rest of (?:the|this)) (week|month|year)\b(?!['\u2019]s)", re.I)


def _bounded(parsed: dict, text: str, now: datetime) -> None:
    said, rule, due = _STRETCH.search(text), parsed.get("recurring", "none"), parsed.get("due_at")
    if not said or rule == "none" or due is None:
        return
    today, stretch = now.date(), said[1].lower()
    if stretch == "week":
        last = today + timedelta(days=6 - today.weekday())
    elif stretch == "month":
        last = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    else:
        last = today.replace(month=12, day=31)
    parts = _rule_parts(rule)
    parts["UNTIL"] = f"{last:%Y%m%d}"
    parsed["recurring"] = ";".join(f"{key}={value}" for key, value in parts.items()) if due.date() <= last else "none"


#: "starting 30 january", "from march 3rd": a day of the year with no year.
_STARTING_DAY = re.compile(
    rf"\b(?:from|starting|beginning)(?: on| from)?(?: the)? (?:(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m1>{MONTH_ALT_LOWER})"
    rf"|(?P<m2>{MONTH_ALT_LOWER}) (?:the )?(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?)\b(?!,? \d{{4}})",
    re.I,
)
#: How far back a start still counts as begun rather than as next year's.
_BEGUN = timedelta(days=92)


def _begun(parsed: dict, text: str, now: datetime) -> bool:
    """"Every month starting 30 January", said on the 31st, started yesterday: the next turn is in February."""
    said, due, rule = _STARTING_DAY.search(text), parsed.get("due_at"), parsed.get("recurring", "none")
    if not said or due is None or rule == "none":
        return False
    month = datetime.strptime((said["m1"] or said["m2"])[:3], "%b").month
    day, wall = int(said["d1"] or said["d2"]), now.replace(tzinfo=due.tzinfo)
    for year in (now.year, now.year - 1):
        length = (datetime(year, month, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        start = due.replace(year=year, month=month, day=max(1, min(day, length.day)))
        if timedelta(0) <= wall - start <= _BEGUN and start.date() < wall.date():
            at = start
            while at <= wall:
                at = next_occurrence(rule, at, day)
            parsed["due_at"], parsed["recurring"] = at, anchored(rule, month, day, at)
            return True
    return False


def _already_started(parsed: dict, text: str, now: datetime) -> None:
    """"Every Saturday starting January", said in January, has started: the first day of the month having gone by must
    not put the next turn a year off."""
    if _begun(parsed, text, now):
        return
    month, due, rule = _STARTING_MONTH.search(text), parsed.get("due_at"), parsed.get("recurring", "none")
    if not (month and due and rule != "none" and month[1][:3].lower() == now.strftime("%b").lower() and due.year > now.year):
        return
    wall = now.replace(tzinfo=due.tzinfo)
    if "YEARLY" in rule or rule == "yearly":
        return
    if "MONTHLY" in rule or rule == "monthly":
        day = due.day
        due = due.replace(year=now.year)
        while due <= wall:
            due = next_occurrence(rule, due, day)
    else:
        step = timedelta(days=1 if rule == "daily" or "DAILY" in rule else 7)
        while due - step > wall:
            due -= step
    parsed["due_at"] = due


_VAGUE = re.compile(r"\b(?:some ?time|some ?day|whenever|eventually)\b", re.IGNORECASE)


def says_no_time(text: str) -> bool:
    """Whether the words promise a time and name none ("something sometime"):
    a parse of it must not invent tomorrow 9am (G14 j)."""
    return bool(_VAGUE.search(text or ""))


#: What to ask when neither a rule nor the model found a time.
ASK_WHEN = "When should it remind you? Add a day or a time, like \u201cfriday 9am\u201d."


def _no_time(text: str) -> dict:
    return {"text": text.strip() or "Reminder", "due_at": None, "priority": "normal", "ask": ASK_WHEN}


def _extract_json(content: str) -> dict | None:
    start = content.find("{")
    end = content.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        parsed = json.loads(content[start : end + 1])
    except (ValueError, TypeError, RecursionError):
        return None
    return parsed if isinstance(parsed, dict) else None


def parse_reminder(text: str, ollama, model_manager, now: datetime) -> dict:
    """Return {text, due_at: datetime, priority} parsed from natural language.

    An "in …" phrase is resolved here, before the model is asked. It is
    arithmetic, the answer does not vary with which model is installed, and it
    is the shape people actually type into Magic Add.
    """
    ruled = parse_relative(text, now)
    if ruled is not None:
        return ruled

    messages = [
        {"role": "system", "content": _SYSTEM.format(now=now.isoformat())},
        {"role": "user", "content": text},
    ]
    try:
        reply = ollama.chat(model_manager.utility_model(), messages, mode=presets.BACKGROUND_MODE)
    except Exception:  # noqa: BLE001  # any model failure degrades gracefully
        return _no_time(text)

    parsed = _extract_json(reply.get("content", "") if isinstance(reply, dict) else "")
    result = _no_time(text)
    if not parsed:
        return result
    if isinstance(parsed.get("text"), str) and parsed["text"].strip():
        result["text"] = parsed["text"].strip()[:500]
    priority = str(parsed.get("priority", "")).lower()
    if priority in PRIORITIES:
        result["priority"] = priority
    due_raw = parsed.get("due_at")
    if isinstance(due_raw, str):
        try:
            result["due_at"] = datetime.fromisoformat(due_raw.replace("Z", "+00:00"))
        except ValueError:
            return result  # not a time: asked
        result.pop("ask")
    return result


# --- the wording, through the composer (O8; INBOX 904 B03) -------------------------
#
# The owner, 2026-10-17: "Use composer to refine magic add on reminders like
# with bad sentence grammar and spelling mistakes and intent etc". Measured
# the same day on /reminders/parse with no model: "remnd me to cal mum tmrw at
# 5pm" was saved as "Remnd me to cal mum tmrw" due today, the day unread;
# "dont forget to water the plants every sunday" as "Dont forget to water
# the plants"; "pay the rent friday plz" as "Pay the rent plz". The rule (what
# a reminder's words are: the thing to do, said as a task) lives here; the
# engine (the speller, the proofreader) is the composer's.

#: How a sentence asks for a reminder, not what it is about.
_ASKING = re.compile(
    r"^(?:(?:can you |could you |please )?remind me (?:to |that |about )?|(?:do not|don'?t|dont) forget (?:to |that |about )?"
    r"|remember (?:to |that )?|note to self:? ?|todo:? ?|to do:? ?)?"
    r"(?:i (?:need|have|must|should|want|ought) to |i'?ve got to |i gotta |need to |have to |must )?",
    re.I,
)
_PLEASE_WORDS = ("thank you", "thanks", "please", "pls", "plz", "ty")


def _drop_please(said: str) -> str:
    """A closing "please" / "thanks" off the end, with the comma or space
    before it. A suffix check, not a regex over the whole line, so a long
    run of spaces cannot make it slow (CodeQL)."""
    tail = said.rstrip()
    tail = tail[:-1] if tail.endswith(".") else tail
    for word in _PLEASE_WORDS:
        if tail.lower().endswith(word):
            head = tail[: -len(word)]
            if head and (head[-1] == "," or head[-1].isspace()):
                return head.rstrip(", \t\n\r\f\v")
    return said
#: Real-word slips the speller cannot see: "too buy milk", "cal mum".
_TOO_VERB = re.compile(
    r"\btoo (buy|call|get|pay|go|do|see|make|take|send|book|finish|start|check|ask|pick|clean|cook|write|read|water|feed|"
    r"walk|email|text|ring|visit|fix|order|return|renew|cancel|prepare|bring|collect|post|print|sign|submit)\b",
    re.I,
)
_CAL = re.compile(r"\b([Cc])al (mum|mom|dad|nan|nana|gran|grandma|grandad|him|her|them|back|the|[A-Z]\w*)\b")


#: Hedges around a time ("probably around 7pm", "say 7:30", "at about 8"): the
#: time is the same without them, and they strand in the title if left. Only
#: "around/about/say" that sit right before a clock are dropped, so "remind me
#: about 3 things" keeps its "about".
_HEDGE = re.compile(r"\b(?:probably|maybe|perhaps|possibly|approximately|roughly)\b,?[ \t]*|\b(\w+)ish\b(?=\s*\d)", re.I)
_APPROX = re.compile(
    r"(?<=\bat )(?:around|about|approximately|roughly|say)\s+|(?<=\bby )(?:around|about|approximately|roughly|say)\s+|"
    r"(?<=\bin )(?:about|around|approximately|roughly)\s+(?=\d|an? |half|one|two|three|four|five|six|seven|eight|nine|ten)|"
    r"(?<=[,;] )(?:around|about|approximately|roughly|say)\s+(?=\d|noon\b|midnight\b|half\b|quarter\b)|"
    r"(?<=\s)(?:around|about|approximately|roughly|say)\s+(?=\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)|\d{1,2}:\d{2}|noon\b|midnight\b|half past\b|quarter (?:past|to)\b)",
    re.I,
)


#: "in too days", "in to weeks": the number's sound-alike, a real word the
#: speller leaves alone (L-general-182), read as the number before a unit.
_SOUNDS_TWO = re.compile(r"\b(in|for|after)\s+(?:too|to)\s+(?=(?:minutes?|mins?|hours?|hrs?|days?|weeks?|wks?|months?|years?)\b)", re.I)


_STARTING_MONTH = re.compile(rf"\b(?:starting|beginning)(?: in| from)? ({MONTH_ALT_LOWER})\b(?! (?:the )?\d)", re.I)


def heard(text: str) -> str:
    """The sentence as the reminder readers should read it: misspellings
    and shorthand put right ("tmrw" is tomorrow, so the day is read), and the
    hedges around a time taken off."""
    from tessellate.ai import question_noise

    tidy = question_noise.tidy(text or "") or (text or "")
    #: "Every week starting January" starts on its first day.
    tidy = _STARTING_MONTH.sub(r"from 1 \1", tidy)
    tidy = _SOUNDS_TWO.sub(r"\1 two ", tidy)
    return unhedged(question_noise.repair(tidy) or tidy)


def unhedged(text: str) -> str:
    """`text` without the hedges around a time ("probably around 7pm" is 7pm)."""
    said = _APPROX.sub("", _HEDGE.sub(lambda m: m.group(1) or "", text or ""))
    return " ".join(said.split()).replace(" ,", ",")


#: A place or a moment the sentence waits on ("when I get home", "once I'm in",
#: "before bed"): not a clock, so it is not kept in the title. The reminder
#: fires at the time said; the owner's example was "Do my tax return".
#: Matched against words already joined by single spaces (`without_conditions`),
#: so every gap is one literal space: nothing here can backtrack over a run of
#: whitespace (CodeQL 1795-1797).
_CONDITION = re.compile(
    r"(?:[,;] ?| |^)(?:when|once|as soon as|after) (?:i|we)(?:'m|\u2019m| am| get| got| come| came| arrive| arrived| reach| reached| wake up)"
    r"(?: (?:back )?(?:home|in|there|here|up|to work|to the office|at work|at home|in work|in the office|from work)| back)?\b"
    r"|(?:[,;] ?| |^)(?:before bed|after work|after dinner|after lunch|after breakfast|when i wake up)\b",
    re.I,
)
_HEDGES = frozenset({"probably", "maybe", "perhaps", "possibly", "around", "about", "roughly", "approximately", "say", "later", "then"})


def _without_trailing_hedges(text: str) -> str:
    """"..., probably around" off the end, word by word."""
    words = text.split(" ")
    while words and words[-1].strip(",;").lower() in _HEDGES | {""}:
        words.pop()
    return " ".join(words)


_LEAD_TO = re.compile(r"^(?:to|that) ", re.I)
_FORGET = re.compile(r"^(?:please\s+)?(?:don'?t|do not|dont) let me forget\s+(?:to |that |about )?|^(?:please\s+)?make sure (?:that )?i\s+", re.I)


def without_conditions(text: str) -> str:
    """A reminder's words without the place or moment it waits on ("when I
    get home") and the hedges a cut time stranded."""
    said = " ".join(text.split())
    if _CONDITION.search(said):
        said = _LEAD_TO.sub("", " ".join(_CONDITION.sub(" ", said).split()))
        said = _ASKING.sub("", said)
    return _without_trailing_hedges(said).replace(" ,", ",").strip(" ,;:")


def worded(text: str) -> str:
    """A reminder's words as a task: the asking taken off ("remind me to",
    "don't forget to", "I need to"), the please, real-word slips and
    misspellings put right, the first letter raised."""
    from tessellate.ai import proofread

    said = " ".join((text or "").split())
    said = _TOO_VERB.sub(lambda m: f"to {m.group(1)}", said)
    said = _FORGET.sub("", said)
    said = _ASKING.sub("", said)
    said = without_conditions(said)
    said = _drop_please(said)
    said = _CAL.sub(lambda m: f"{m.group(1)}all {m.group(2)}", said)
    said = proofread.proofread(said)[0].strip(" ,;:")
    return said[:1].upper() + said[1:] if said else (text or "")


_TIME_FIRST = ("every ", "each ", "a week ", "on ", "at ", "this ", "next ", "tomorrow", "today", "tonight", "in ", *WEEKDAYS_LOWER)


_REMINDER_HEADS = (
    "remind me", "remember to", "set me a reminder", "set a reminder", "make a reminder", "add a reminder",
    "create a reminder", "new reminder", "reminder", "don't let me forget", "dont let me forget", "do not let me forget",
    "schedule a reminder", "make me a reminder", "give me a reminder", "i need a reminder", "i want a reminder",
    "ping me", "alert me", "nudge me",
)


#: Words that may stand before "reminder" in an ask to start one (INBOX 1668):
#: "help me set a reminder", "can u help me make a remindr", "i want to add a
#: reminder", "please create a new reminder". At least one of `_ASK_VERBS`.
_ASK_VERBS = frozenset({
    "set", "make", "add", "create", "get", "schedule", "help", "put", "start", "new", "need", "want", "give", "do", "setup", "assist",
    "setting", "making", "adding", "creating", "getting", "scheduling", "putting", "starting",
})
_ASK_FILLER = frozenset({
    "me", "to", "with", "can", "could", "would", "will", "you", "u", "please", "pls", "plz", "i", "id", "like", "a", "an", "some",
    "my", "hey", "hi", "ok", "okay", "so", "um", "umm", "lets", "let", "s", "us", "up", "new", "another", "d", "ll", "just", "in", "on", "out",
})
#: What may stand after the word and still say nothing ("put a reminder in for me", "get me a reminder set up", "setting a reminder, help").
_ASK_TAIL = frozenset({"in", "up", "out", "set", "for", "me", "please", "pls", "plz", "help", "now", "thanks", "thx", "a", "new", "one", "go", "again"})
#: "I need to be reminded of something": an ask to start one, with nothing named.
_BE_REMINDED = re.compile(r"^(?:(?:[a-z]+,?\s+)?(?:i|we)\s*(?:need|want|have|got|'d like|would like|wanna)\s+(?:to\s+)?)?be\s+reminded\b(?P<rest>.*)$", re.I)
_VAGUE_REST = frozenset({"of", "about", "something", "anything", "a", "thing", "things", "stuff", "please", "pls", "to", "help"})


def _is_reminder_word(word: str) -> bool:
    """"reminder" or "reminders", typos included ("remindr", "remnder")."""
    if word in ("remind", "reminds", "reminded", "reminding"):
        return False
    #: A timer or an alarm is asked for as a reminder in the same time (R9-11).
    return word.startswith("remind") or bool(
        difflib.get_close_matches(word, ("reminder", "reminders"), n=1, cutoff=0.8)
    )


def _names_reminder(word: str, after: list[str]) -> bool:
    """The word names a reminder; a timer or an alarm with a length ("a timer for 40 minutes") is one in that time (R9-11)."""
    bare = re.sub(r"[^\w]", "", word.lower())
    return _is_reminder_word(bare) or (bare in ("timer", "alarm") and any(c.isdigit() for c in " ".join(after)))


def canonical_ask(text: str) -> str:
    """"help me set a reminder (for X)" and its class (any lead of ask words,
    any spelling of reminder) as "set a reminder (for X)"; `text` unchanged
    when it is not an ask to start a reminder. What follows the word is kept
    as typed, so the existing readers take the what and the when from it."""
    words = text.split()
    for at, word in enumerate(words[:8]):
        if not _names_reminder(word, words[at + 1:]):
            continue
        lead = [w for w in re.split(r"[^a-z]+", " ".join(words[:at]).lower().replace("'", " ")) if w]
        #: "I set a reminder yesterday" reports; "I want to set one" asks.
        reports = lead[:1] == ["i"] and (lead[1:2] or ["want"])[0] not in ("want", "need", "d", "ll", "like")
        if lead and not reports and set(lead) <= (_ASK_VERBS | _ASK_FILLER) and set(lead) & _ASK_VERBS:
            rest = " ".join(words[at + 1:])
            rest = re.sub(r"^(?:in\s+)?for me\b[\s,]*", "", rest, flags=re.I)
            if set(re.findall(r"[a-z]+", rest.lower())) <= _ASK_TAIL:
                rest = ""
            return f"set a reminder {rest}".strip()
        return text
    be = _BE_REMINDED.match(text.strip())
    if be and set(re.findall(r"[a-z]+", be.group("rest").lower())) <= _VAGUE_REST:
        return "set a reminder"
    return text


#: "schedule a study session for Saturday at 2pm": a session booked for a time is a reminder to have it
#: (`app_acts` makes it), never the day's plan (`composer_plan`, L-chat-464).
_SESSION = re.compile(
    r"^(?:(?:please|pls|can you|could you|would you)\s+)*(?:schedule|book|set up|plan)\s+(?:in\s+)?(?:a |an |my |the |some )?"
    r"(?P<what>[\w' -]{2,60}?)\s+(?:for|on|at)\s+(?P<when>.+)$", re.I)
_SESSION_WORDS = ("session", "class", "lesson", "workout", "review")


def session_ask(text: str) -> tuple[str, str] | None:
    """(the session, when) of an ask to book one, or None."""
    found = _SESSION.match(text)
    what = " ".join(found.group("what").split()).strip(" .!?\"'“”‘’") if found else ""
    return (what, found.group("when")) if what and what.lower().endswith(_SESSION_WORDS) else None


def reminder_head(text: str) -> tuple[str, str | None]:
    """The text with a time said first moved last (where the time readers
    look), and the reminder phrase it opens with, or None."""
    text = canonical_ask(recognise_reminders.wake_me(text))
    low = text.lower()
    cut = low.find(" remind me ")
    if 0 < cut <= 40 and low.startswith(_TIME_FIRST):
        text = f"{text[cut + 1:]} {text[:cut]}"
        low = text.lower()
    head = next((w for w in _REMINDER_HEADS if low == w or low.startswith((w + " ", w + ":"))), None)
    if head is None and (said := in_passing(text)):
        return said, "remind me"
    return text, head


# --- a reminder wished for in passing (INBOX 1459) ------------------------------
#
# "right, I need to do my tax return, should probs set a reminder" was searched
# for as notes. Read as "remind me to do my tax return": the wish can come
# anywhere in the sentence, and its task is either said after it ("set a
# reminder to renew my passport") or named in the clause before ("I need to
# call the bank, remind me"). Every pattern runs on single-spaced text of at
# most a few hundred characters and holds no nested repeat.

_SLANG = {"probs": "probably", "prolly": "probably", "probly": "probably", "prob": "probably",
          "gotta": "got to", "gonna": "going to", "wanna": "want to", "dont": "don't", "pls": "please"}
_SLANG_WORD = re.compile(r"\b(?:probs|prolly|probly|prob|gotta|gonna|wanna|dont|pls)\b", re.I)
_WISH = re.compile(
    r"\b(?:(?P<set>(?:set|make|add|create|get|schedule) (?:me |myself )?(?:a |an )?reminder|remember to)"
    r"|(?P<ask>remind me|(?:don't|do not) let me forget|(?:need|want) a reminder))\b",
    re.I,
)
#: Said before "set a reminder" or "remember to", these make it a wish, not a
#: report ("I set a reminder to call mum" is done; "I should" is not yet).
_MODAL = re.compile(
    r"\b(?:should|must|need to|have to|got to|ought to|better|want to|going to|will|can you|could you|would you|please|let's|lets)\b"
    r"|'ll\b",
    re.I,
)
_NOT = re.compile(r"\b(?:don't|do not|didn't|did not|no need|never|won't|not)\b", re.I)
_ASKED = re.compile(r"^(?:what|who|where|when|how|why|which|did|do|does|have|has|is|are|was|were|whether|if)\b", re.I)
_CLAUSE = re.compile(r"[,;.] ?| (?:and|so|but|then) ")
_OPENER = re.compile(r"^(?:right|ok|okay|so|um|uh|well|hmm|oh|alright|anyway|yeah|yep)\b,? ?", re.I)
_INTENDS = re.compile(
    r"^(?:i|we) (?:really |probably |definitely |just )?(?:need to|have to|got to|'ve got to|must|should|ought to|want to|"
    r"am going to|'m going to|are going to|'re going to|will|'ll) (?:probably |really )?",
    re.I,
)
#: Only whether a time is said is read against it, never the time itself.
_ANY_DAY = datetime(2026, 1, 1, 9, 0)
_TASK_LEAD = re.compile(r"^(?:me )?(?:to|that|about|of) ", re.I)


def _unslanged(text: str) -> str:
    said = " ".join(text.replace("\u2019", "'").split())
    return _SLANG_WORD.sub(lambda m: _SLANG[m.group(0).lower()], said)


def _task_before(clauses: list[str]) -> str:
    """The task an earlier clause names ("I need to do my tax return" is "do
    my tax return"), the nearest first; "" when none says one."""
    for clause in reversed(clauses):
        clause = _OPENER.sub("", clause.strip())
        found = _INTENDS.match(clause)
        if found and clause[found.end():].strip():
            return clause[found.end():].strip()
    return ""


def _wished(said: str, wish: re.Match) -> bool:
    """Whether the clause holding the wish asks for it: not negated, and for
    "set a reminder" or "remember to", said with a should or as a request."""
    clause = _CLAUSE.split(said[: wish.start()])[-1]
    if _NOT.search(clause) and not wish.group(0).lower().startswith(("don't", "do not")):
        return False
    return bool(wish.group("ask")) or not _OPENER.sub("", clause).strip() or bool(_MODAL.search(clause))


def in_passing(text: str) -> str | None:
    """"remind me to <task>[ <when>]" for a sentence that wishes for a
    reminder in passing, else None (a question, a report, a refusal, or a
    wish with no task named anywhere in it)."""
    said = _unslanged(text)
    wish = _WISH.search(said)
    if not wish or wish.start() == 0 or said.endswith("?") or _ASKED.match(_OPENER.sub("", said)) or not _wished(said, wish):
        return None
    after = said[wish.end():].strip(" ,.;:")
    if after and _ASKED.match(after):
        return None
    if after and wish.group(0).lower() == "remember to":
        #: "I need to remember to water the plants on Thursday" is a dated
        #: nudge to oneself, offered by the chip (`reminder_suggest`, audit
        #: 1029); with no time said, it is a reminder to ask the time of.
        return None if read_by_rule(after, _ANY_DAY) else f"remind me to {after}"
    if _TASK_LEAD.match(after):
        return unhedged(f"remind me to {_TASK_LEAD.sub('', after)}")
    task = _task_before(_CLAUSE.split(said[: wish.start()])[:-1])
    if not task:
        return None
    when_said = re.sub(r"^(?:for|on) ", "", after, flags=re.I)
    return unhedged(f"remind me to {task} {when_said}".strip())


def due_said(text: str, local_now: datetime) -> dict | None:
    """The time a line's own words name, with no model: `{"due_at"}`, `{"ask"}` when it names two, or None."""
    from tessellate.ai import when

    text = heard(text)
    return parse_relative(text, local_now) or when.parse_reminder_text(text, local_now)
