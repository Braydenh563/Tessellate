"""What an ask for writing says about the piece: who, how old, how long, when, where, how much and on what terms.

Everything found here goes into the piece; what was not said is left to a [bracket] by the writer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from tessellate.core.calendar_words import MONTH_ALT_LOWER, WEEKDAY_ALT_LOWER

_NUMBER = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty)"
_DAY = rf"(?:(?:next |this |on )?(?:{WEEKDAY_ALT_LOWER})(?: (?:the )?\d{{1,2}}(?:st|nd|rd|th)?\b(?! ?(?:am|pm|:)))?(?: (?:of )?(?:{MONTH_ALT_LOWER}))?|\d{{1,2}}(?:st|nd|rd|th)? (?:of )?(?:{MONTH_ALT_LOWER})|tomorrow|tonight|next (?:week|month|weekend)|this weekend|the following (?:week|day|month)|the week after)"
_KIN = (r"grandad|granddad|grandpa|grandfather|grandma|granny|grandmother|nan|nana|gran|mum|mom|dad|mother|father|sister|brother|auntie|aunt|uncle|cousin|niece|nephew|son|daughter|wife|husband|partner|"
        r"best friend|friend|mate|boss|manager|coworker|co-worker|colleague|teacher|neighbour|neighbor|flatmate|lodger|tenant|babysitter|cleaner|nanny|employee|intern|volunteer|gardener|dog walker")
_NOT_A_NAME = frozenset("who whos whose that the a an and or for to is at on in of with her his their from after birthday wedding card".split())


@dataclass(frozen=True)
class Details:
    kin: str = ""
    name: str = ""
    age: str = ""
    years: str = ""
    day: str = ""
    time: str = ""
    place: str = ""
    price: str = ""
    terms: tuple = ()

    @property
    def who(self) -> str:
        """The name, else "your grandad" as the writer would say it: the kin word alone."""
        return self.name or self.kin


def _cap_days(text: str) -> str:
    return re.sub(rf"\b(?:{WEEKDAY_ALT_LOWER}|january|february|april|june|july|august|september|october|november|december)\b", lambda m: m[0].capitalize(), text, flags=re.I)


def _first(pattern: str, text: str, group: int = 0) -> str:
    found = re.search(pattern, text, re.I)
    return found[group].strip() if found else ""


def _name(text: str, kin: str) -> str:
    """A name said after the relation ("my sister Priya"), or before an owned thing ("Sam's invite")."""
    for pattern in (rf"\b(?:{_KIN}),? (?:called |named )?((?-i:[A-Z])[a-z]+)\b", r"\b(?:for|to|called|named) ((?-i:[A-Z])[a-z]+)(?=\b)", r"\b((?-i:[A-Z])[a-z]+)'s (?:wedding|birthday|dinner|party|bbq|leaving|retirement|invite|invitation|funeral)\b"):
        for found in re.finditer(pattern, text, re.I):
            word = found[1]
            if word[0].isupper() and word.lower() not in _NOT_A_NAME and not re.fullmatch(rf"(?i){WEEKDAY_ALT_LOWER}|{MONTH_ALT_LOWER}|{_KIN}", word):
                return word
    return ""


def read(raw: str) -> Details:
    text = " ".join(str(raw).replace("’", "'").split())
    kin = _first(rf"\b({_KIN})(?:'s)?\b", text, 1).lower()
    day = _cap_days(_first(rf"\b{_DAY}\b", text))
    day = re.sub(r"^(?:On|on) ", "", day)
    price = _first(r"[$£€]\s?\d[\d,]*(?:\.\d\d)?", text)
    if not price and (quid := re.search(r"\b(\d[\d,]*) ?(?:quid|pounds)\b", text, re.I)):
        price = f"£{quid[1]}"
    return Details(
        kin=kin, name=_name(text, kin),
        age=_first(r"\bturn(?:ing|s)? (\d{1,3})\b", text, 1) or _first(r"\b(\d{1,3})(?:st|nd|rd|th) birthday\b", text, 1),
        years=_first(rf"\b({_NUMBER}\+? (?:years?|months?))\b(?! old| olds?\b)", text, 1),
        day=day, time=_first(r"\b(?:from |at )?(\d{1,2}(?:[:.]\d\d)? ?(?:am|pm)|noon|midday)\b", text, 1).replace(" ", ""),
        place=_first(r"\bat ((?:our|my) (?:place|house|flat|home|garden|office)|the [a-z]+(?: (?:hall|club|park|pub|arms|cafe|centre))?)\b", text, 1),
        price=price,
        terms=tuple(t.strip(" .") for t in re.findall(r"(?:[,;.]\s*(?:and )?)((?:bring|no|please|collect|cash|dress|rsvp|kids|adults|byob|free|must|can deliver|pick up)\b[^,;.]*)", text, re.I)),
    )


def upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]
