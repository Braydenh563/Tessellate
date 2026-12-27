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


def _things(text: str) -> set[str]:
    return {w for w in study.content_stems(text) if w not in _WHEN and not w[0].isdigit()}


def _about_it(part: str, about: frozenset[str]) -> bool:
    things = _things(part)
    return bool(things and about) and (about <= things or things <= about)


def _without(text: str, about: frozenset[str], whole: bool) -> str | None:
    pieces = _JOINTS.split(text)
    parts, joints = pieces[::2], pieces[1::2]
    hit = {n for n, part in enumerate(parts) if _about_it(part, about)}
    others = [n for n, part in enumerate(parts) if n not in hit and _things(part)]
    if not hit:
        #: A list cuts a line at "and", so a part of it that does not name what moved is another thing's.
        return None if whole and len(others) <= 1 else text
    if not others:
        return None
    out = ""
    joint = ""
    for n, part in enumerate(parts):
        if n in hit:
            #: "29 December: vet, then cake" keeps the colon and loses the ", then ".
            continue
        out += (joint if out else "") + part
        joint = joints[n] if n < len(joints) else ""
        if n + 1 in hit and not joint.startswith(":"):
            joint = joints[n + 1] if n + 1 < len(joints) else ""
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
