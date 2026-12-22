"""A nickname in plain words (w-nicknames-1222): "call Genevieve Gen", "Gen is Genevieve's nickname", "stop calling
Genevieve Gen", and the question "what is Genevieve's nickname". Pure reading: `contact_acts` plans the act and
`api/chat_people.py` answers the question.

"Call Genevieve Gen" has the shape of "call Tom Smith", a phone call: it is a nickname only when the second name is a
short form of the first (`said_names.is_short_for`), or the sentence says so ("from now on", "also call")."""

from __future__ import annotations

import re

from tessellate.core.request_words import ACT_LEAD
from tessellate.entry import said_names

_WHO = r"(?P<who>[\w'’-]+(?:\s[\w'’-]+){0,3}?)"
_NAME = r"[\"'“‘]?(?P<name>[\w'’-]+(?:\s[\w'’-]+){0,2}?)[\"'”’]?"
_KIND = r"(?:nickname|pet name|short name|other name)"
_CALL = re.compile(rf"{ACT_LEAD}call\s+{_WHO}\s+(?P<name>[\w'’-]+)$", re.I)
_SET = tuple(re.compile(pattern, re.I) for pattern in (
    rf"{ACT_LEAD}(?:also\s+call|nickname)\s+(?P<who>[\w'’-]+)\s+(?:as\s+)?{_NAME}$",
    rf"{ACT_LEAD}call\s+(?P<who>[\w'’-]+)\s+{_NAME}\s+(?:from now on|for short|as well|too)$",
    rf"^{_NAME}\s+is\s+(?:a\s+|the\s+)?{_KIND}\s+(?:of|for)\s+{_WHO}$",
    rf"^{_NAME}\s+is\s+short\s+for\s+{_WHO}$",
    rf"^{_NAME}\s+is\s+{_WHO}['’]s\s+{_KIND}$",
    rf"^{_WHO}['’]s\s+{_KIND}\s+(?:is|should be)\s+{_NAME}$",
    rf"^{_WHO}\s+(?:is\s+also\s+(?:called|known\s+as)|goes\s+by)\s+{_NAME}$",
    rf"{ACT_LEAD}(?:add|give)\s+(?:the\s+|a\s+)?{_KIND}\s+{_NAME}\s+(?:to|for)\s+{_WHO}$",
    rf"{ACT_LEAD}(?:set|make|change)\s+{_WHO}['’]s\s+{_KIND}\s+(?:to\s+)?{_NAME}$",
))
_UNSET = tuple(re.compile(pattern, re.I) for pattern in (
    rf"{ACT_LEAD}(?:stop\s+calling|don['’]?t\s+call|do\s+not\s+call)\s+(?P<who>[\w'’-]+)\s+{_NAME}(?:\s+(?:any\s?more|now))?$",
    rf"{ACT_LEAD}(?:remove|delete|drop|take)\s+(?:the\s+)?{_KIND}\s+{_NAME}\s+(?:from|off)\s+{_WHO}$",
    rf"^{_WHO}\s+(?:is\s+no\s+longer|is\s?n['’]?t|is\s+not)\s+called\s+{_NAME}(?:\s+any\s?more)?$",
))
#: "my cat", "it", "the city of light", "call me Sam", "call Tom back": not a person or not a name.
_NOT_A_NAME = frozenset(
    "i me my we us our you your it its this that these those the a an he she him her his they them their who what which "
    "back again now later soon today tonight tomorrow yesterday please asap about to at on for from with and or not".split()
)
_ASKS = tuple(re.compile(pattern, re.I) for pattern in (
    rf"^what(?:['’]s|\s+is|\s+are|\s+was)\s+{_WHO}['’]s?\s+(?:nicknames?|pet\s+names?|short\s+name|other\s+names?)$",
    rf"^what\s+else\s+(?:is|do\s+(?:i|we|people)\s+call)\s+{_WHO}(?:\s+(?:called|known\s+as))?$",
    rf"^does\s+{_WHO}\s+have\s+(?:a\s+|any\s+)?(?:nicknames?|other\s+names?)$",
    rf"^(?:who|what)\s+is\s+{_WHO}\s+(?:short|a\s+nickname|the\s+nickname)\s+for$",
    rf"^whose\s+nickname\s+is\s+{_WHO}$",
))


def _said(name: str) -> str:
    """A name typed in small letters gets its capital."""
    return name.title() if name.islower() else name


def _parsed(intent: str, who: str, name: str) -> dict | None:
    if _NOT_A_NAME & {*who.casefold().split(), *name.casefold().split()} or who.casefold() == name.casefold():
        return None
    return {"intent": intent, "contact": _said(who), "name": _said(name), "about": _said(who)}


def read(text: str) -> dict | None:
    """`{intent, contact, name}` for a sentence that gives or takes off a nickname, or None."""
    said = " ".join(text.split()).rstrip(" .!")
    for intent, patterns in (("contact_unnickname", _UNSET), ("contact_nickname", _SET)):
        if found := next((m for p in patterns if (m := p.match(said))), None):
            return _parsed(intent, found["who"], found["name"])
    found = _CALL.match(said)
    if found and said_names.is_short_for(found["name"], found["who"]):
        return _parsed("contact_nickname", found["who"], found["name"])
    return None


def asks(question: str) -> str | None:
    """Whose other names the question asks for, or None."""
    said = " ".join((question or "").split()).rstrip(" ?.!")
    found = next((m for p in _ASKS if (m := p.match(said))), None)
    return found["who"] if found and not _NOT_A_NAME & set(found["who"].casefold().split()) else None
