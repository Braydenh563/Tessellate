"""Where a sentence ends: the one rule every reader of a note's prose splits on.

"GP: Dr. Imani Hughes" is one sentence. Split at every stop followed by a space, a note's answer stopped before
the name ("GP: Dr."), and about forty readers each held a copy of that split (audit 1222). They now build
their pattern from `SENTENCE_END`, a drop-in for `(?<=[.!?])`, or put `NOT_ABBREVIATED` right after a stop they
capture themselves (`tests/test_sentence_end.py` lints the old form out).

Every assertion is a fixed-width lookbehind tried only just after a stop, so nothing here backtracks.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: A title or a joining abbreviation, with its words always after it. Written as a title is ("Dr", "St"), so
#: "50 ms." and "the first st." still end their sentence.
_ALWAYS = (
    "Dr dr DR Mr mr Mrs mrs Ms Prof prof Rev Gen Sgt Capt Lt Col Hon St st Mt Ft vs Vs cf Cf approx Approx "
    "e.g E.g eg i.e I.e ie Messrs"
).split()
#: An abbreviation only when a number follows: "no. 4", "p. 12", "Jan. 5"; "He said no. Then" ends.
_BEFORE_NUMBER = (
    "no No nos Nos p pp vol Vol ch Ch fig Fig figs pt Pt art ext Ext tel Tel est Est ca c max "
    "Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec Mon Tue Tues Wed Thu Thur Thurs Fri"
).split()
#: Ends a sentence as often as not: only a small letter or a mark after it says it goes on ("5 p.m. on Friday").
_BEFORE_SMALL = "a.m p.m A.M P.M etc Inc inc Ltd ltd Co co Corp Jr Sr dept Dept".split()
#: "Plan B. We go": the letter names the thing, it is no one's initial.
_LETTERED = (
    "plan option room vitamin grade class block type group section part gate hepatitis platform terminal unit flat "
    "level team side version question appendix exhibit building hall route line zone wing table row seat bay"
).split()


def _after(words: list[str]) -> str:
    """Just after one of `words` and its stop, as alternated fixed-width lookbehinds."""
    return "(?:" + "|".join(rf"(?<=\b{re.escape(w)}\.)" for w in words) + ")"


_INITIAL = r"(?<=\b[A-HJ-Z]\.)(?<!['’][A-Z]\.)(?<!\d [A-Z]\.)" + "".join(rf"(?<!\b(?i:{w}) [A-Z]\.)" for w in _LETTERED)

#: True just after a stop that is no abbreviation's ("Dr.", "no. 4", "J. Smith").
NOT_ABBREVIATED = (
    rf"(?!(?<=\.)(?:{_after(_ALWAYS)}|{_after(_BEFORE_NUMBER)}(?=\s*\d)|{_after(_BEFORE_SMALL)}(?=\s*(?-i:[a-z(,]))|{_INITIAL}))"
)
#: Just after a stop that ends a sentence: `(?<=[.!?])` without the abbreviations.
SENTENCE_END = r"(?<=[.!?])" + NOT_ABBREVIATED

SENTENCE_GAP = lazy_compile(SENTENCE_END + r"\s+|\n+")
_END = lazy_compile(SENTENCE_END)


def sentences(text: str) -> list[str]:
    """The sentences of `text`, a line break ending one too; blanks dropped."""
    return [s.strip() for s in SENTENCE_GAP.split(text or "") if s.strip()]


def ends_at(text: str, at: int) -> bool:
    """Whether a sentence of `text` ends just before `at`."""
    return _END.match(text, at) is not None
#: What a line opens with before its words: a quote, a heading, a bullet or a number, a tick box (`box`: what is in it).
LINE_MARK = re.compile(r"^\s*(?:>\s*)*(?:#{1,6}\s+|(?:[-*+]|\d{1,3}[.)])\s+(?:\[(?P<box>.)\]\s*)?)?")
