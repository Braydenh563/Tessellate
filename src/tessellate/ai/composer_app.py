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
    r"^what (?:does|do|can) (?!i\b|we\b)(?:the |a |an )?(?P<x>[\w &-]+?) (?:do|for me)$",
    r"^(?:can|could) (?:i|we) (?P<x>.+)$",
    r"^(?:can|could|do) (?:you|u) (?P<x>(?:back ?up|read(?! my (?:mind|thoughts|palm|lips))|open|export|import|sync|store|keep|print|translate|record|transcribe|encrypt|scan|recogni[sz]e) .+)$",
    r"^(?:does|do|will|is|are) (?P<x>(?:this|it|the app|tessellate|my (?:data|notes|stuff))\b.*)$",
))
#: Words that say how it is asked, not what about.
_SMALL = frozenset(
    "a an the my your have got this it its that these some any all of to in on for with from at by as is are be do does get make made set up out off back into onto new use using turn change switch put see find show "
    "things stuff something anything app tessellate here i me you we one two up about and or if when please again work works want need go few every each another week day month bigger smaller larger size who anyone else types".split())
#: "search for a job", "record a song": the verb is the app's, the thing is not.
_ELSEWHERE = re.compile(r"\b(?:a job|jobs|a flat|a house|a song|a car|a doctor|a partner|a hotel|a flight)\b", re.I)
_WHOLE_APP = re.compile(r"^(?:is|does|will) (?:this|the app|tessellate|this app)\b.*\b(?:free|cost|safe|secure|private|offline|online)\b", re.I)
#: "do you send my stuff to the internet", "can you see my screen", "does anyone else see my notes": who gets what they write.
_WHO_SEES = re.compile(
    r"^(?:(?:do|does|can|could|will|would|are|is) (?:you|u|the app|this|it|this app|tessellate|anyone(?: else)?|anybody(?: else)?|someone|other people|your (?:makers|company)|my boss|the ai)\b.*\b(?:send|share|upload|sell|spy|track|collect|see|read|watch|access|look at|listen|store|keep|save)\w*\b.*\b(?:my (?:notes|stuff|data|screen|files|documents|information|writing|messages|chats|computer|location)|me|what i (?:type|write|say))\b"
    r"|(?:is|are) (?:my (?:notes|data|stuff|information)|what i (?:type|write)) (?:private|safe|secure|shared|sent)\b)", re.I)
#: "in here", "in this app": said of the app in so many words.
_IN_HERE = re.compile(r" (?:in|on|inside|within|with) (?:here|this app|the app|this|tessellate)$", re.I)
_THEN = re.compile(r",? and (?:where|how|what|when|why|is|does|do|can)\b.*$", re.I)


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
    said = _THEN.sub("", _IN_HERE.sub("", said))
    return next((m["x"] for form in _FORMS if (m := form.match(said))), "")


def _words(subject: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z]+", subject.replace("back up", "backup")) if w not in _SMALL and len(w) > 2]


def answer(question: str) -> dict | None:
    """The Guide's answer (`content`, `badges`) when the thing asked about is the app's, every word of it; else None."""
    from tessellate.ai import help_chat

    if _WHOLE_APP.match(question.strip()):
        return _said(help_chat.offline_answer(question))
    if _WHO_SEES.match(question.strip()) and not re.search(r"\b(?:notes?|pdfs?|files?|images?|photos?|writing) (?:about|on|from)\b", question, re.I):
        return _said(help_chat.offline_answer(_PRIVATE), then=True)
    words = _words(subject(question))
    if _ELSEWHERE.search(question):
        return None
    if not words or not any(w in _names() for w in words):
        return None
    topics = help_chat.topics_for(question)
    if not topics or not all(re.search(rf"\b{re.escape(w)}", _held(topics[0])) for w in words):
        return None
    return _said(help_chat.offline_answer(question), needs=bool(re.search(r"\bneeds?\b", question, re.I)))


_PRIVATE = "is my data private"


def _held(topic: dict) -> str:
    return " ".join([str(topic["id"]).replace("-", " "), *topic.get("keywords", ()), str(topic.get("body", ""))]).lower()


def _said(reply: dict, needs: bool = False, then: bool = False) -> dict | None:
    said = "\n\n".join(p for p in str(reply.get("content") or "").split("\n\n") if not p.startswith("**Related:**"))
    if then:  # the topic's "Yes." answers "is it private", not "can you see my notes"
        said = re.sub(r"^Yes\. ", "", said)
    if needs and said.startswith("Yes, it works offline"):  # "does this need internet"
        said = "No, it works offline" + said[len("Yes, it works offline"):]
    return {"content": said, "badges": reply.get("badges") or []} if said else None
