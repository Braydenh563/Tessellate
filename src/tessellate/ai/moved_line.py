"""What is left of a line once the thing in it that moved or was called off is taken out.

"Vet on 29 December and bins on 29 December": moving the vet leaves the bins."""

from __future__ import annotations

import re

from tessellate.ai import study

_JOINTS = re.compile(r"(:\s+|;\s+|,?\s+(?:and then|and|then)\s+|,\s+|\s+[+&]\s+)", re.I)
_WHEN = frozenset(study.content_stems(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december "
    "today tomorrow tonight morning afternoon evening noon"
))


_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:of )?(jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)", re.I)


def _dated(parts: list[str]) -> set[tuple[str, str]]:
    return {(day, month[:3].lower()) for part in parts for day, month in _DATE.findall(part)}


def _things(text: str) -> set[str]:
    return {w for w in study.content_stems(text) if w not in _WHEN and not w[0].isdigit()}


def _about_it(part: str, about: frozenset[str]) -> bool:
    things = _things(part)
    return bool(things and about) and (about <= things or things <= about)


def _without(text: str, about: frozenset[str], whole: bool) -> str | None:
    pieces = _JOINTS.split(text)
    parts, joints = pieces[::2], pieces[1::2]
    hit = {n for n, part in enumerate(parts) if _about_it(part, about)}
    lost = _dated([parts[n] for n in hit])
    #: "31 December, back 4 January": what names only another day is not this day's to keep.
    others = [n for n, part in enumerate(parts) if n not in hit and _things(part) and not (lost and _dated([part]) and not _dated([part]) & lost)]
    if not hit:
        #: A list cuts a line at "and", so a part of it that does not name what moved is another thing's.
        return None if whole and len(others) <= 1 else text
    if not others:
        return None
    return _rejoined(parts, joints, hit)


def _rejoined(parts: list[str], joints: list[str], hit: set[int]) -> str | None:
    """The parts not `hit`, each with the joint that was before it; a colon stays where it opened the line."""
    out, joint = "", ""
    for n, part in enumerate(parts):
        after = joints[n] if n < len(joints) else ""
        if n in hit:
            joint = joint if joint.startswith(":") else after
            continue
        out += (joint if out else "") + part
        joint = after
    return out.strip(" ,;:.") or None


def still(line: str, gone: list[tuple[str, frozenset[str]]]) -> str | None:
    """`line` without what `gone` (`(the sentence, what it was about)` of each change) took from it; None when that
    was all of it. A line that is not the sentence a change was read from is left alone."""
    for said, about in gone:
        ours, theirs = _things(line), _things(said)
        if not (ours and theirs and (theirs <= ours or ours <= theirs)):
            continue
        left = _without(line, about, theirs <= ours)
        if left is None:
            return None
        line = left
    return line


class Gone(list):
    """What left one note's day: `(sentence, about)` of each change."""

    def still(self, line: str) -> str | None:
        return still(line, self)

    def takes(self, whole: str) -> bool:
        """Whether a note that is one thing on that day (a meeting's) is what left."""
        named = _things(whole)
        return any(about <= named for _, about in self)
