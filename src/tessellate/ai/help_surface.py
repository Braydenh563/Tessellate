"""A what-question that names a part of the app (L-chat-182), kept out of `help_chat` (line cap)."""
import re

from tessellate.ai import note_recency
from tessellate.core.lazyre import lazy_compile

#: Words that make a request polite or pointed without naming anything: "undo
#: the last change" asks for Undo as much as "undo" does (Z64).
FEATURE_FILLER = frozenset({"the", "a", "an", "my", "that", "this", "it", "last", "latest", "please"})


#: "and last week?" carries on the question before; it is not asking for the Timeline tab. "who wrote it" is a
#: question about a note, not the name of a tool (R9-9).
ABOUT_AN_ANSWER = lazy_compile(r"^\s*(?:is|are|was|what|what's|whats|who|when|where|why|how|do|does|did|can|the)\b|\b(?:it|its|one|they|them)\b", re.I)

#: "what is the graph tab", "what does the whiteboard do", "what's the bin for": a question about a part of the app, not
#: a how-to, so it is not the "how do I" frame (L-chat-182: it was answered "that's general knowledge").
_FILLER = {"the", "for", "and", "you", "can", "how", "what", "does", "this", "that", "with", "tell", "about", "work", "tabs", "page"}
_WHAT_FRAME = re.compile(r"^\s*(?:what(?:'s| is| are| does| do| can| could)|tell me about|explain)\s+(?:the\s+|a\s+|an\s+|my\s+)?", re.I)


def surface_word(question: str) -> str:
    """The word of a what-question that names the app's own part ("the graph tab" is Graph;
    "a sourdough starter" shares a keyword with Templates but not its name), or ""."""
    framed = _WHAT_FRAME.match(question)
    #: Lazy: help_chat builds its keyword tables on import (46 ms of the composer's cold import, tests/test_engine_budgets.py).
    from tessellate.ai import help_chat

    topics = help_chat._matching_topics(question) if framed else []
    if not topics:
        return ""
    named = {w[:5] for w in re.findall(r"[a-z]{3,}", f"{topics[0].get('id', '')} {help_chat.topic_title(topics[0])}".lower())}
    #: Only the first word after the frame names the part: "the zorblax code" is a thing in the notes, not Code files.
    words = re.findall(r"[a-z]{3,}", question[framed.end():].lower())
    first = next((w for w in words if w not in _FILLER), "")
    #: "the table number" asks a note for its number (composer_property), not the Table feature of the whiteboard.
    if first and words[words.index(first) + 1 : words.index(first) + 2] == ["number"]:
        return ""
    return first if first[:5] in named else ""


#: "the picture in the Leafeon note": the part is asked of one named note, which is the notes' to answer.
_IN_A_NOTE = lazy_compile(r"\b(?:in|of|on|from)\s+(?:my\s+|the\s+)?\S+(?:\s+\S+)?\s+note\b", re.I)


#: "Still open" names a list and is also how one asks after one's own work ("what is still open on the launch"):
#: the part only where the words say so ("the Still open list"), or a where-question, which is not framed here.
_STILL_OPEN_ASKED = lazy_compile(r"\bstill open\b(?!\s+(?:list|page|view|tab|widget|do)\b)", re.I)


def asks_about_a_part(question: str, notes: list[dict]) -> bool:
    """The question names an app part and no note mentions it: it asks about the app, not the notes."""
    #: "what are my recent notes" asks for notes by age, though "recent notes" is also a Dashboard widget (L-chat-1664).
    if _IN_A_NOTE.search(question) or _STILL_OPEN_ASKED.search(question) or note_recency.is_recency_ask(question):
        return False
    word = surface_word(question)
    return bool(word) and not any(word in f"{n.get('title') or ''} {n.get('content') or ''}".lower() for n in notes)
