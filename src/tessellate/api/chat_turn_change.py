"""Whether a sentence asks for a change to the notes, not a figure about them.

Moved out of `chat_turn.py` for its size cap; `chat_turn._asks_change` re-exports it.
"""

from __future__ import annotations

import re

from tessellate.ai import recognise

#: The words before a request ("can you please", "hey, could you"), any
#: number of them, then the verb of a change, then its object (`_asks_change`).
_LEAD_IN = re.compile(
    r"^\s*(?:(?:please|pls|plz|kindly|hey|hi|ok|okay|so|now|just|can you|could you|would you|will you|go ahead and)\b[\s,]*)*",
    re.I,
)


_CHANGE_VERB = re.compile(
    r"(?:save|create|make|add(?!\s+(?:up|together)\b)|write|draft|delete|remove|bin|move|tag|untag|rename|pin|unpin|set|"
    r"link|unlink|file|archive|restore|edit|update|change|mark|tick|complete|merge|split|tidy|clean|clear|put|jot)\b"
    r"(?:\s+(?:up|down|off|away|out)\b)?",
    re.I,
)


#: "remind me" is a change only with what to be reminded of or when
#: ("remind me to call mum", "remind me tomorrow"), not "remind me how many".
#: A time phrase straight after it is the recogniser's to find (the one
#: reader of date words, tests/test_one_reader.py).
_REMIND = re.compile(r"remind\s+me\s+(?:to|at|in|on|by|every|before|after)\b", re.I)


_REMIND_ME = re.compile(r"remind\s+me\s+", re.I)


#: "remind me about my first note", "remind me of ..." name what to be
#: reminded of; "remind me of what is due" asks (`_QUESTION_WORDS`).
_REMIND_OF = re.compile(r"remind\s+me\s+(?:about|of)\s+(?!(?:how|what|when|where|which|who|whether|why)\b)\w", re.I)


#: What a change can be done to: the app's things, or a word pointing at one.
_CHANGE_OBJECTS = {
    "note", "notes", "entry", "entries", "reminder", "reminders", "task", "tasks", "to-do", "to-dos", "todo", "todos",
    "tag", "tags", "label", "labels", "category", "categories", "folder", "folders", "document", "documents", "doc",
    "docs", "file", "files", "pdf", "pdfs", "board", "boards", "map", "maps", "link", "links", "skill", "skills",
    "page", "pages", "checklist", "checklists", "item", "items", "it", "them", "this", "that", "these", "those",
    "everything",
    #: What of a note a change is done to ("change the title of my first note").
    "title", "name", "body", "text", "date", "contents", "content", "description", "summary", "colour", "color",
}


#: After an object, the word that makes it a figure asked for ("clean my
#: notes count", "mark my reminders count"), not a thing to change.
_COUNT_WORDS = {"count", "counts", "total", "totals", "number", "tally", "size", "length"}


#: Words that end the object before a thing is named ("set of tags", "make
#: sense of", "update on", "add three and four", "update me on").
_OBJECT_STOPS = {
    "of", "on", "in", "for", "about", "with", "and", "or", "me", "us", "how", "what", "when", "where",
    "which", "who", "whether", "why", "is", "are", "do", "does", "i",
}


def _asks_change(question: str) -> bool:
    """Whether a sentence asks for a change, not a figure (`_facts_turn`): an
    imperative verb whose object, within four words and before a stop, is a
    thing the app can change ("save my first note", "tag it work"). "to" and
    "from" are passed ("add to my first note"); "of" is a stop unless a part
    of a note was named first ("change the title of my first note").
    "tag cloud of my notes", "file count", "clean my notes count" and "add
    three and four" name none."""
    start = _LEAD_IN.match(question).end()
    if _REMIND.match(question, start) or _REMIND_OF.match(question, start):
        return True
    remind = _REMIND_ME.match(question, start)
    if remind and any(at == 0 for at, _, _ in recognise.find(question[remind.end():])):
        return True
    verb = _CHANGE_VERB.match(question, start)
    if not verb:
        return False
    words = re.findall(r"[a-z]+(?:-[a-z]+)*|\d+", question[verb.end():].lower())[:5]
    for i, word in enumerate(words[:4]):
        if word in _CHANGE_OBJECTS:
            return not (i + 1 < len(words) and words[i + 1] in _COUNT_WORDS)
        if word in _OBJECT_STOPS:
            return False
    return False
