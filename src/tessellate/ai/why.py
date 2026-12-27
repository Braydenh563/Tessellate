"""Why this answer (CHAT_PLAN B30, INBOX 805): how an answer was made, as a
job's lines.

The owner: "all information and processes across the app need to be 100%
transparent". An answer was a block of text with nothing to say how it came
to be: what the question was read as, which notes were searched and which
were used, who wrote it (Atlas from the notes, or a model) and in what
shape, and how long it took. Each of those is one line here, stamped with
the seconds since the question arrived, the way a background job's log
reads, and the Ask box draws them in a fold under the answer.

Pure: the route measures and counts, this says it in words.
"""

from __future__ import annotations

import re

from tessellate.entry import link_wording

#: What the question was read as (`ai/intent.py`).
INTENTS = {
    "notes": "a question about your notes",
    "smalltalk": "small talk",
    "about_app": "a question about the app",
    "general": "general knowledge, which no note of yours answers",
    "utility": "something to work out (a sum, a date, a conversion)",
    "act": "something to do",
}

#: How the notes were found (`SEARCH_MODE_LABELS` in capture-ask.js says the
#: same in the results column's chip).
SEARCHES = {
    "hybrid": "by meaning and keywords",
    "semantic": "by meaning",
    "keyword": "by keywords",
    "recent": "newest first",
    "dated": "by the date asked about",
    "category": "in the category the question names",
    "outside_range": "by subject, outside the time asked about",
    #: No search ran: the app's own reader answered and named these (the owner, 2026-12-13).
    "named": "named in the answer",
}

#: The answer's shape (`composer_digest`'s kinds, decision 70).
SHAPES = {
    "overview": "an overview, grouped by when you wrote each note",
    "likes": "what you liked, the strongest first",
    "fact": "the one line that answers it",
    "when": "a date, from the note that names it",
    "count": "a total, the amounts added up",
    "opinion": "your verdict and the reasons you gave",
    "who": "the people your notes name",
    "left": "what is still to do",
    "compare": "the two side by side",
    "more": "the rest the last answer left out",
    "this": "a summary of what is open",
    "web": "one line from each page read",
}


def _secs(value: float) -> float:
    return round(max(0.0, value), 2)


def _lane_say(say, lane: str, matched: int, when: str | None, told_none: bool) -> bool:
    """The two lanes whose count is not "N matched": a dated read, and a newest-first fallback."""
    if lane == "dated":
        say("searched", f"Read your notes and reminders dated {when or 'the day asked about'}: {matched} found.")
    elif told_none and lane.endswith("recent"):
        say("searched", f"No note matched the words; showed the newest {matched}.")
    else:
        return False
    return True


def _where_say(mode: str, scoped: bool) -> tuple[str, bool]:
    """What was read, from the record of it and not from what was attached: "attached + hybrid" read
    that and then searched, under a line that said only the notes pointed at were read (audit 1222 A1)."""
    if mode.startswith("attached +"):
        return "Read what you attached, then searched your notes", False
    return ("Read only the notes you pointed it at", True) if scoped else ("Searched your notes", False)


def _words_only(loading: bool, off: bool) -> str:
    """Why a search read words only. The first question after a launch does while the search model loads behind it, rather
    than waiting for it (27 s, measured)."""
    if loading:
        return "; the search by meaning was still loading, so it read words only"
    return "; search by meaning is off in Settings, Search and index, so it read words only" if off else ""


def _search_say(say, intent: str, mode, matched: int, scoped: bool, loading: bool, when: str | None = None, told_none: bool = False, off: bool = False) -> bool:
    """The "searched" line, when the question went to the notes. Whether it did.

    The line reads the record the answer was built from (L-chat-789): a dated lane says what it read and
    for when, and a newest-first fallback the model was told matched nothing says that, not "N matched"."""
    if mode == "stats":
        say("searched", "Counted your notes, with no search.")
        return False
    retrieval = intent in ("notes",) or matched > 0
    if not retrieval:
        return False
    lane = str(mode or "").rsplit("+", 1)[-1].strip()
    if lane == "attached":
        say("searched", "Read only what you attached, and searched nothing else.")
        return True
    if matched and not scoped and _lane_say(say, lane, matched, when, told_none):
        return True
    how = SEARCHES.get(lane.rsplit("_recent", 1)[0], "")
    where, scoped = _where_say(str(mode or ""), scoped)
    later = _words_only(loading, off and not matched)
    if matched:
        found = f"{matched} {'note' if matched == 1 else 'notes'} matched"
        say("searched", f"{where}{f' {how}' if how and not scoped else ''}: {found}{later}.")
    else:
        say("searched", f"{where}: nothing matched{later}.")
    return True


def _cited(used: int, matched: int, composed: bool) -> str:
    """How many of the notes found the answer cites, in words."""
    if not used:
        return "Cited none of them by line" if composed else "It names none of them, so check it against them"
    return "Cited the one note found" if matched == 1 else f"Cited {used} of the {matched}"


def _answer_say(say, composed: bool, model, matched: int, used: int, context: bool, sent: str = "") -> None:
    """Who wrote the answer, and whether it was handed the app's own."""
    if composed and matched:
        say("answered", "The composer wrote it from your notes, with no model: every line comes from a note it cites.")
    elif model:
        if sent:
            say("searched", sent)
        say("answered", f"The model, {model}, wrote it{' from the notes found' if used else '. It was given the notes found' if matched else ''}.")
        if context:
            say("answered", "It was handed the app's own answer as a fact to use, not as the reply.")
    else:
        say("answered", "Atlas worked it out itself, with no model.")


#: L-chat-350: said once in the answer and once here when a web step failed.
WEB_FAILED_LINE = "The web could not be reached, so this answer is from your notes."


_FAIL = r"(?:could ?n.t|could not|can.t|cannot|unreachable|not reach|isn.t|is down|failed|unavailable)"
_WEBWORD = r"\b(?:web|internet|online|search)\b"
_SAYS_FAILED = re.compile(rf"{_WEBWORD}[^.]{{0,60}}{_FAIL}|{_FAIL}[^.]{{0,60}}{_WEBWORD}", re.I)


def web_failed_tail(failed: str, text: str) -> str:
    """The line that closes an answer written after a failed web step, unless the answer already says so."""
    return f"\n\n{WEB_FAILED_LINE}" if failed and text and not says_web_failed(text) else ""


def says_web_failed(text: str) -> bool:
    """Whether an answer already tells the reader the web step failed."""
    return bool(_SAYS_FAILED.search(text or ""))


def lines(
    *,
    intent: str,
    mode: str | None,
    matched: int,
    used: int,
    when: str | None = None,
    scoped: bool = False,
    composed: bool,
    model: str | None = None,
    shape: str | None = None,
    context: bool = False,
    loading: bool = False,
    meaning_off: bool = False,
    read_by: str = "",
    web_failed: str = "",
    told_none: bool = False,
    sent: str = "",
    marks: dict[str, float],
) -> list[dict]:
    """`[{"at": seconds, "text": words}]`, oldest first. `marks` holds the
    seconds since the question at "read", "searched", "answered" and "done";
    `shape` is a digest kind (`digest:overview` or `overview`), None for a
    model's prose; `context` says the model was handed the app's own answer
    (decision 75)."""
    out: list[dict] = []

    def say(at: str, text: str) -> None:
        out.append({"at": _secs(marks.get(at, 0.0)), "text": text})

    #: A composed answer can read notes the search count never saw (a summary
    #: of one named note): a note the answer used was matched (audit 1028 E72).
    matched = max(matched, used)
    reading = INTENTS.get(intent, "a question")
    say("read", f"Read the question as {reading}{f', for {when}' if when else ''}.")
    #: A reading the app does itself (what changed since yesterday) found the
    #: notes: the trail names that step, never "nothing matched" (INBOX 1569).
    if read_by:
        say("searched", read_by)
        retrieval = False
    else:
        retrieval = _search_say(say, intent, mode, matched, scoped, loading, when, told_none, meaning_off)
    kind = (shape or "").split(":", 1)[-1]
    _answer_say(say, composed, model, matched, used, context, sent)
    #: One source has nothing to group or rank, so the shaping line and the "1 of the 1" count are skipped (L-chat-785).
    if kind in SHAPES and not (matched == 1 and kind in ("overview", "likes")):
        say("answered", f"Shaped as {SHAPES[kind]}.")
    if retrieval and matched:
        say("done", f"{_cited(used, matched, composed)}{'; the rest are listed with the sources' if used and used < matched else ''}.")
    if web_failed:
        say("searched", WEB_FAILED_LINE)
    took = marks.get("done", 0.0)
    #: The footer under the answer times the whole wait; this times the work (INBOX 1569).
    say("done", f"Done in {_secs(took):.2f} s of work here; the time under the answer is the whole wait.")
    return out


#: How many the "Sent to the model" line names before it counts the rest.
SENT_NAMED = 3


def sent_say(notes: list[dict]) -> str:
    """How much of each note the model was sent, from the record `librarian.sent_note` leaves on it, or "".

    A note cut to its first 900 characters was named as read, and nothing on screen said so (audit 1222 C1)."""
    cut, whole = [], []
    for note in notes:
        text = str(note.get("content") or "")
        name = f"“{link_wording.title(text, limit=48) or 'Untitled note'}”"
        if 0 < (note.get("sent") or 0) < len(text):
            cut.append(f"{name}, the first {note['sent']:,} of {len(text):,} characters")
        elif note.get("sent"):
            whole.append(f"{name} in full")
    #: The cut ones are what a reader needs to know, so they are named first.
    said = cut + whole
    more = len(said) - SENT_NAMED
    rest = f"; {more} more{' in full' if len(cut) <= SENT_NAMED else ''}" if more > 0 else ""
    return f"Sent to the model: {'; '.join(said[:SENT_NAMED])}{rest}." if said else ""


def numbered_cites(text: str, notes: list) -> set[str]:
    """The notes an answer's own "[1]" marks name, as drawn under it: a
    model's answer holding [1] got "Cited none of them by line" (deep audit
    1212 AI row 16)."""
    picked = {int(n) for n in re.findall(r"\[(\d{1,2})\]", text or "")}
    return {str(notes[n - 1].get("id")) for n in picked if 1 <= n <= len(notes) and isinstance(notes[n - 1], dict)}
