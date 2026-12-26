"""When each sentence of a note was written, which is not always when the note was.

"By Friday" and "takes two weeks" run from the day the words were put down. A sentence added to an old note was put
down at that edit: the note's own history (`repo/promises.py`, `versions`) says which version first holds it. A diary
kept in one note says the day itself, over an entry ("## 4 March") or in front of one ("4 March: ..."), and that wins.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from tessellate.ai import recognise_windows as windows
from tessellate.core.sentence_end import SENTENCE_END

#: `(the text, when it stopped being the text)`, oldest first; what the note says now is not one of them.
Version = tuple[str, datetime]

_SPACES = re.compile(r"\s+")
_MARKUP = re.compile(r"\*\*|__|`|\[\[|\]\]|[*_]")
_PIECES = re.compile(r"\n|" + SENTENCE_END + r"\s+|(?<=;)\s+")
_DIGITS = re.compile(r"\d+")
#: A sentence this like an older one is that one with its spelling mended.
_SAME = 0.88
#: A date with a number in it, alone on its line or in front of a colon or dash. "Friday:" could be the one to come.
_STAMP = re.compile(r"^\s*#{0,6}\s*(?:[-*+]\s+)?[*_]{0,2}(?P<day>[A-Za-z]{0,9},?\s?\d[\w ,/-]{2,22}?)[*_]{0,2}\s*(?P<then>$|:[*_]{0,2}\s|\s[-–]\s)")
#: A date with no year this far ahead is the one that has been.
_AHEAD = timedelta(days=180)


def _plain(text: str) -> str:
    return _SPACES.sub(" ", _MARKUP.sub("", text)).strip().casefold()


def _holds(text: str, said: str) -> bool:
    if said in text:
        return True
    figures = _DIGITS.findall(said)
    match = SequenceMatcher(b=said, autojunk=False)
    for piece in _PIECES.split(text):
        #: Another number is another guess, however alike the rest.
        if abs(len(piece) - len(said)) * 4 > len(said) or _DIGITS.findall(piece) != figures:
            continue
        match.set_seq1(piece)
        if match.real_quick_ratio() >= _SAME and match.ratio() >= _SAME:
            return True
    return False


class Dated:
    """The dates of one note's sentences, read top to bottom: `line` before each line, then `of` for its sentences."""

    def __init__(self, written: datetime, versions: Sequence[Version] = ()) -> None:
        self.written = written
        self._starts = [written, *(until for _text, until in versions)]
        self._texts = ["\n".join(map(_plain, text.split("\n"))) for text, _until in versions]
        self._under: str | None = None  # the date heading the lines below stand under
        self._here: str | None = None  # the date in front of this one

    def line(self, raw: str) -> None:
        stamp = _STAMP.match(raw)
        self._here = stamp.group("day") if stamp and stamp.group("then") else None
        if stamp and not stamp.group("then"):
            self._under = stamp.group("day")
        elif raw.startswith("#"):
            self._under = None

    def of(self, said: str) -> datetime:
        at = self._edit(said) if self._texts else self.written
        for day in (self._here, self._under):
            if day and (own := _said_day(day, at)):
                return own
        return at

    def _edit(self, said: str) -> datetime:
        said = _plain(said)
        return next((start for start, text in zip(self._starts, self._texts, strict=False) if _holds(text, said)), self._starts[-1])


def _said_day(day: str, at: datetime) -> datetime | None:
    """The day a date heading means to somebody writing at `at`, when it has come."""
    ahead = windows.span(day, at.date(), "future")
    if ahead is None or ahead[0] != ahead[1]:
        return None
    if timedelta(0) < ahead[0] - at.date() <= _AHEAD:
        return None
    past = windows.span(day, at.date(), "past") if ahead[0] > at.date() else ahead
    if past is None or past[0] != past[1] or past[0] > at.date():
        return None
    return at if past[0] == at.date() else at.replace(year=past[0].year, month=past[0].month, day=past[0].day)
