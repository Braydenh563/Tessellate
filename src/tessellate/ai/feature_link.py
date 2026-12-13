"""The app's own place a short message names, linked under the answer it got.

The owner, 2026-12-13 (model off): "code editor" was answered from two
documents that mention it and nothing else. "It should provide stuff relating
to the words like it did but also provide links to the feature or action if
one is relevant." The notes still answer; when the words, framing aside, are
one of the app's places by name or alias (`find_it`'s catalogue, read from
Tools and features), its link follows the answer as its own line, the Ask box's
one acting offer (`digestOffer`). Only a whole name, and only one: "notes
with a table" shares a word with many places and names none of them.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: The words around a subject that ask about it rather than name a place.
_FRAME = lazy_compile(
    r"^\s*(?:(?:please\s+)?(?:tell me|show me what (?:i have|you have|my notes say)|what do (?:my notes|i|you) (?:say|have|know)"
    r"|what have i (?:got|written|said)|anything|something)\s+(?:about|on)\s+|(?:what about|about)\s+)",
    re.I,
)
#: A name is short: past three words it is a question with a place's word in it.
_MAX_WORDS = 3


def offer(question: str) -> dict | None:
    """The open offer for the one place `question` names, else None."""
    from tessellate.ai import find_it
    from tessellate.ai.composer_help import _ABOUT_AN_ANSWER, _FEATURE_FILLER

    text = _FRAME.sub("", re.sub(r"[?.!\s]+$", "", (question or "").strip()), count=1)
    words = [w for w in re.findall(r"[a-z]+", text.lower()) if w not in _FEATURE_FILLER]
    #: "is it the timer", "the second one": about an answer, never a place.
    if not 1 <= len(words) <= _MAX_WORDS or _ABOUT_AN_ANSWER.search(" ".join(words)):
        return None
    named = [place for score, place in find_it.find(" ".join(words)) if score >= find_it.EXACT]
    if len(named) != 1:
        return None
    return {"kind": "open", "label": find_it.link_label(named[0]), "surface": named[0].key}


def with_link(question: str | None, text: str, follow: object = None) -> tuple[str, dict | None]:
    """`text` with the place's link as its last line, and the offer; unchanged and
    None when none, or when the turn is a follow-on (it reads the last answer)."""
    link = None if follow else offer(question or "")
    if link is None or link["label"] in text:
        return text, None
    return f"{text.rstrip()}\n\n{link['label']}", link


def offer_events(events: list, link: dict | None) -> list:
    """The answer's events with the link's offer: one offer an answer, so a
    next-question offer already there rides along on it (`also`)."""
    if link is None:
        return events
    asks = [e for e in events if isinstance(e, dict) and e.get("type") == "offer" and (e.get("offer") or {}).get("kind") == "ask"]
    rest = [e for e in events if not any(e is a for a in asks)]
    return [*rest, {"type": "offer", "offer": {**link, "also": [a["offer"] for a in asks]}}]
