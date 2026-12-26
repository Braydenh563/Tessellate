"""The animated background by chat: "shuffle the bg pls", "next wallpaper", "change the background every hour".

Each is done at once by the page (`BgArtKit.shuffle`, bg-art-scenes.js), which has the backgrounds, the ones ticked and
the Undo: here a sentence only becomes `background:<how>`, where how is "next" or a value of the timer (`bg-turn`).
The whole sentence is matched, so a note about a background, or "change the background to X", is left alone
(`tests/test_background_asks_1225.py`).
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:please|pls|plz|hey|ok|okay|now|so|and|then|can you|can u|could you|would you|will you|i want you to|i want to|i'?d like (?:you )?to|let'?s|just)\s+)*"
_TAIL = r"(?:\s+(?:please|pls|plz|now|again|thanks|thank you|ty|for me|right now))*[\s.!?]*$"
_ART = r"(?:the |my |these |this |a |an |another |all )*(?:animated |live |generative |app |app'?s )?(?:background|bg|backdrop|wallpaper)s?(?: (?:art|picture|image|style|animation)s?)?"
_CHANGING = r"(?:shuffl|chang|switch|cycl|rotat|turn)ing"


def _c(body: str):  # noqa: ANN202
    return lazy_compile(f"{_LEAD}(?:{body}){_TAIL}", re.I)


#: How often, as the timer's own values.
_EVERY = {
    "quarter": r"(?:every (?:15|fifteen) min(?:ute)?s|every quarter (?:of an )?hour)",
    "hour": r"(?:every (?:1 |one )?hour|hourly|once an hour)",
    "day": r"(?:every ?day|daily|once a day)",
    "open": r"(?:(?:each|every) time (?:i open|the app opens|it opens)(?: (?:the app|it|up))?)",
}
_OFTEN = "|".join(f"(?P<{how}>{words})" for how, words in _EVERY.items())
_TIMED = _c(rf"(?:shuffle|change|switch|cycle(?: through)?|rotate)\s+{_ART}\s+(?:{_OFTEN})")
_STOP = _c(
    rf"(?:stop|quit|pause|turn off|switch off|disable)\s+(?:{_CHANGING}\s+{_ART}|{_ART}\s+(?:from\s+)?(?:{_CHANGING}|shuffle|timer))"
    rf"|(?:keep|leave)\s+{_ART}\s+(?:as it is|the same|like this|still on this one)|keep this (?:background|bg|wallpaper)")
_START = _c(rf"(?:start|keep|turn on|switch on|enable)\s+(?:{_CHANGING}\s+{_ART}|{_ART}\s+(?:shuffle|timer|{_CHANGING}))")
_NEXT = _c(
    rf"(?:shuffle|change|switch|swap|rotate|cycle|randomi[sz]e|skip)\s+(?:up\s+)?{_ART}(?:\s+(?:up|around))?"
    rf"|(?:(?:give me|show me|show|pick|choose|try|i want|get me|use)\s+)?(?:a |an |the |my )?(?:next|new|different|another|random|other)\s+{_ART}"
    rf"|{_ART}\s+(?:shuffle|please)")

_LINES = {
    "next": "Here is another background.",
    "quarter": "The background changes every 15 minutes now.",
    "hour": "The background changes every hour now.",
    "day": "The background changes every day now.",
    "open": "The background changes each time the app opens now.",
    "never": "The background stays as it is now.",
    "on": "The background changes by itself now.",
}


def _act(how: str) -> dict:
    return {"intent": "navigate", "surface": f"background:{how}", "line": _LINES[how]}


def read(text: str) -> dict | None:
    """The act `text` is, or None."""
    said = " ".join((text or "").split())
    if len(said) > 90 or not re.search(r"\b(?:background|bg|backdrop|wallpaper)", said, re.I):
        return None
    if found := _TIMED.match(said):
        return _act(next(how for how, words in found.groupdict().items() if words))
    return next((_act(how) for how, pattern in (("never", _STOP), ("on", _START), ("next", _NEXT)) if pattern.match(said)), None)
