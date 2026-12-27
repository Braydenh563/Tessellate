"""A short follow-up said in words the note answers in other words (audits a1, b1, c1 of 2026-12-22).

"When do we leave?" after the Japan trip asks for the dates the note writes; "who owns it" for the line
"Owner: Sam Lee"; "and the to-do list?" for its open boxes. Read as typed, each searched for "leave",
"owns" and "list", and found another note or none. The framed note's own words decide: a rule holds only
when the note has the thing asked for, and the question it stands for is one the composer already answers.
The server reads the notes the frame names, visible ones only, and calls `carry`; nothing here is client
input past the typed words. No model; the same with one on. Never imports `composer_dialogue`.
"""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, timedelta

from tessellate.core import task_line
from tessellate.ai.recognise_windows import spoken_counts
from tessellate.core.calendar_words import MONTH_ALT_LOWER, WEEKDAY_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:and|so|but|ok|okay|also)[, ]+)*"
_WE = r"(?:we|i|they|you)"
_OPEN_BOX = task_line.OPEN_TASK
_MONEY = r"[$€£]\s?\d|\b\d[\d,.]* (?:dollars|euros|pounds)\b"
_ANY_DATE = (
    r"\b\d{1,2}(?:st|nd|rd|th)?(?: to \d{1,2}(?:st|nd|rd|th)?)? (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    r"|\b(?:" + MONTH_ALT_LOWER + r") \d"
)
#: "who owns it" to the noun a note labels the person with: each is tried in turn.
_ROLES = (
    (r"owns", ("owner",)), (r"leads|is leading|is in charge of|runs|is running|is responsible for", ("lead", "owner", "manager", "pm")),
    (r"manages|is managing", ("manager", "pm", "owner", "lead")),
)
#: (the follow-up, what the note must say, what it must not say since the typed words then find it, the question).
_RULES: tuple[tuple[re.Pattern, str, str, str], ...] = (
    (lazy_compile(_LEAD + rf"when (?:do|are|will|did|is|does) {_WE} (?:leav|go|get back|be back|com(?:e|ing) (?:back|home)|return|arriv|fly|set(?:ting)? off|head|travel)\w*(?: (?:off|out|home|back|there))?$", re.I),
     _ANY_DATE, r"\b(?:leav|return|fly|arriv|set off)", "when is {thing}?"),
    (lazy_compile(_LEAD + r"(?:how much (?:will|does|did|would|is|was) (?:it|that|this|the trip|everything)(?: all)?(?: going to)?(?: cost)?(?: us| me)?|how much money (?:do|will) (?:we|i) need|what(?:'s| is| will) (?:it|that) (?:going to )?cost)$", re.I),
     r"\bbudget\b", r"\bcosts?\b|\bprice", "what is the budget for {thing}?"),
    #: "and the to-do list", "the open tasks"; "my tasks" and a bare "tasks" are the app's own.
    (lazy_compile(r"^(?:(?:and|so|but|ok|okay|also|what about|how about|what(?:'s| is| are))[, ]+)*(?:the|any) (?:to-?dos?(?: list)?|to do list|tasks?|checklist|open (?:items|tasks)|action items|next steps)$", re.I),
     _OPEN_BOX, "", "what is left to do on {thing}?"),
    (lazy_compile(_LEAD + r"how much (?:is |do (?:i|we) have |have (?:i|we) got )?(?:left|remaining)(?: over)?$", re.I),
     r"\b(?:spent|budget)\b", "", "how is {thing} doing?"),
)
_WHO = lazy_compile(_LEAD + r"who (?P<verb>[a-z ]+?) (?:it|that|this)$", re.I)
#: "and the oven temperature?": a property named by its noun. Read as the last question asked again of a new
#: subject it was "how long is the oven temperature"; a property has a question of its own.
_PROPERTY = lazy_compile(
    _LEAD + r"(?:(?:what|how) about |(?:what|how much)(?:'s| is| was) )?(?:the |its )?(?P<x>(?:[a-z]+ )?(?P<head>temperature|temp|price|cost|budget|deadline|owner|address|serial(?: number)?|pressure|due date))$", re.I)
#: What a note writes the property as, when not by its own name.
#: "It costs 320": a price a note writes with no currency after its cost word (L-chat-3402).
PRICED = _MONEY + r"|\b(?:costs?|priced at|paid|charged)\b[^.\n\d]{0,12}\d"
_WRITTEN = {"temperature": r"\b\d+\s?°?\s?[cf]\b", "temp": r"\b\d+\s?°?\s?[cf]\b", "price": PRICED, "cost": PRICED, "due date": r"\bdue\b"}
#: The baking step's words: a recipe writes "Bake at 250 C", not "oven temperature".
_OVEN = lazy_compile(r"\b(bake|roast)\b[^.\n]*\d+\s?°?\s?[cf]\b", re.I)
#: A person the notes never named ("who is my GP", then "where does she work"): asked of the note itself.
_WORKS = lazy_compile(_LEAD + r"where (?:does|is|did|was) (?:she|he|they) (?:work|based|practi[cs]e|working)(?: at| from| now)?$", re.I)
_CHARGED = lazy_compile(_LEAD + r"(?:how much|what) (?:did|does|will|would) (?:she|he|they) (?:charge|cost|want|ask)(?: for (?:it|that))?(?: me| us)?$", re.I)
#: "the second one", asked for whole.
_NTH_ONE = lazy_compile(_LEAD + r"(?:(?:tell me (?:more )?about|(?:what|how) about|what(?:'s| is| does)|show me|open|read(?: me)?) )?the (?P<n>first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th) (?:one|note)(?: say| about)?$", re.I)
_COUNT = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4}
_WORDS = ("first", "second", "third", "fourth", "fifth")


def plain(question: str) -> str:
    """The typed words with their spaces and end marks tidied."""
    return " ".join((question or "").replace("’", "'").split()).rstrip("?.! ")


def _by_role(said: str, body: str, thing: str) -> str:
    found = _WHO.match(said)
    nouns = next((n for verbs, n in _ROLES if found and re.fullmatch(verbs, found.group("verb"), re.I)), ())
    noun = next((n for n in nouns if re.search(rf"\b{n}\b", body)), "")
    return f"who is the {noun} of {thing}?" if noun else ""


def _by_property(said: str, body: str, thing: str) -> str:
    found = _PROPERTY.match(said)
    if not found:
        return ""
    head, named = found.group("head").lower(), found.group("x").lower()
    if head.startswith("temp") and (oven := _OVEN.search(body)):
        if named != head and not named.startswith(("oven", "bak", "roast")):
            return ""
        return f"what temperature do I {oven.group(1).lower()} at?"
    #: "the wedding budget" names its own subject unless the note says it too.
    if named != head and named[: -len(head)].strip() not in body:
        return ""
    if head in body or re.search(_WRITTEN.get(head, r"(?!)"), body):
        return f"what is the {named} of {thing}?"
    return ""


def names_no_subject(question: str) -> bool:
    """Whether a question asks for a property alone ("what's the budget"), so it leans on what was asked before."""
    found = _PROPERTY.match(plain(question))
    return bool(found) and found.group("x") == found.group("head")


def _elsewhere(said: str, thing: str) -> tuple[str, int] | None:
    """"what's the budget?" after the Harbor launch, whose note has none: asked of Harbor, over every note."""
    found, name = _PROPERTY.match(said), re.search(r"\b[A-Z][\w'-]+(?: [A-Z][\w'-]+)*", thing)
    return (f"what is the {found.group('head').lower()} for {name.group(0)}?", 0) if name and names_no_subject(said) and found else None


def carry(question: str, thing: str, notes: list[tuple[int, str]]) -> tuple[str, int] | None:
    """(the question `question` stands for, the note it is asked of or 0 for a search), over the notes the last
    answer used, its lead first; None when no rule holds and the other readers have it."""
    said = plain(question)
    if not thing or not said or len(said.split()) > 9:
        return None
    for note_id, content in notes[:1]:
        body = (content or "").lower()
        for asks, holds, lacks, stands in _RULES:
            if asks.match(said) and re.search(holds, body) and not (lacks and re.search(lacks, body)):
                return stands.format(thing=thing), note_id
        if got := _by_role(said, body, thing) or _by_property(said, body, thing):
            return got, note_id
    return _elsewhere(said, thing)


#: An act that keeps words for later: "him" in them means nobody by the time it fires.
_KEPT_ACT = lazy_compile(r"^(?:please )?(?:remind me|(?:set|add|make|create) (?:me )?(?:a|an) (?:reminder|task|to-?do))\b", re.I)
_CALENDAR = WEEKDAY_ALT_LOWER + "|" + MONTH_ALT_LOWER
#: "her" before a noun is hers ("her mum"); before a day, a joining word or an article it is she ("email her tomorrow").
_THEM = lazy_compile(
    rf"\b(?P<his>his|her(?=\s+(?!(?:today|tomorrow|tonight|next|this|on|at|in|by|about|for|before|after|the|a|an|my|our|to|that|when|if|back|again|and|or|with|from|every|each|later|soon|{_CALENDAR})\b)[a-z]))\b|\b(?:him|her)\b", re.I)


def named_act(question: str, person: str) -> str:
    """"remind me to call him next week" with him said as the person the last answers were about, so the reminder
    still says who when it fires; the words as typed when nobody is known or the act names someone."""
    names = [n for n in re.findall(r"(?<=\s)[A-Z][a-z]+", question or "") if n.lower() not in _CALENDAR.split("|")]
    if not person or names or not _KEPT_ACT.match((question or "").strip()):
        return question
    return _THEM.sub(lambda m: person + ("'s" if m.group("his") else ""), question, count=1)


#: "remind me a month before": before the day the last answer named (L-general-3060).
_OFFSET_ACT = lazy_compile(
    r"^(?:please )?(?:(?:can|could) you )?remind me (?P<n>a|an|one|two|three|four|five|six|\d{1,2}) (?P<unit>day|week|month|year)s? (?P<way>before|after)"
    r"(?: (?:it|that|then|the day))?\W*$", re.I)
#: "when does my passport expire" asks about "my passport expires", said as a fact to be reminded of.
_DOES_VERB = lazy_compile(r"(?P<verb>expire|start|end|renew|open|close|begin|finish|arrive|leave|happen|run)(?P<out> out)?$", re.I)
_ASKED_WHEN = lazy_compile(r"^when(?:['’]s| is| are| was| do| does)\s+(?P<what>.+?)\W*$", re.I)


def offset_act(question: str, day: str, ask: str) -> str:
    """The reminder with its own day and subject ("remind me on 3 December 2026 about mum's birthday"),
    from the day the last answer named (`day`, ISO) and the question it answered; else `question`."""
    found, what = _OFFSET_ACT.match((question or "").strip()), _ASKED_WHEN.match((ask or "").strip())
    if not found or not what or not day:
        return question
    raw = found["n"].lower()
    n = int(raw) if raw.isdigit() else spoken_counts().get(raw, 1)
    n = n if found["way"].lower() == "after" else -n
    try:
        at, unit = date.fromisoformat(day), found["unit"].lower()
        if unit in ("day", "week"):
            at += timedelta(days=n * (7 if unit == "week" else 1))
        else:
            year, month = divmod(at.year * 12 + at.month - 1 + n * (12 if unit == "year" else 1), 12)
            at = date(year, month + 1, min(at.day, monthrange(year, month + 1)[1]))
    except (ValueError, OverflowError):
        return question
    about = what["what"]
    if re.match(r"when does\b", ask.strip(), re.I):
        about = _DOES_VERB.sub(lambda m: m["verb"] + ("es" if m["verb"].lower().endswith("sh") else "s") + (m["out"] or ""), about)
    return f"remind me on {at.day} {at:%B} {at.year} about {about}"


def of_person(question: str, thing: str, notes: list[tuple[int, str]]) -> tuple[str, int] | None:
    """"where does she work", "how much did he charge", when no answer named the person: asked of the note."""
    said = plain(question)
    if not thing or not notes:
        return None
    if _WORKS.match(said):
        return f"where is {thing}?", notes[0][0]
    if _CHARGED.match(said) and re.search(_MONEY, notes[0][1] or ""):
        return f"how much was {thing}?", notes[0][0]
    return None


def more_of(previous: str, frame: dict) -> str:
    """What "tell me more" asks: the question before; after a measured sum ("how far did I run"), its subject, or
    "far" itself was searched for and found "so far" in a budget."""
    subject = str(frame.get("subject") or "")
    return f"what do my notes say about {subject}?" if subject and re.match(_LEAD + r"how far\b", previous, re.I) else previous


def names_it(question: str, thing: str) -> bool:
    """Whether a question says the framed subject in another form of its word ("run" after "running")."""
    stems = {re.sub(r"(?:ning|ing|s)$", "", w) for w in re.findall(r"[a-z]{4,}", thing.lower())}
    return any(len(s) >= 3 and s in re.findall(r"[a-z]+", question.lower()) for s in stems)


#: An ask of the whole notebook with no subject said, and what the note before must hold to be the one meant.
_NEEDS_OF_NOTE = (
    (lazy_compile(_LEAD + rf"how much (?:money )?(?:did|have|do|has) {_WE} (?:\w+ )?(?:spen[dt]|pay|paid|owe|save[d]?|earn(?:ed)?)$", re.I), re.compile(_MONEY, re.I)),
    (lazy_compile(_LEAD + rf"what (?:(?:else )?(?:do|must|should|did) {_WE} (?:still |also )?(?:need|have|got)(?: left)? to|(?:is|['’]s|else is) (?:still left|still|left) to) (?!do\b)\w+$", re.I),
     re.compile(rf"{_OPEN_BOX.pattern}|\b(?:need|have|remember|forget) to\b", re.I | re.M)),
)


def not_of(question: str, body: str) -> bool:
    """Whether the question asks for a thing the note before holds none of: "how much did I spend?" after a note that
    names no amount is of the notebook, not of that note."""
    said = plain(question)
    return any(asks.match(said) and not holds.search(body) for asks, holds in _NEEDS_OF_NOTE)


def nth_asked(question: str) -> int | None:
    """Which one "tell me about the second one" asks for, counted from 0; None for any other question."""
    found = _NTH_ONE.match(plain(question))
    return _COUNT[found.group("n").lower()] if found else None


def no_such(index: int, used: int) -> str:
    """The line for an "nth one" past the notes the last answer used."""
    count = "one note" if used == 1 else f"{('no', 'one', 'two', 'three', 'four', 'five')[min(used, 5)]} notes"
    return f"My last answer used {count}, so there is no {_WORDS[index]} one to open. Ask me about another by its name."
