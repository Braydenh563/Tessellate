"""The loose ways a person says "save this" ("jot this down: ...", "log that ...", "put this in my notes:
..."), and the words of the asking that are not the note's own ("to self", "for me") (a1 1222).

`plain` says a sentence with the head `commands_notes` reads; a head it does not know is left alone."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_HERE = r"(?:(?:in(?:to)?|to|on) (?:my|the) (?:notes|notebook))"
_IT = r"(?:this|that|it|the following|these|something)"
#: A colon (or a dash) says where the words start, so any of these may come before one.
_THEN = r"\s*(?::|\s-|\s–)\s*"
_WITH_COLON = lazy_compile(
    rf"^(?:(?:please |just )?(?:jot|note|write|get|put|take|scribble) {_IT} down(?: for me)?(?: {_HERE})?"
    rf"|(?:jot|note|log|record|capture|save|store|keep|remember|write)(?: {_IT})?(?: down)?(?: {_HERE})?"
    rf"|(?:put|add|stick|pop|drop|save|write)(?: {_IT})? {_HERE}"
    rf"|(?:save|keep|store|add|file|write|put) {_IT} (?:as|in|into) an? (?:new |quick )?note"
    rf"|(?:add|save|write|make|take|create|new|quick|another) ?(?:an? )?(?:new |quick )?(?:memo|entry|reminder to self)|memo|capture|idea|thought){_THEN}(?=\S)",
    re.I,
)
#: "log that I ran 5 km": what follows "that" is the note.
_THAT = lazy_compile(r"^(?:log|record|capture|save|jot|write|note|make a record|keep a record|put on record|keep in mind|bear in mind|don['’]?t (?:let me )?forget|do not forget|for the record,?|fyi,?)(?: down)?(?: that)\s+(?=\S)", re.I)
#: "remember the wifi code is tulip77": a thing and what it is. "remember when ..." and "remember to ..." are not.
_FACT = lazy_compile(
    r"^(?:remember|don['’]?t forget)(?: that)? (?!my name\b)(?=(?:the|my|our|his|her|their|this|[A-Z][\w'’-]+(?:['’]s)?)\b(?! (?:time|day|name) (?:when|i|we)\b).{0,80}?\b(?:is|are|was|were|has|have|starts?|ends?|needs?|costs?|=)\b)(?!.*\?\s*$)",
    re.I,
)
_NEW_NOTE = lazy_compile(r"^(?:new|quick|another) note (?!(?:about|on|for|called|named|titled|taking|app|book|please|from|template|in|with)\b)(?=\S)", re.I)
_AS_A_NOTE = lazy_compile(rf"^(?:save|keep|store|add|file) (?!{_IT}\b|(?:the|your|last|my) (?:last |latest )?(?:answer|reply|response|chat|message|summary|recap)\b)(?P<x>.+?) as an? (?:new |quick )?note$", re.I | re.S)
#: "add up the words in my notes" is a sum, never a note to make.
_IN_MY_NOTES = lazy_compile(rf"^(?:add(?! (?:up|together)\b)|put|save|write|stick|pop|jot|log|record) (?!{_IT}\b|(?:the|a|an|my) (?:link|tag|photo|picture|image|file|board|map|document|answer|reply)\b)(?P<x>.+?)(?: down)? {_HERE}$", re.I | re.S)

_FOR_ME = lazy_compile(r"^(?:(?:to (?:my)?self|to me|for me|for myself|for later|please)\b[\s:,–-]*)+", re.I)
_FOR_THE = lazy_compile(r"^for (?:the|my|our) (?=\S+(?: \S+){0,5}$)", re.I)


def plain(text: str) -> str:
    """`text` with a loose "save this" said as "make a note: ...", or `text` itself."""
    if found := _WITH_COLON.match(text) or _THAT.match(text) or _FACT.match(text) or _NEW_NOTE.match(text):
        return f"make a note: {text[found.end():]}"
    found = _AS_A_NOTE.match(text.rstrip(" .")) or _IN_MY_NOTES.match(text.rstrip(" ."))
    return f"make a note: {found.group('x')}" if found else text


def own_words(rest: str) -> str:
    """The note's own words, without who the asking says it is for: "to self - call the bank" is "call the bank",
    "for the kitchen snag list" is "kitchen snag list". Words after a colon keep their subject."""
    said = _FOR_ME.sub("", rest)
    return (_FOR_THE.sub("", said) if ":" not in said else said) or rest


def lines_kept(found: dict | None, typed: str) -> dict | None:
    """A new note with the line breaks it was typed with: the readers see one line, and "jot this down: milk /
    eggs / bread" is three. Only the spaces change; words the two do not share leave the note as read."""
    if not found or found.get("intent") != "new_note" or "\n" not in typed.strip():
        return found
    words = str(found.get("content") or "").split()
    at = re.search(r"\s+".join(map(re.escape, words)) + r"\s*$", typed, re.I) if words else None
    return {**found, "content": words[0] + at.group(0).strip()[len(words[0]):]} if at else found
