"""A question about the app itself, asked in chat: the Guide's own answer, in the chat (L-chat-8402).

The Guide knew ("Choose Delete in the note's own menu"), while chat read the same words as a note search, a listing or a
dictionary look-up. What counts as the app's is read from the Guide's topics, so a new topic is answered here at once.
"""

from __future__ import annotations

import re
from functools import lru_cache

_FORMS = tuple(re.compile(p, re.I) for p in (
    r"^(?:so |ok |hey |please )*(?:how (?:do|can|would|should|to)(?: (?:i|you|we|u))?|where (?:do|can) (?:i|you|we)|where (?:is|are)|is there (?:a|any) way to) (?P<x>.+)$",
    r"^what(?:'?s| is| are) (?:the |a |an )?(?P<x>[\w &-]+?) (?:for|used for|good for)$",
    r"^what (?:does|do|can) (?:the |a |an )?(?P<x>[\w &-]+?) (?:do|for me)$",
    r"^(?:can|could) (?:i|we) (?P<x>.+)$",
    r"^(?:does|do|will|is|are) (?P<x>(?:this|it|the app|tessellate|my (?:data|notes|stuff))\b.*)$",
))
#: Words that say how it is asked, not what about.
_SMALL = frozenset(
    "a an the my your this it its that these some any all of to in on for with from at by as is are be do does get make made set up out off back into onto new use using turn change switch put see find show "
    "things stuff something anything app tessellate here i me you we one two up about and or if when please again work works want need go".split())
#: "search for a job", "record a song": the verb is the app's, the thing is not.
_ELSEWHERE = re.compile(r"\b(?:a job|jobs|a flat|a house|a song|a car|a doctor|a partner|a hotel|a flight)\b", re.I)
_WHOLE_APP = re.compile(r"^(?:is|does|will) (?:this|the app|tessellate|this app)\b.*\b(?:free|cost|safe|secure|private|offline|online)\b", re.I)


@lru_cache(maxsize=1)
def _names() -> frozenset:
    """The words the Guide's topics go by: their ids, their labels and the keywords of one word."""
    from tessellate.ai import help_chat

    said: set[str] = set()
    for topic in help_chat.HELP_TOPICS:
        said.update(str(topic["id"]).split("-"))
        said.update(k for k in topic.get("keywords", ()) if " " not in k)
    return frozenset(_stem(w.lower()) for w in said if len(w) > 2 and w.lower() not in _SMALL)


def _stem(word: str) -> str:
    return re.sub(r"(?:ies|ing|ed|es|s|e)$", "", word) if len(word) > 4 else word


def subject(question: str) -> str:
    said = " ".join(question.lower().replace("’", "'").split()).strip(" ?.!")
    return next((m["x"] for form in _FORMS if (m := form.match(said))), "")


def _words(subject: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z]+", subject.replace("back up", "backup")) if w not in _SMALL and len(w) > 2]


def answer(question: str) -> dict | None:
    """The Guide's answer (`content`, `badges`) when the thing asked about is the app's, every word of it; else None."""
    from tessellate.ai import help_chat

    if _WHOLE_APP.match(question.strip()):
        return _said(help_chat.offline_answer(question))
    words = _words(subject(question))
    if _ELSEWHERE.search(question):
        return None
    if not words or not any(w in _names() for w in words):
        return None
    topics = help_chat.topics_for(question)
    if not topics:
        return None
    held = " ".join([str(topics[0]["id"]).replace("-", " "), *topics[0].get("keywords", ()), str(topics[0].get("body", ""))]).lower()
    if not all(re.search(rf"\b{re.escape(w)}", held) for w in words):
        return None
    return _said(help_chat.offline_answer(question), needs=bool(re.search(r"\bneeds?\b", question, re.I)))


def _said(reply: dict, needs: bool = False) -> dict | None:
    said = "\n\n".join(p for p in str(reply.get("content") or "").split("\n\n") if not p.startswith("**Related:**"))
    if needs and said.startswith("Yes, it works offline"):  # "does this need internet"
        said = "No, it works offline" + said[len("Yes, it works offline"):]
    return {"content": said, "badges": reply.get("badges") or []} if said else None
