"""The one reader of a typed yes or no (L-chat-8501): for a card that waits (`ai/consent.py`) and for an offer an answer
ended with (`ai/composer_offers.py`). Words only: what a yes does is the caller's."""

from __future__ import annotations

import re

#: What a yes is made of. A message is consent when, after the fillers are
#: dropped, it is only these (so "yes please" and "ok go ahead" are, and "yes
#: but only the first one" is a yes with more to it, `reply`). "Cool" and
#: "thanks" are how people close a subject, so they are no yes.
_YES_WORDS = (
    r"ye+s+|yeah+|yea|yep|yup|ya|yas|aye|y|k|kk|okay|ok|sure thing|sure|alright|all right|do it|do that|do so|do|go ahead|go for it|go on|go|please|"
    r"sounds (?:good|great|perfect|fine|lovely)(?: to me)?|that works(?: for me)?|works for me|perfect|good idea|great idea|why not|by all means|of course|"
    r"(?:that|it)(?: would|'d| will|'ll|'s| is)(?: be)? (?:good|great|lovely|nice|perfect|helpful|fine)|(?:i would|i'd)(?: (?:like|love|appreciate) (?:that|it|to))?|"
    r"let's(?: (?:do (?:it|that)|go))?|confirm|confirmed|absolutely|definitely|certainly|affirmative|make it so|proceed|be my guest|"
    r"if you (?:could|can|would|like|want)|you can|might as well|i do|👍|👌|✅"
)
_NO_WORDS = (
    r"no+|nope|nah+|n|cancel|don'?t|do not|never ?mind|nvm|nm|stop|forget (?:it|that|about it)|leave (?:it|that)(?: (?:alone|as it is|for now))?|scrap (?:that|it)|"
    r"not (?:now|yet|today|really|that one|this one|that|this|this time|needed|necessary)|maybe later|later|no need|don'?t (?:do (?:it|that)|bother|worry)|"
    r"do not do (?:it|that)|(?:i'd|i would|i) rather not|i(?:'m| am) (?:good|fine|ok|okay)|skip (?:it|that)|no way|👎"
)
_FILLER = re.compile(r"\b(?:please|thanks|thank you|ta|cheers|then|now|oh|well|so|um|hmm|actually|just|for me|mate|atlas|it's|its)\b")
_YES = re.compile(rf"^(?:(?:{_YES_WORDS})(?: |$))+$")
_NO = re.compile(rf"^(?:(?:{_NO_WORDS})(?: |$))+$")
#: A yes or a no with more after it: "yes but call it Pottery", "no, the dates".
_LEAD = re.compile(rf"^(?P<said>(?:(?:{_YES_WORDS}|{_NO_WORDS})(?:[\s,.!;:]+|$))+)(?:(?:but|and|only|just|with|instead|rather|actually|also)\b[\s,]*)*(?P<rest>.+)$", re.I)


def _words(question: str) -> str:
    low = str(question or "").lower().replace("’", "'")
    return " ".join(re.sub(r"[,.;:!?]+", " ", low).split())


#: A yes to an offer that only leans: too little to run a card that waits for one (`says`).
_LEANS = re.compile(r"^(?:why not|alright|all right)$")


def says(question: str) -> str | None:
    """"yes" or "no" when the whole message is a consent or a refusal, else None."""
    low = _words(question)
    return None if _LEANS.match(low) else _said(low)


def _said(low: str) -> str | None:
    if not low or len(low) > 60:
        return None
    if _NO.match(low):
        return "no"
    plain = " ".join(_FILLER.sub(" ", low).split())
    if plain and _NO.match(plain):
        return "no"
    return "yes" if _YES.match(low) or (plain and _YES.match(plain)) else None


def reply(question: str) -> tuple[str | None, str]:
    """`(verdict, the rest)`: "yes" is ("yes", ""), "yes but call it Pottery" ("yes", "call it Pottery"), and words that
    are neither (None, the message). The one reader of a typed yes or no, for a card and for an offer (L-chat-8501)."""
    said = " ".join(str(question or "").replace("’", "'").split())
    if (verdict := _said(_words(said))) is not None:
        return verdict, ""
    found = _LEAD.match(said)
    verdict = _said(_words(found["said"])) if found else None
    return (verdict, found["rest"].strip()) if verdict else (None, said)


def is_yes(question: str) -> bool:
    """A bare yes in any of its forms."""
    return reply(question) == ("yes", "")
