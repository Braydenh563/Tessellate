"""Synonyms per act (L-chat-531): ordinary phrasings restated as the sentence `commands.read` already reads.

One table, one rule per row: a whole-sentence pattern and the canonical sentence it says. `commands.read`
tries the restated sentence first and falls back to the words as typed, so a row can only add a reading.
Measured by `tests/test_act_phrasings_l531.py` (a phrasing set per act class with a floor).
"""

from __future__ import annotations

import re

#: Words after "mark X as" that are a state, not a tag ("mark the bins reminder as done" is `complete`).
_STATES = r"(?!(?:done|complete|completed|finished|read|unread|private|public|pinned|archived|a favou?rite)\b)"

#: The app's own places (`commands_notes._SURFACES`): "jump to conclusions" is not a place to go.
_PLACES = r"(?:the |my )?(?:settings|preferences|graph|dashboard|home|chat|library|documents|timeline|calendar|reminders|notes)(?:\s+(?:page|view|screen|tab))?"

_RULES: tuple[tuple[str, str], ...] = (
    # archive
    (r"(?:file|tuck|put|stash|pop)\s+(?P<x>.+?)\s+away(?:\s+in\s+(?:the|my)\s+archive)?", "archive {x}"),
    (r"(?:file away|shelve)\s+(?P<x>.+)", "archive {x}"),
    (r"(?:stash|tuck|pop|add|put)\s+(?P<x>.+?)\s+(?:away\s+)?(?:in|into|to)\s+(?:the|my)\s+archive", "archive {x}"),
    # theme
    (r"(?:set|change|switch)\s+the\s+theme\s+to\s+(?P<x>dark|light)(?:\s+mode)?", "switch to {x} mode"),
    (r"(?:turn on|put it in|go to)\s+(?P<x>dark|light)(?:\s+mode)?", "switch to {x} mode"),
    #: A bare "dark mode" is a term to look up (tests/test_chat_acts_2_1112_d.py); with "please" it is asked for.
    (r"(?P<x>dark|light)\s+mode,?\s+please", "switch to {x} mode"),
    # open
    (r"get\s+(?P<x>.+?)\s+up", "open {x}"),
    (r"see\s+(?P<x>(?:the |my )?.+?\b(?:note|entry|board|document|doc))", "open {x}"),
    (r"(?:display|view|load|let me see|let me look at|i want to see|i.d like to see)\s+(?P<x>.+)", "open {x}"),
    # tag
    (rf"(?:mark|flag|label)\s+(?P<x>.+?\b(?:note|entry))\s+(?:as\s+)?{_STATES}(?P<t>[\w-]+)", "tag {x} with {t}"),
    (r"(?:put|stick|add|slap)\s+(?:an?|the)\s+(?P<t>[\w-]+)\s+tag\s+(?:on|to|onto)\s+(?P<x>.+)", "tag {x} with {t}"),
    (r"(?:apply|add)\s+the\s+tag\s+(?P<t>[\w-]+)\s+to\s+(?P<x>.+)", "tag {x} with {t}"),
    (r"add\s+(?P<t>[\w-]+)\s+to\s+(?P<x>.+?)['’]s\s+tags", "tag {x} with {t}"),
    # complete
    (r"(?:close|dismiss|clear)\s+(?P<x>.+?\breminder)", "complete {x}"),
    # navigate
    (rf"(?:jump|navigate|head|skip|flip)\s+(?:over\s+)?(?:back\s+)?to\s+(?P<x>{_PLACES})", "go to {x}"),
    (rf"bring up\s+(?P<x>{_PLACES})", "open {x}"),
    # summarise
    (r"(?:boil down|condense|outline|brief me on|give me the gist of|short version of|the gist of)\s+(?P<x>.+)", "summarise {x}"),
    (r"what does\s+(?P<x>.+?)\s+say,?\s+in short", "summarise {x}"),
    # rename
    (r"(?:give|make)\s+(?P<x>.+?)\s+the\s+title\s+(?P<t>.+)", "rename {x} to {t}"),
    (r"(?:change|make|set)\s+(?P<x>.+?)['’]s\s+title(?:\s+to)?\s+(?P<t>.+)", "rename {x} to {t}"),
    #: A bare "the note" is the kind word, not the note's name: "rename the note passport to Travel ID" reads as typed.
    (r"(?:relabel|rename|retitle)\s+(?!(?:the |my |a |this |that )?(?:note|entry)\s)(?P<x>.+?\b(?:note|entry))\s+(?:as\s+)?(?P<t>(?!to\b)\S.*)", "rename {x} to {t}"),
    (r"(?P<x>.+?\b(?:note|entry))\s+should\s+be\s+(?:called|named|titled)\s+(?P<t>.+)", "rename {x} to {t}"),
)
_COMPILED = tuple((re.compile(rf"^{pattern}$", re.I), said) for pattern, said in _RULES)


def restate(command: str) -> str:
    """The canonical sentence `command` says in other words, or "" when no row reads it."""
    text = " ".join((command or "").split()).rstrip(" .")
    for pattern, said in _COMPILED:
        if found := pattern.match(text):
            return said.format(**{k: v.strip() for k, v in found.groupdict().items()})
    return ""
