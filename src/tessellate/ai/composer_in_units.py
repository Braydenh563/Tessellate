"""A figure of the reference in the unit asked for: "how tall is Everest in feet", then "what's that in miles" (L-chat-8402)."""

from __future__ import annotations

import re

from tessellate.ai import utilities

_UNIT = "|".join(sorted((re.escape(n) for n in utilities.UNITS if len(n) > 1), key=len, reverse=True))
_ASKED = re.compile(rf"^(?P<ask>how (?:tall|high|long|far|deep|wide|big|large|heavy|fast|hot|cold)\b.*?\D) in (?P<unit>{_UNIT})\W*$", re.I)
_ENDS = re.compile(rf" in (?:{_UNIT})$", re.I)
_THAT = re.compile(rf"^(?:(?:and|so|ok|okay) )?(?:what(?:'s| is|s)? |how (?:much|many|far|long) is )?(?:it |that |this )?(?:in|to) (?P<unit>{_UNIT})\W*$", re.I)
_FIGURE = re.compile(rf"(?P<n>\d[\d,]*(?:\.\d+)?) ?(?P<million>million )?(?P<unit>{_UNIT}|m)\b")

_WORKED = re.compile(r"(?P<of>.+?) is (?P<to>\S+ .+?)\.(?:\s|$)")
#: The line that names the card a loose reading came from: the figure says what it is of.
_NEAR = re.compile(r"^The closest I have is on this: .*\n+")


def apart(question: str) -> tuple[str, str]:
    """(the ask without its unit, the unit), or two empty strings."""
    found = _ASKED.match(" ".join(question.split()))
    return (found["ask"], found["unit"]) if found else ("", "")


def carried(said: str, base: str) -> str:
    """"What's it in kilometres" after "how long is a marathon in miles", as the whole question."""
    found = _THAT.match(said.strip())
    return f"{_ENDS.sub('', base)} in {found['unit']}" if found and base.lower().startswith("how ") else ""


def put(text: str, unit: str) -> str:
    """The answer led by its first figure in `unit`; "" when it holds none of that measure, the text alone when it is in it already."""
    want = utilities.UNITS[unit.lower()]
    for found in _FIGURE.finditer(text):
        have = utilities.UNITS.get(found["unit"].lower())
        if not have or have[0] != want[0]:
            continue
        if have[2] == want[2]:
            return text
        number = float(found["n"].replace(",", "")) * (1e6 if found["million"] else 1)
        worked = utilities.answer(f"{number:f}".rstrip("0").rstrip(".") + f" {found['unit']} in {unit}")
        said = _WORKED.match(worked[0][1]) if worked else None
        return f"**About {_whole(said['to'])}** ({said['of']}).\n\n{_NEAR.sub('', text)}" if said else ""
    return ""


def _whole(said: str) -> str:
    """"29,032.2 feet" as "29,032 feet": the figure it came from is no finer."""
    return re.sub(r"^(\d[\d,]{2,})\.\d+", r"\1", said)
