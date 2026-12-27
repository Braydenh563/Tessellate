"""Whether words are asserted, or only denied, quoted, wished, supposed or made to depend on something.

One reader for the dates taken back, the plans called off and the things got back: each of them hides or closes
something, so words that do not plainly say so must leave it as it was."""

from __future__ import annotations

import re

#: A clause ends at these; a denial or a "might" belongs to its own clause.
_BREAK = re.compile(r"[,;:()]|\s[-\u2013\u2014]\s|\b(?:but|so|because|since|though|although|and)\b", re.I)
_FILLER = r"(?:\s+(?:been|be|being|yet|actually|going|gonna|to|get|getting|got|ever|definitely|now|on|back|due|being))*"
_NOT = re.compile(rf"(?:\b(?:not|never|cannot|no)\b|n't\b){_FILLER}\s*$", re.I)
_NOBODY = re.compile(r"^\W*(?:no|none|nothing|nobody)\b(?! longer)", re.I)
_UNSURE = re.compile(
    r"\b(?:might|maybe|perhaps|could|would|should|hopefully|possibly|probably|likely|apparently|supposedly|seems?|can|may (?:be|have|not|get|well|end)"
    r"|i (?:think|reckon|guess|bet|suspect)|think(?:ing)? (?:of|about)|consider(?:ing)?|wish(?:es|ed)?|want(?:s|ed)?|'d (?:like|love)|hop(?:e|es|ed|ing)"
    r"|ask(?:s|ed|ing)?|suggest\w*|propos\w*|request\w*|worried|afraid|tempted|need(?:s|ed)? to|let's|don't let|do not let|please (?:don't|do not)"
    #: A rule, a habit or another time says nothing of this one.
    r"|often|sometimes|usually|always|whenever|every time|used to|last (?:year|week|month|term|time|season|summer|winter|spring|autumn)|\d+ (?:weeks|months|years) ago"
    r"|(?:cancell?ed|off|moved) (?:\w+ )?when)\b|(?<![\d] )\bmay\b(?= (?:not|be|get|have)\b)",
    re.I)
#: Said anywhere in the sentence these undo all of it.
_DEPENDS = re.compile(r"\?\s*$|\b(?:if|why|how|find out|see if|whether|unless|in case|provided|as long as|not true|false alarm|as a joke|rumou?r|it (?:is|was)(?: not|n't))\b", re.I)


def _quoted(sentence: str, at: int) -> bool:
    before = sentence[:at]
    return before.count('"') % 2 == 1 or before.count("\u201c") > before.count("\u201d")


def asserted(sentence: str, at: int = 0, *, any_denial: bool = False) -> bool:
    """Whether what `sentence` says from `at` on is said as so. `any_denial`: a "not" anywhere earlier in the clause
    counts ("has not brought it back"), where one must otherwise stand right before the words."""
    if _DEPENDS.search(sentence) or _quoted(sentence, at):
        return False
    start = max((m.end() for m in _BREAK.finditer(sentence, 0, at)), default=0)
    end = next((m.start() for m in _BREAK.finditer(sentence, at + 1)), len(sentence))
    before = sentence[start:at]
    if _UNSURE.search(sentence[start:end]) or _NOBODY.search(sentence[start:end]):
        return False
    return not (re.search(r"\b(?:not|never|cannot)\b|n't\b", before, re.I) if any_denial else _NOT.search(before))


def doubted(sentence: str, at: int = 0) -> bool:
    """Whether the words at `at` are neither said as so nor denied: wondered, wished, a rule, another time."""
    start = max((m.end() for m in _BREAK.finditer(sentence, 0, at)), default=0)
    return not asserted(sentence, at) and not _NOT.search(sentence[start:at]) and not _NOBODY.search(sentence[start:])
