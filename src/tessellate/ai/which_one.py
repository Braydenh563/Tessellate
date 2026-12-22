"""The answer to "Which note about “harbor”: “Harbor plans” or “Harbor project”?" (the 2026-12-22 audit, a1).

Chat asked which of several notes a tag, a pin or a delete meant, and then read the reply ("the plans
one", "the second", the whole title) as a new question. The reply picks one of the titles the line
named, and the sentence that was asked about is said again with that title in it, so the same reader
makes the same card."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_ASKED = lazy_compile(r"Which note about “(?P<about>[^”]+)”: (?P<names>“.+”)\?$")
_ORDER = {"first": 0, "1st": 0, "1": 0, "second": 1, "2nd": 1, "2": 1, "third": 2, "3rd": 2, "3": 2, "last": -1}
_NTH = lazy_compile(r"^(?:the )?(?P<n>first|second|third|last|1st|2nd|3rd|[123])(?: (?:one|note))?$", re.I)


def _picked(reply: str, name: str, titles: list[str]) -> str | None:
    """The one title `reply` points at: by its place in the line, whole, or by words only it holds."""
    nth = _NTH.match(" ".join(reply.split()).rstrip(" .!"))
    if nth:
        at = _ORDER[nth.group("n").lower()]
        return titles[at] if at < len(titles) else None
    words = re.findall(r"[\w']+", name.lower())
    if not words or len(words) > 12:
        return None
    exact = [t for t in titles if t.lower() == name.lower()]
    held = exact or [t for t in titles if set(words) <= set(re.findall(r"[\w']+", t.lower()))]
    return held[0] if len(held) == 1 else None


def fill(reply: str, name: str, history: list[dict]) -> str | None:
    """The asked sentence with the picked title in it, or None when `reply` picks none of them.
    `name` is the reply without its small words ("the plans one" is "plans")."""
    last = history[-1] if history else {}
    asked = _ASKED.search(" ".join(str(last.get("answer") or "").split()))
    if asked is None or "?" in reply:
        return None
    title = _picked(reply, name, re.findall(r"“([^”]+)”", asked.group("names")))
    before = str(last.get("question") or "")
    at = before.lower().find(asked.group("about").lower())
    if title is None or at < 0:
        return None
    return before[:at] + title.rstrip("…") + before[at + len(asked.group("about")):]
