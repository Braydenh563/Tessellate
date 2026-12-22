"""The readers for reminders, tags and moves: "remind me to call Sam on Friday", "tag the boiler note urgent", "put the budget note in Money".

Moved out of `commands.py` whole (L-world-class-914, a pure move); `commands` imports these names.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from tessellate.ai import recognise_reminders, reminder_detail, reminder_parser, when
from tessellate.ai.commands_when import _ahead
from tessellate.ai.recognise_repeats import rule_words
from tessellate.core.lazyre import lazy_compile
from tessellate.ai.commands_text import (ASKING, _THESE, _bare_target, _cap, _drop_article, _one_target, _split_last, _tags, _target)


_reminder_head = reminder_parser.reminder_head


def _without_lead(text: str, leads: tuple[str, ...], *, once: bool = True) -> str:
    for lead in leads:
        if text.lower().startswith(lead):
            text = text[len(lead):]
            if once:
                break
    return text


_DANGLING = frozenset({"before", "by", "on", "until", "at", "after"})


def _without_dangling(words: str) -> str:
    """"renew rego before 3 december": the date came off, its joining word stays behind."""
    tail = words.rstrip().rsplit(" ", 1)
    return tail[0] if len(tail) == 2 and tail[1].lower() in _DANGLING else words


def _as_typed_case(said: str, rest: str) -> str:
    """As typed: the time parser raises the first letter for the stored
    reminder; the object is said back in the person's own case."""
    return said[:1].lower() + said[1:] if rest[:1].islower() else said


def _bare_reminder(head: str) -> dict | None:
    """"set a reminder" alone is asked what and when (INBOX 1507); "ping me"
    alone is not yet a request, and the bare word lists them (INBOX 1357 B)."""
    if "remind" not in head or head.strip(" .").lower() in ("reminder", "reminders", "a reminder"):
        return None
    return {"intent": "reminder", "text": "", "said": "", "due_at": None, "time_given": False, "no_subject": ""}


def _repeat_of(parsed: dict | None) -> dict:
    """The stored repeat a reminder sentence said ("every day at 8"), as the key it travels under."""
    return {"recurring": parsed["recurring"]} if parsed and parsed.get("recurring") else {}


_CLOCK = r"\d{1,2}(?::\d\d)?\s?(?:am|pm|a\.m\.|p\.m\.)?"
_WINDOW = re.compile(rf"\s*\b(?:between|from)\s+(?P<a>{_CLOCK})\s+(?:and|to|until|till|-)\s+(?P<b>{_CLOCK})(?![\d:])", re.I)


def _clock_window(rest: str) -> tuple[str, str]:
    """"call mum tomorrow between 8 and 10": the reminder is for the start of the window, so the sentence is read
    as "at 8" and the window stays in the words (L207: it was read as 9 with the numbers dropped from the text)."""
    found = _WINDOW.search(rest)
    if not found or re.search(r"\bat \d", rest, re.I):
        return rest, ""
    sign = found[0].lower().lstrip().startswith("from")
    if sign and not re.search(r"[ap]m|[ap]\.m|:", found["a"] + found["b"], re.I):
        return rest, ""  # "pages from 3 to 5" is not a time
    start, end = found["a"].strip(), found["b"].strip()
    if not re.search(r"[ap]", start, re.I) and (meridiem := re.search(r"([ap])\.?m", end, re.I)):
        start += f"{meridiem.group(1).lower()}m"  # "between 2 and 4pm" is 2pm
    return re.sub(r"\s+", " ", f"{rest[: found.start()]} at {start} {rest[found.end():]}").strip(), f" between {found['a'].strip()} and {end}"


#: "... the day before", "... an hour before" with no thing it is before: a reminder whose time is still to ask.
_BEFORE_TAIL = re.compile(r"(?<=\s)(?:the (?:day|night|week|morning|evening) before|(?:an?|one|1) (?:hour|hr) before)\s*$", re.I)


def _read_when(rest: str, now: datetime, locale: str | None) -> tuple[str, dict | None]:
    """`rest` with a "between 8 and 10" window read as its start, and the time and words it says (or None)."""
    rest, detail = reminder_detail.split(rest)
    rest, window = _clock_window(rest)
    parsed = reminder_parser.parse_relative(rest, now) or when.parse_reminder_text(rest, now, locale=locale)
    if parsed is not None:
        #: "with Sam", "location: ...", "mark it critical" (L-general-750, 751): the fields `set_reminder` takes, not words of the reminder.
        parsed = {**parsed, "text": (reminder_parser.without_conditions(parsed["text"]) or parsed["text"]) + window, **detail}
    return rest, parsed


def _before_without_a_time(rest: str, about: bool) -> dict | None:
    """"about the dentist the day before" says what, not which day: asked for the day, never guessed (L49)."""
    before = _BEFORE_TAIL.search(rest)
    head = rest[: before.start()].rstrip() if before else ""
    if not head.strip(" ,.;:-"):
        return None
    what = _without_lead(head.strip(" ,.;:-"), ("to ", "about ", "that ", "for "), once=False)
    return {"intent": "reminder", "text": _cap(what)[:500], "said": what[:500], "due_at": None, "time_given": False, **({"thing": True} if about else {})}


#: "at 930", "at 1045": a clock typed without its colon (the owner's log, 2026-11-22). Four digits read as a
#: clock only up to 12:59, so "at 2027" stays a year.
_BARE_CLOCK = re.compile(r"\b(at|by|from|until|till) (0?[1-9]|1[0-2])([0-5]\d)\b(?![:\d])", re.I)
#: A new sentence after the reminder ("... at 930?? they come out at 10pm") is a fact about it, not its time.
#: Only a lowercase opening counts, so "Dr. Smith" stays in the words.
_SENTENCE_END = "?!."


def _fact_split(rest: str) -> list[str]:
    """`rest` cut once at the first run of ?!. followed by space and a lowercase letter.

    A scan, not a regex: each character is read once, so a long run of "!" costs nothing (CodeQL 2354,
    where `\\s*[?!.]+\\s+` retried from every character of the run)."""
    i, n = 0, len(rest)
    while i < n:
        if rest[i] not in _SENTENCE_END:
            i += 1
            continue
        j = i
        while j < n and rest[j] in _SENTENCE_END:
            j += 1
        k = j
        while k < n and rest[k].isspace():
            k += 1
        if k > j and k < n and "a" <= rest[k] <= "z":
            return [rest[:i].rstrip(), rest[k:]]
        i = j
    return [rest]


def _with_colons(rest: str) -> str:
    return _BARE_CLOCK.sub(lambda m: f"{m[1]} {int(m[2])}:{m[3]}", rest)


def _split_fact(rest: str) -> tuple[str, str]:
    parts = _fact_split(rest)
    if len(parts) < 2 or not parts[0].strip() or not parts[1].strip(" ?!."):
        return rest, ""
    return parts[0], parts[1].strip(" ?!.")


def _read_when_or_fact(rest: str, fact: str, now: datetime, locale: str | None) -> tuple[str, dict | None, str]:
    """The time in the request, or in its second sentence ("call mum? at 6pm": the two are one request)."""
    rest, parsed = _read_when(rest, now, locale)
    if parsed is None and fact:
        rest, parsed = _read_when(f"{rest.rstrip(' ?!.')} {fact}", now, locale)
        fact = ""
    return rest, parsed, fact


def _both(rest: str, now: datetime) -> dict | None:
    """Two reminders in one sentence, each with its own time: the first, carrying the second as `also`."""
    acts = [
        {
            "intent": "reminder", "text": _cap(words)[:500], "said": words[:500], "due_at": one["due_at"], "time_given": _ahead(one["due_at"], now),
            "clock_unsaid": bool(one.get("clock_unsaid")), **_repeat_of(one),
        }
        for one in recognise_reminders.both_reminders(rest, now)
        for words in (_as_typed_case(reminder_parser.worded(one["text"]), rest),)
    ]
    return {**acts[0], "also": acts[1]} if acts and all(a["time_given"] for a in acts) else None


def set_step(parsed: dict, when_said: str, said: str) -> tuple[str, dict]:
    """The card's line for one reminder, and what `set_reminder` is given, its repeat with both (R9-12)."""
    again = rule_words(parsed["recurring"]) if parsed.get("recurring") else ""
    label = f"{'Add a task due' if parsed.get('task') else 'Remind you'} {when_said}{f', then {again}' if again else ''}: {said}{reminder_detail.says_in_brackets(parsed)}"
    repeat = {"recurring": parsed["recurring"]} if again else {}
    return label, {"text": parsed["text"], "due_at": parsed["due_at"].isoformat(), **repeat, **reminder_detail.said(parsed)}


def both_planned(plans: list[dict], card: Callable[..., dict]) -> dict:
    """Two reminders' plans as one: a card with both steps, or the lines of the ones already set."""
    first, second = (plan.get("card") for plan in plans)
    line = " ".join(plan["line"] for plan in plans)
    if not (first and second):
        return {"line": line, **({"card": first or second} if first or second else {})}
    label = f"{first['label']}, and {second['label'][:1].lower()}{second['label'][1:]}"
    asked = any(plan.get("duplicate") for plan in plans)
    both = card(label, first["steps"] + second["steps"], items=first["items"] + second["items"])
    return {"line": line if asked else f"{label}.", "card": both, **({"duplicate": True} if asked else {})}


def _gap_or_unread(rest: str, parsed: dict | None, now: datetime) -> dict | None:
    """A time that is not usable as said: a gap the reminder asks about, or a phrase it cannot read (L-chat-550)."""
    if parsed is not None and parsed.get("ask"):
        if both := _both(rest, now):
            return both
        return {"intent": "reminder", "text": parsed["text"], "said": parsed["text"], "due_at": None, "time_given": False, "ask": parsed["ask"]}
    gap = _reminder_gap(rest, parsed, now)
    if gap is not None:
        return gap
    if unread := _unreadable_time(rest, parsed, now):
        return {"intent": "reminder", "text": rest[:500], "said": rest[:500], "due_at": None, "time_given": False, "unreadable": unread}
    return None


def _reminder(text: str, now: datetime, locale: str | None = None) -> dict | None:
    text, head = _reminder_head(text)
    if head is None:
        return None
    rest = text[len(head):].strip(" :,-")
    if head == "remind me" and ASKING.match(rest):
        return None
    about = rest.lower().startswith("about ")
    rest = _without_lead(rest, ("to ", "2 ", "about ", "that ", "for "))
    if not rest or rest.lower() in _LEAD_ALONE:
        return _bare_reminder(head)
    rest = reminder_parser.unhedged(_with_colons(rest))
    rest, fact = _split_fact(rest)
    if (unanchored := _before_without_a_time(rest, about)) is not None:
        return unanchored
    rest, parsed, fact = _read_when_or_fact(rest, fact, now, locale)
    if (gap := _gap_or_unread(rest, parsed, now)) is not None:
        return gap
    if parsed is None:
        if about:
            # "Remind me about my trip" with no time is a question as often
            # as a request; a reminder needs the time said.
            return None
        #: No time said: asked once ("Remind you when?"), never guessed as tomorrow
        #: at 9 (decisions 48 and 50, the owner's pick 2026-11-12).
        due, said, words = None, False, rest
    else:
        due, said, words = parsed["due_at"], True, parsed["text"]
    words = _without_lead(words, ("to ", "about ", "that ", "for "), once=False)
    words = _without_dangling(words.rstrip(" ?!."))
    if fact:
        words = f"{words.strip(' ,.;:-')} ({fact})"
    said_words = _as_typed_case(words.strip(" ,.;:-"), rest)
    words = _cap(words)
    if not words:
        return None
    return {
        "intent": "reminder", "text": words[:500], "said": said_words[:500], "due_at": due, "time_given": said and _ahead(due, now),
        "clock_unsaid": bool(parsed and parsed.get("clock_unsaid")),
        **_repeat_of(parsed),
        **reminder_detail.said(parsed or {}),
    }


_MONTH_NAMES = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_DAY_MONTH = lazy_compile(
    r"\b(?:(?P<d1>\d{1,2})(?:st|nd|rd|th)?(?: of)? (?P<m1>%s)|(?P<m2>%s) (?P<d2>\d{1,2})(?:st|nd|rd|th)?)\b"
    % ("|".join(_MONTH_NAMES), "|".join(_MONTH_NAMES)),
    re.I,
)


#: "remind me to": the lead word alone says no task.
_LEAD_ALONE = frozenset({"to", "about", "that", "for", "2"})
_BAD_CLOCK = re.compile(r"\bat (\d{1,2}):(\d{2})\b(?!\s*(?:am|pm))", re.I)
_NEGATIVE_SPAN = re.compile(r"\bin (-\d+(?:\.\d+)? ?[a-z]+)", re.I)
_PAST_WORD = re.compile(r"\b(yesterday|last (?:night|week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b", re.I)


def _unreadable_time(rest: str, parsed: dict | None, now: datetime) -> str:
    """The time said that cannot be a reminder's, named back ("25:00 is not a time"); "" when it can (L-chat-550)."""
    if clock := next((m for m in _BAD_CLOCK.finditer(rest) if int(m[1]) > 23 or int(m[2]) > 59), None):
        return f"{clock[1]}:{clock[2]} is not a time"
    if span := _NEGATIVE_SPAN.search(rest):
        return f"{span[1]} is not a time ahead"
    word = _PAST_WORD.search(rest)
    if word and parsed is not None and parsed["due_at"] < now and not parsed.get("recurring"):
        return f"{word[1].capitalize()} has passed"
    return ""


def _impossible_day(text: str) -> str:
    """"31 February" when `text` names a day its month does not have, else ""."""
    for m in _DAY_MONTH.finditer(text):
        day, month = int(m["d1"] or m["d2"]), (m["m1"] or m["m2"]).lower()
        if not 1 <= day <= _MONTH_DAYS[_MONTH_NAMES.index(month)]:
            return f"{day} {month.capitalize()}"
    return ""


def _reminder_gap(rest: str, parsed: dict | None, now: datetime) -> dict | None:
    """A reminder that cannot be set as said, asked rather than guessed
    (audit 1028 E26): only a time ("set a reminder for 5pm" stored "5pm" as
    its words), or a day its month does not have ("31 February")."""
    if parsed is not None and parsed["text"].strip(" .,").lower() == rest.strip(" .,").lower():
        return {"intent": "reminder", "text": "", "said": "", "due_at": parsed["due_at"], "time_given": True, "no_subject": rest.strip(" .,")}
    impossible = _impossible_day(rest) if parsed is None else ""
    if impossible:
        return {"intent": "reminder", "text": rest[:500], "said": rest[:500], "due_at": None, "time_given": False, "impossible": impossible}
    return None


def _tag(text: str) -> dict | None:
    low = text.lower()
    if low.startswith(("tag ", "label ")):
        body = text.split(" ", 1)[1]
        return _tag_with(body) or _note_then_tags(body) or _tag_hashed(body) or _tag_these(body)
    added = _tag_added(text)
    if added:
        return added
    placed = _tag_placed(text)
    if placed:
        return placed
    if low.startswith("give "):
        #: "give my gym log the tag fitness"
        split = _split_last(text[len("give "):], (" the tag ", " the tags ", " the label ", " a tag ", " a label "))
        if split:
            target, tags = split
            found = _target(target) or _bare_target(target)
            if found and _tags(tags):
                return {"intent": "tag", **found, "tags": _tags(tags)}
    return None


def _tag_added(text: str) -> dict | None:
    """"add the tag finance to the expenses note"."""
    low = text.lower()
    for lead in ("add the tags ", "add the tag ", "add tags ", "add tag ", "add the label ", "add label ", "add a tag ", "add a label "):
        if low.startswith(lead):
            split = _split_last(text[len(lead):], (" to ",))
            if split:
                tags, target = split
                found = _target(target) or _bare_target(target)
                if found and _tags(tags):
                    return {"intent": "tag", **found, "tags": _tags(tags)}
    return None


#: Ways to put a tag on a note that do not start with the word "tag":
#: (lead, the words that split the tag from the note).
_TAG_PLACING = (("put the tag ", " on "), ("put tag ", " on "), ("put the label ", " on "), ("stick the tag ", " on "), ("mark ", " with "))


def _tag_placed(text: str) -> dict | None:
    """"put the tag recipes on my sourdough notes", "mark the passport note with #travel"."""
    low = text.lower()
    for lead, sep in _TAG_PLACING:
        if not low.startswith(lead):
            continue
        split = _split_last(text[len(lead):], (sep,))
        if not split:
            return None
        first, second = split
        tags, target = (second, first) if lead == "mark " else (first, second)
        if lead == "mark " and "#" not in tags:
            return None
        found = _target(target) or _bare_target(target)
        return {"intent": "tag", **found, "tags": _tags(tags)} if found and _tags(tags) else None
    return None


def _tag_with(body: str) -> dict | None:
    """"tag my trip notes with travel": the notes, then "with", the tags."""
    split = _split_last(body, (" with ", " as "))
    if not split:
        return None
    target, tags = split
    for lead in ("the tags ", "the tag ", "tags ", "tag "):
        if tags.lower().startswith(lead):
            tags = tags[len(lead):]
    found = _target(target) or _bare_target(target)
    return {"intent": "tag", **found, "tags": _tags(tags)} if found and _tags(tags) else None


def _tag_hashed(body: str) -> dict | None:
    """"tag my gym notes #fitness": the notes, then tags written with a hash and no "with" (CHAT_PLAN X2)."""
    tail = re.search(r"((?:\s#[\w-]+)+)\s*$", " " + body)
    if not tail or not body[: len(body) - len(tail.group(1).strip())].strip():
        return None
    found = _target(body[: len(body) - len(tail.group(1).strip())].strip())
    tags = _tags(tail.group(1))
    return {"intent": "tag", **found, "tags": tags} if found and tags else None


def _tag_these(body: str) -> dict | None:
    """"tag these travel": the attached notes."""
    for these in sorted(_THESE, key=len, reverse=True):
        if body.lower().startswith(these + " "):
            tags = _tags(body[len(these):])
            if tags:
                return {"intent": "tag", "these": True, "single": _THESE[these], "tags": tags}
    return None


def _note_then_tags(body: str) -> dict | None:
    """"tag the dentist note health": the note, then the tags, no "with"."""
    numbered = re.match(r"((?:the |this |my )?(?:note|entry)(?: (?:number|no\.?))? ?#?\d{1,9}|#\d{1,9}) (.+)$", body, re.I)
    if numbered and (found := _target(numbered.group(1))) and (tags := _tags(numbered.group(2))):
        return {"intent": "tag", **found, "tags": tags}  # "tag note 12 gym" (L71)
    cut = body.lower().rfind(" note ")
    if cut <= 0:
        return None
    found = _one_target(body[: cut + len(" note")].strip())
    tags = _tags(body[cut + len(" note "):])
    return {"intent": "tag", **found, "tags": tags} if found and tags else None


#: Every way to start a filing; the flag says a note's title alone names it
#: ("shift the tokyo trip note to travel"), which "put" and "send" do not.
_MOVE_VERBS = {
    "move ": True, "file ": True, "shift ": True, "categorise ": True, "categorize ": True, "recategorise ": True,
    "recategorize ": True, "change the category of ": True, "set the category of ": True, "change the folder of ": True,
    "put ": False, "send ": False,
}
_BIN_WORDS = {"bin", "the bin", "trash", "the trash", "recycle bin", "the recycle bin"}


#: The daily note said as a place: the starter acts' append, never a category named so.
_DAILY_NOTE = lazy_compile(r"^(?:(?:today'?s|the|my|the day'?s) daily|today'?s|the day'?s) (?:note|journal)$|^my (?:journal|diary)$")


def _move_category(category: str) -> str:
    """The category a move names, cleaned, or "" when it names none (the bin,
    the daily note, a sentence)."""
    said = category.strip().lower()
    category = _drop_article(category.strip())
    low_cat = category.lower()
    if _DAILY_NOTE.match(low_cat) or _DAILY_NOTE.match(said):
        return ""  # "put it in today's note" appends to the daily note (starter acts), it is no category
    for tail in (" category", " folder"):
        if low_cat.endswith(tail):
            category = category[: -len(tail)]
    if category.lower().startswith("category "):
        category = category[len("category "):]
    category = category.strip(" '\"")
    return "" if not category or category.lower() in _BIN_WORDS or len(category) > 120 else category


def _move(text: str) -> dict | None:
    low = text.lower()
    verb = next((v for v in _MOVE_VERBS if low.startswith(v)), None)
    if verb is None:
        return None
    split = _split_last(text[len(verb):], (" to ", " into ", " in ", " under ", " as "))
    if not split:
        return None
    target, category = split
    found = _target(target) or (_bare_target(target) if _MOVE_VERBS[verb] else None)
    if not found or category.lower() in ("top", "the top"):
        return None
    category = _move_category(category)
    if not category:
        return None
    return {"intent": "move", **found, "category": category}


#: "change the dentist to 19 December": a day or clock time as the new value is a reschedule (L-chat-500).
_CHANGE_TO = re.compile(r"^(?:change|switch|shift|set|make) (?:the |my )?(?P<what>.+?)(?: reminder)? (?:to|for) (?P<when>.+)$", re.I)
_A_DAY = re.compile(
    rf"\b(?:tomorrow|tonight|today|next \w+|{'|'.join(_MONTH_NAMES)}|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{{1,2}}(?::\d\d)?\s?(?:am|pm)\b|\b\d{{1,2}}:\d\d\b", re.I
)


def _change_to_day(text: str, time_of) -> dict | None:  # noqa: ANN001
    said = _CHANGE_TO.match(text)
    if not said or not _A_DAY.search(said["when"]) or re.search(r"\b(?:note|category|folder|tag|theme|name|title)\b", said["what"], re.I):
        return None
    due = time_of(said["when"])
    return {"intent": "reschedule", "about": said["what"], "due_at": due, "said": said["when"], "day_only": recognise_reminders.day_only(said["when"])} if due else None


def _move_or_reschedule(text: str, time_of) -> dict | None:  # noqa: ANN001
    """"move the doctor appointment to Saturday" names a time, not a category: it
    reschedules, and a move never makes a category called "Saturday" (L-chat-328)."""
    found = _move(text)
    if found is None:
        return _change_to_day(text, time_of)
    if re.search(r"\b(?:category|folder)\b", text, re.I):
        return found
    due = time_of(found["category"])
    if due is None:
        return found
    if found.get("these") or not found.get("about"):
        return None
    return {"intent": "reschedule", "about": found["about"], "due_at": due, "said": found["category"], "day_only": recognise_reminders.day_only(found["category"])}
