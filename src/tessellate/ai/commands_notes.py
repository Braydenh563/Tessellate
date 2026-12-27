"""The readers for a new note, a find, a meeting, a clock, a navigation, a delete and a pin: "new note called shopping", "find notes about the boiler", "start a standup meeting".

Moved out of `commands.py` whole (L-world-class-914, a pure move); `commands` imports these names.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session
from tessellate.ai import capture_said, find_topic, note_recency, place_acts, spelling
from tessellate.ai.filed_name import filed_listing
from tessellate.core.lazyre import lazy_compile
from tessellate.ai.commands_text import (ASKING, _bare_target, _cap, _drop_article, _one_target, _pinned_form, _split_last, _target)


_NOTE_HEADS_NEW = (
    ("note to self", False), ("note that", False), ("new note", True), ("quick note", True), ("make a note", False),
    ("take a note", False), ("save a note", False), ("add a note", False), ("create a note", False),
    ("write a note", False), ("jot down", False), ("write down", False), ("note down", False),
    ("save this", True), ("creat a note", False), ("make note", False), ("note", True),
    ("start a new note", False), ("start a note", False), ("begin a note", False), ("make a new note", False),
    ("create a new note", False), ("write a new note", False), ("remember that", False), ("capture this", True),
)


_NAMED = ("called ", "titled ", "named ")
#: The words that join a note's name to what it says: "called X with Y",
#: "titled X saying Y", "named X that says Y", "called X: Y" (audit 1028 E25).
_JOIN = r"(?:with|saying|containing|including|that says|which says|that reads|reading|having|and (?:say|says|put|write|writes))"
_QUOTED_NAME = lazy_compile(r"^[\"“‘'](?P<name>.{1,120}?)[\"”’'](?P<tail>.*)$", re.S)
#: A name that is not quoted runs to the end of what was said ("called Shopping with milk, eggs and bread" is
#: titled that, the owner's Q5), unless a word that can only introduce text ("saying", "that says") or a colon follows it.
_PLAIN_NAME = lazy_compile(rf"^(?P<name>.+?)(?:\s+{_JOIN.replace('(?:with|', '(?:')}\s+|\s*:\s*)(?P<tail>.+)$", re.I | re.S)
_BODY_LEAD = lazy_compile(rf"^\s*(?:{_JOIN}\s+|[:,;-]\s*)", re.I)


def _name_and_words(rest: str) -> str:
    """`"Shopping" with milk, eggs and bread` as "Shopping\nMilk, eggs and
    bread": a name, then what the note says, as its title line and its body;
    a name alone is just the name. Quoted or not, with any joining word."""
    rest = rest.strip()
    quoted = _QUOTED_NAME.match(rest)
    if quoted and (not quoted.group("tail").strip() or _BODY_LEAD.match(quoted.group("tail"))):
        title, body = quoted.group("name").strip(), _BODY_LEAD.sub("", quoted.group("tail"), count=1).strip()
    else:
        plain = _PLAIN_NAME.match(rest)
        title, body = (plain.group("name").strip(), plain.group("tail").strip()) if plain else (rest, "")
    return f"{_cap(title)}\n{_cap(body)}" if title and body else _cap(title)


#: "write down in the budget note that rent went up": the words go into the named note (L-chat-348).
_IN_THE_NOTE = lazy_compile(r"^(?:in|into|on|to) ((?:the |my |our )?[^:]+? (?:note|entry|list))(?: that | saying |: ?)(.+)$", re.I)
#: "note to self is a good film" is a sentence about the phrase, not an act: a verb after the head says so.
_NOT_AN_ACT_AFTER_HEAD = lazy_compile(r"^(?:is|was|are|were|has|had|does|did|means|sounds|seems|looks)\b", re.I)


def _note_in_the_note(rest: str) -> dict | None:
    found = _IN_THE_NOTE.match(rest)
    if not found:
        return None
    target = _one_target(found.group(1).strip(), bare=False)
    if target and target.get("single") and found.group(2).strip():
        return {"intent": "append", **target, "content": _cap(found.group(2).strip())}
    return None


def _note_at_the_end(rest: str) -> dict | None:
    """"write down that the hotel is booked at the end of the lisbon trip note": an add, not a new note."""
    at_end = _split_last(rest, (" at the end of ",))
    found = _one_target(at_end[1]) if at_end else None
    if found and at_end[0].strip() and found.get("single"):
        return {"intent": "append", **found, "content": _cap(at_end[0])}
    return None


#: An act with nothing to write is still the act: asked for its words, never
#: read as a search of the notes (INBOX 1507).
_BARE_NOTE = frozenset({
    "make a note", "take a note", "new note", "quick note", "create a note", "write a note", "add a note",
    "save a note", "make note", "start a note", "start a new note", "make a new note", "create a new note",
    "write a new note", "note to self", "write something down", "jot something down", "note something down",
    "write it down", "jot it down", "make a quick note", "take a quick note",
})


#: What "make a note ..." can be followed by that is a setting of a note, not its words.
_NOTE_SETTINGS = frozenset({"private", "public", "locked", "secret", "hidden", "pinned", "archived"})


_SUMMARISING = re.compile(r"(?:summari[sz]ing|summari[sz]es|recapping|a (?:summary|recap) of)\b", re.I)


def _wordless_note(head: str, rest: str) -> dict | None | bool:
    """A "note ..." with nothing to write (G2): None for a look-up or a setting ("note about
    suica", "make a note private" are never a new note), the ask for its words for "make a
    note about suica", False when `rest` carries words to save."""
    if rest.lower().strip(" .") in _NOTE_SETTINGS or _SUMMARISING.match(rest):
        return None  # "write a note summarising my week" asks for a summary, which is writing: not a note that says so (L-chat-501)
    if rest.lower().startswith("about ") and ":" not in rest:
        return {"intent": "new_note", "content": "", "no_subject": True} if head != "note" else None
    return False


def _note_lead(rest: str) -> tuple[str, bool]:
    """`rest` without its "that", "saying", "called" ...; whether that was a name."""
    for lead in ("that ", "saying ", "of ", "about ", "to say ", *_NAMED):
        if rest.lower().startswith(lead):
            return rest[len(lead):], lead in _NAMED
    return rest, False


def _is_not_a_note(head: str, rest: str, needs_colon: bool) -> bool:
    """A head that is not the start of a note: a colon-less head with no name, or "note to self is a good film"
    (a verb after the head). "remember that I prefer ..." is read before, by `surface_acts`."""
    if needs_colon and not rest.startswith(":") and not rest.lower().startswith((*_NAMED, "about ")):
        return True
    if head == "remember that" and (verb := re.match(r"i ([a-z]{3,})", rest, re.I)) and spelling.distance(verb.group(1).lower(), "prefer") <= 2:
        return True  # "I preer short answers" is a preference with a slip in it, put right next
    return head == "note to self" and bool(_NOT_AN_ACT_AFTER_HEAD.match(rest))


_TAGGED_END = lazy_compile(r"\s+tagged(?:\s+with)?\s+(?P<t>#?[\w-]+(?:(?:\s*,\s*|\s+and\s+)#?[\w-]+){0,4})\s*$", re.I)
_IN_END = lazy_compile(r"\s+in\s+(?:the\s+|my\s+)?(?P<c>[\w&' -]{1,40}?)(?:\s+category)?\s*$", re.I)


def _with_suffixes(found: dict | None) -> dict | None:
    """"... tagged idea", "... in Travel": the tags said and the category it may name, off the note's words
    (L-chat-1112). A category is only a reading here: the plan keeps the words unless one by that name exists."""
    if not found or found.get("intent") != "new_note" or not found.get("content"):
        return found
    content = found["content"]
    tags: list[str] = []
    if tagged := _TAGGED_END.search(content):
        tags = [t.lstrip("#").lower() for t in re.split(r"\s*,\s*|\s+and\s+", tagged.group("t")) if t.lstrip("#")]
        content = content[:tagged.start()].rstrip(" ,.")
    found = {**found, "content": content, **({"tags": tags} if tags else {})}
    if (into := _IN_END.search(content)) and content[:into.start()].strip():
        found["in"] = into.group("c").strip()
    return found if content else None


#: "Remember I owe Tom twenty pounds" tells as much as "remember that I owe Tom twenty pounds".
_REMEMBER_I = lazy_compile(r"^remember (?=(?:i|i['’]m|i['’]ve|we)\s)", re.I)


def _new_note(text: str) -> dict | None:
    return _with_suffixes(_new_note_said(_REMEMBER_I.sub("remember that ", capture_said.plain(text)) if "?" not in text else capture_said.plain(text)))


def _new_note_said(text: str) -> dict | None:
    low = text.lower()
    if low.strip(" .:-") in _BARE_NOTE:
        return {"intent": "new_note", "content": "", "no_subject": True}
    for head, needs_colon in _NOTE_HEADS_NEW:
        if not (low.startswith(head + " ") or low.startswith(head + ":")):
            continue
        rest = text[len(head):].lstrip()
        if _is_not_a_note(head, rest, needs_colon):
            return None
        rest = capture_said.own_words(rest.lstrip(" :-"))
        if (wordless := _wordless_note(head, rest)) is not False:
            return wordless
        rest, named = _note_lead(rest)
        if named:
            said = _name_and_words(rest)
            return {"intent": "new_note", "content": said} if said else None
        appended_to = _note_in_the_note(rest) or _note_at_the_end(rest)
        if appended_to:
            return appended_to
        rest = _cap(rest)
        return {"intent": "new_note", "content": rest} if rest else None
    return None


_FIND_HEADS = ("search for ", "look for ", "look up ", "show me ", "where is ", "where's ",
               "where are ", "get me ", "find ", "search ", "show ", "list ")
_OPEN_HEADS = ("take me to ", "jump to ", "pull up ", "bring up ", "go to ", "open ")
_FREE_FIND = ("find ", "search for ", "search ", "look for ", "look up ")
_LIST_HEADS = ("show me ", "show ", "list ", "get me ")
_WHOLE_LISTING = lazy_compile(r"(?:me )?(?:all |every )?(?:of )?(?:my |the |your )?(?:notes|entries)(?: please| pls| plz)?[?.!]*", re.I)


_ON_THE_WEB = lazy_compile(r"(?:the )?(?:web|internet|online)\b", re.I)


def _note_topic(rest: str) -> bool:
    """Whether what follows "search" is a topic in the notes: not a question,
    and not the web ("search the web for trains" is a web search, not a note
    find about "web", INBOX 801)."""
    return not ASKING.match(rest) and not _ON_THE_WEB.match(rest)


def _listing(text: str, head: str, rest: str) -> dict | None:
    """A find that is a listing: {} for "show all my notes" (the newest
    notes, listed by the read route, not a find about "all my": the routing
    gold, 2026-10-11); "list my work notes" the Work notes, or the notes
    tagged work (ledger row 442); None for any other find."""
    if _WHOLE_LISTING.fullmatch(rest):
        return {}
    #: "show my newest notes", "list the notes I've made": the recent-notes
    #: listing the composer answers, never a find for the word "newest" (INBOX 1590).
    if head in _LIST_HEADS and re.search(r"\b(?:notes|entries)\b", rest, re.I) and note_recency.is_recency_ask(rest):
        return {}
    if head in _LIST_HEADS:
        filed = filed_listing(text)
        if filed:
            return {"intent": "find", "about": filed, "filed": filed}
    return None


#: "stuff ive mentioned abt gym": the filler before the topic is not part of it.
_TOPIC_FILLER = lazy_compile(
    r"^(?:(?:any ?thing|every ?thing|some ?thing|stuff|things|notes?|whatever|all) )?"
    r"(?:(?:that |which )?(?:i|ive|i've|i have|ive) )?(?:(?:mentioned|said|wrote|written|noted|saved|made|put|jotted|talked|typed) )?"
    r"(?:(?:about|abt|on|regarding|re|around|for) )?",
    re.I,
)
_NOTES_SCOPE = lazy_compile(r"\s+(?:in|from|within|across|inside) (?:all )?(?:of )?(?:my|the|your) (?:notes|notebook|entries)$", re.I)
_MENTIONING = lazy_compile(r"(?:what|which) notes (?:mention|contain|include) (?P<topic>.+?)[?.!\s]*", re.I)
_ASKED_FIND = lazy_compile(
    r"(?:do i have (?:any ?thing|any notes?|notes?)|(?:are there|is there|have i got)(?: any)?(?: notes?)?(?: anything)?|any notes?|"
    r"what notes (?:are about|do i have)|what are (?:all )?(?:of )?my notes|(?:show|give|get) me (?:everything|anything|all(?: of)? (?:my )?notes?))"
    r"(?: (?:i )?(?:wrote|have|saved|made|took))? (?:on|about|for|regarding|mentioning|mention|with|containing) (?P<topic>.+?)[?.!\s]*",
    re.I,
)


#: "what do my notes mentioning test say", "notes with test in them", "notes
#: that contain the word test" (INBOX 1487): the notes that hold a word, all
#: of them, listed by the notes search, never one note's best sentence. A bare
#: "with" counts only as "with X in them" ("notes with images" is a kind).
_HOLDERS = r"(?:(?:all|any|some) (?:of )?)?(?:my |the |our )?(?:notes?|entries)"
_HOLDING = (
    r"(?:(?:that |which |where i )?(?:mentioning|mentions?|mentioned|containing|contains?|including|includes?|have|has|say|says|use|name|talk about)"
    r"|with(?= (?:the )?(?:words?|phrase|term) | [\w' -]{1,40} in (?:them|it)\W*(?:say\W*)?$))"
)
_WORD_NOTES = lazy_compile(
    r"(?:(?:please )?(?:(?:what|which) (?:do|does|did) |tell me what |show me what |what(?:'s| is) in |what are |which of |"
    r"(?:show(?: me)?|list|find|give me|get me|search for|look for|pull up|bring up) )(?:all )?)?"
    rf"{_HOLDERS} (?:do )?{_HOLDING} (?:the )?(?:(?:words?|phrase|term) )?(?P<topic>.+?)(?: in (?:them|it|there))?"
    r"(?: (?:say|says|tell me|have in them|have|hold|contain|mention))?[?.!\s]*",
    re.I,
)


def _word_notes(text: str) -> dict | None:
    """The find for a word the notes hold, or None."""
    found = _WORD_NOTES.fullmatch(text.strip())
    topic = _drop_article(found["topic"].strip()) if found else ""
    if not topic or re.match(r"(?:about|on|for|regarding)\b", topic, re.I) or not _note_topic(topic) or _asks_a_kind(text):
        return None
    return {"intent": "find", "about": topic}


_WHATS_IN = lazy_compile(
    r"(?:what(?:'s|s| is) in (?:my |the )?(?P<a>[\w&-]+(?: [\w&-]+)?) (?:category|folder|tag)"
    r"|(?:pull up|bring up) (?:my |the )?(?:notes|entries) (?:tagged(?: with)?|in|under) #?(?P<b>[\w&-]+(?: [\w&-]+)?))[?.!\s]*",
    re.I,
)


def _asks_a_kind(text: str) -> bool:
    #: The composer readers live in `list_pool` so this file is not one more composer importer
    #: (`tests/test_composer_boundary.py`); imported on first use: the commands do not load the composer.
    from tessellate.ai import list_pool

    return list_pool.asks_a_kind(text)


def _asks_an_order(text: str) -> bool:
    """"List my notes in order": the order is not a word to find (the composer lists them)."""
    from tessellate.ai import list_pool

    return list_pool.asks_an_order(text)


#: "the note about the shrine at dawn": a note named by what it holds, with no verb, is a find (L-chat-464).
_NOTE_ABOUT = lazy_compile(r"(?:the|my|that) (?:note|entry) (?:about|on|regarding) (?P<topic>.+?)[?.!\s]*", re.I)


def _find(text: str) -> dict | None:
    bare = _NOTE_ABOUT.fullmatch(text.strip())
    if bare and _note_topic(bare["topic"]) and (about := _drop_article(bare["topic"].strip())):
        return {"intent": "find", "about": about}
    whats =_WHATS_IN.fullmatch(text.strip())
    if whats:
        filed = (whats["a"] or whats["b"]).strip()
        return {"intent": "find", "about": filed, "filed": filed}
    holding = _word_notes(text)
    if holding:
        return holding
    asked = _ASKED_FIND.fullmatch(text.strip()) or _MENTIONING.fullmatch(text.strip())
    if asked and _asks_a_kind(text):
        return None  # "what notes contain a checklist" asks for a kind of note, not a word (audit 1029 C34)
    if asked and _note_topic(asked["topic"]):
        about = _drop_article(_NOTES_SCOPE.sub("", asked["topic"].strip()))
        if about:
            return {"intent": "find", "about": about}
    return _find_by_head(text)


def _find_by_head(text: str) -> dict | None:
    """"open my lisbon note", "find notes about tea": the command a head opens."""
    low = text.lower()
    for heads, intent in ((_OPEN_HEADS, "open"), (_FIND_HEADS, "find")):
        head = next((h for h in heads if low.startswith(h)), None)
        if head is None:
            continue
        rest = text[len(head):].strip()
        if intent == "find" and (_sums_money(text) or _asks_an_order(text) or _asks_stats(text)):
            return None
        if intent == "find":
            listed = _listing(text, head, rest)
            if listed is not None:
                return listed or None
        elif note_recency.counted_listing(rest):
            return None  # "pull up my last 12 notes": rows to list, not a note called "last 12" (L-general-720)
        return _found_object(intent, head, rest)
    return None


def _asks_stats(text: str) -> bool:
    """"Show my stats" is the notebook's figures, not a find for the word "stats" (the owner, 2026-12-13)."""
    from tessellate.ai.recognise_questions import stats_is_subject

    return stats_is_subject(text.lower())


def _sums_money(text: str) -> bool:
    """"List my expenses" is the spending sum with its items, not a find for the word (INBOX 1456)."""
    from tessellate.ai import list_pool

    return list_pool.sums_money(text)


def _found_object(intent: str, head: str, rest: str) -> dict | None:
    """What an open or a find names: "#12", "note 12", a target, or for a
    free find ("find dentist") its topic."""
    #: A name the app cut short ("I had work today…", a chip's label).
    rest = re.sub(r"^(?:me|us) (?=\S)", "", _NOTES_SCOPE.sub("", rest), flags=re.I).rstrip("…").rstrip()  # "find me the electric bill"
    rest = find_topic.topic(rest) if intent == "find" else rest
    number = re.fullmatch(r"(?:(?:note|entry) )?#?(\d{1,9})", rest, re.IGNORECASE)
    if number and (rest.startswith("#") or not rest.isdigit()):
        return {"intent": intent, "note_id": int(number.group(1))}
    found = _target(rest)
    if found and found.get("about"):
        return {"intent": intent, "about": found["about"]}
    if intent == "find" and head in _FREE_FIND and rest and _note_topic(rest):
        about = _drop_article(_TOPIC_FILLER.sub("", _NOTES_SCOPE.sub("", rest), count=1)) or _drop_article(rest)
        about = find_topic.topic(about)  # "similar to my dentist one you know" searches "dentist" (B27)
        return {"intent": "find", "about": about} if about else None
    return None


_MEETING = lazy_compile(
    r"^(?:(?:start|begin|new|create|open|record|make|run|hold)(?: recording)?|take) (?:(?:a|an|the|new|my|our) )*meeting(?: notes?)?"
    r"(?: (about|on|for|called|named|titled|with) (.+)|: ?(.+))?$",
    re.IGNORECASE,
)
_NAMED_MEETING = lazy_compile(r"^(?:start|begin|record|open) (?:(?:a|an|the|my|our) )?([\w' -]{1,80}) meeting$", re.IGNORECASE)


def _meeting(text: str) -> dict | None:
    found = _MEETING.match(text)
    if found:
        word, said, colon = found.group(1), found.group(2), found.group(3)
        title = said or colon or ""
        if word and word.lower() == "with":
            return {"intent": "meeting", "title": f"Meeting with {title.strip()}"}
        return {"intent": "meeting", "title": _cap(_drop_article(title.strip()))}
    named = _NAMED_MEETING.match(text)
    if named:
        return {"intent": "meeting", "title": _cap(_drop_article(named.group(1).strip()))}
    return None


_SURFACES = {
    "settings": "settings", "the settings": "settings", "preferences": "settings",
    "graph": "graph", "the graph": "graph", "dashboard": "dashboard", "the dashboard": "dashboard", "home": "dashboard",
    "chat": "chat", "the chat": "chat", "library": "library", "the library": "library", "documents": "library",
    "timeline": "timeline", "the timeline": "timeline", "calendar": "timeline", "the calendar": "timeline", "reminders": "reminders",
    "my reminders": "reminders", "the reminders": "reminders", "notes": "notes", "my notes": "notes", "the notes": "notes",
    "goals": "goals",
}


_CLOCK_UNIT = r"(?:hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)"
_CLOCK_ASK = lazy_compile(
    r"^(?:please )?(?:(?P<verb>set|start|begin|run|make|open|show)(?: me| up)?(?: a| an| the| my)?|(?=countdown|timer))"
    rf"(?: (?P<n1>\d+(?:\.\d+)?) ?(?P<u1>{_CLOCK_UNIT}))? ?(?P<kind>timer|countdown|pomodoro|stopwatch|clock)"
    rf"(?:(?: for| of)? (?P<n2>\d+(?:\.\d+)?) ?(?P<u2>{_CLOCK_UNIT}))?$")


def _clock_ask(text: str) -> dict | None:
    """"set a timer for 25 minutes", "start a pomodoro", "start a stopwatch": the Clock window
    opened on the right tab with the length ready. It starts nothing: Start is the person's press."""
    found = _CLOCK_ASK.match(text.strip(" .!").lower())
    if not found:
        return None
    kind = found.group("kind")
    if not found.group("verb") and not (found.group("n1") or found.group("n2")):
        return None  # a bare "timer" or "countdown" is a word to look up (1334, 1357 class B), not the Clock
    n, unit = (found.group("n1"), found.group("u1")) if found.group("n1") else (found.group("n2"), found.group("u2"))
    minutes = None
    if n is not None:
        minutes = round(float(n) * {"h": 60, "m": 1, "s": 1 / 60}[unit[0]], 3)
        minutes = int(minutes) if minutes == int(minutes) else minutes
    elif kind == "pomodoro":
        minutes = 25
    return {"intent": "navigate", "surface": "clock", "minutes": minutes, "tab": "stopwatch" if kind == "stopwatch" else "timer"}


def _navigate(text: str) -> dict | None:
    """"open settings", "go to the graph": a place in the app, not a note."""
    low = text.lower()
    for head in ("open ", "go to ", "take me to ", "show me ", "show ", "switch to "):
        if low.startswith(head):
            rest = low[len(head):].strip(" .")
            rest = rest.removesuffix(" tab").removesuffix(" page").removesuffix(" view").strip()
            if rest in _SURFACES:
                return {"intent": "navigate", "surface": _SURFACES[rest]}
    return None


def _plan_navigate(parsed: dict) -> dict:
    if parsed["surface"] == "clock":
        return _plan_clock(parsed)
    if placed := place_acts.plan(parsed):
        return placed
    return {"line": f"Opening {parsed['surface']}.", "navigate": parsed["surface"]}


def _plan_clock(parsed: dict) -> dict:
    minutes = parsed.get("minutes")
    if parsed["tab"] == "stopwatch":
        line = "Opening the Clock on the stopwatch. Press Start when you are ready."
    elif minutes:
        say = f"{minutes:g} minute" + ("" if minutes == 1 else "s")
        line = f"Starting a timer for {say}."
    else:
        #: The page it opens on is named, as the stopwatch's is: "set a timer" gets the timer (composer class B, 1357).
        line = "Opening the Clock on the timer. Pick a length and press Start." if parsed["tab"] == "timer" else "Opening the Clock. Pick a length and press Start."
    return {"line": line, "navigate": "clock", "minutes": minutes, "tab": parsed["tab"]}


def _delete(text: str) -> dict | None:
    low = text.lower()
    verb = next((v for v in ("delete ", "remove ", "bin ", "trash ", "throw away ", "get rid of ", "erase ", "discard ", "ditch ", "scrap ", "throw out ") if low.startswith(v)), None)
    if verb is None:
        return None
    rest = text[len(verb):].strip()
    if re.match(r"(?:the |a |my )?(?:tags?|labels?|reminders?|categor(?:y|ies)|board|map|document)\b|(?:the |a )?(?:pin|star)\s+(?:from|off|on)\b", rest, re.I):
        return None
    found = _one_target(rest)
    if found is None and (found := _bare_target(rest)):
        found = {**found, "bare": True}  # a title alone named it: it must be the title (F3)
    return {"intent": "delete", **found} if found else None


#: "remove the pin from X", "take the pin off X", "stop pinning X", "make X a favourite": the same two acts, other verbs.
_UNPIN_FORMS = re.compile(r"^(?:(?:remove|take|drop) the (?:pin|star) (?:from|off|on) |stop pinning )(?P<n>.+)$", re.IGNORECASE)
_PIN_FORM = re.compile(r"^make (?P<n>.+?) (?:a |my )?(?:favou?rite|pinned)$", re.IGNORECASE)
#: An act word inside the object decides the act: "put a pin on X" pins, it does not write "A pin" (L-chat-530).
_PIN_ON = re.compile(r"^(?:put|stick|pop|place|add|set) (?:a |the )?(?:pin|star) (?:on|to|onto|in) (?P<n>.+)$", re.IGNORECASE)


def _pin(text: str) -> dict | None:
    if m := _UNPIN_FORMS.match(text.strip()):
        text = f"unpin {m['n']}"
    elif m := (_PIN_FORM.match(text.strip()) or _PIN_ON.match(text.strip())):
        text = f"pin {m['n']}"
    low = text.lower()
    kept = _pinned_form(text)
    if kept:
        return kept
    for verb, intent in (("unpin ", "unpin"), ("pin ", "pin"), ("star ", "pin"), ("favourite ", "pin"), ("favorite ", "pin"),
                         ("unstar ", "unpin"), ("unfavourite ", "unpin"), ("unfavorite ", "unpin")):
        if low.startswith(verb):
            rest = text[len(verb):].strip()
            for tail in (" to the top", " at the top", " to top", " to the sidebar"):
                if rest.lower().endswith(tail):
                    rest = rest[: -len(tail)].strip()
            found = _one_target(rest, bare=True)
            return {"intent": intent, **found} if found else None
    return None


def _existing_category(session: Session, name: str) -> str | None:
    from tessellate.core.database import Category

    wanted = name.casefold()
    for existing in session.scalars(select(Category.name)):
        if existing and existing.casefold() == wanted:
            return existing
    return None


def _note_arguments(session: Session, parsed: dict) -> dict:
    """create_note's words, and the tags and the category a trailing "tagged X" or "in X" named
    (L-chat-1112). "in X" is the category only when one by that name exists; otherwise it is words."""
    args: dict = {"content": parsed["content"]}
    if parsed.get("tags"):
        args["tags"] = parsed["tags"]
    if parsed.get("in") and (category := _existing_category(session, parsed["in"])):
        args["category"] = category
        args["content"] = parsed["content"][:parsed["content"].lower().rfind(" in ")].rstrip(" ,.")
    return args
