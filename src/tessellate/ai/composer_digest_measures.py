"""The measures a digest reads out of notes: a figure beside the word it is of, its change, and the one that went quiet
(moved from `composer_digest_lines.py` for its line cap)."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer
from tessellate.ai.composer_digest_sentences import PHRASES, _day, _spans
from tessellate.core.calendar_words import MONTHS
from tessellate.core.lazyre import lazy_compile

#: The word a measure is of: "squats" in "squats up to 90 kg".
_MEASURE_OF = lazy_compile(r"\b([a-z]+)(?: up to| down to| at)? $", re.I)
_FIGURE = lazy_compile(r"(\d+(?:\.\d+)?)\s?(\S+)")



def _measures(text: str) -> list[tuple[str, float, str, str]]:
    """(what, value, figure, unit) for each measure in `text`: a weight, a
    distance or a time the recogniser reads ("squats up to 90 kg", "ran 5
    km", "30 min"), or a count of reps, beside the word it is of."""
    out = []
    for found in _spans(text, None):
        figure = None
        if found.kind == "duration" or (found.kind == "quantity" and found.value[2] != "ratio"):
            figure = _FIGURE.match(found.text)
        elif found.kind == "number" and text[found.end:found.end + 5].lower() == " reps":
            figure = _FIGURE.match(text[found.start:found.end + 5])
        of = _MEASURE_OF.search(text[:found.start]) if figure else None
        if of:
            out.append((of.group(1).lower(), float(figure.group(1)), figure.group(1), figure.group(2)))
    return out


def _progress(members: list[composer.NoteView], today: date) -> str:
    """"Going up: your squats went from 80 kg to 90 kg": a measure the first
    and the last note both give, said as the change."""
    dated = [v for v in members if v.written]
    if len(dated) < 2:
        return ""
    first, last = dated[0], dated[-1]

    def measures(view: composer.NoteView) -> dict[str, tuple[float, str, str]]:
        found = {}
        for s in view.sentences:
            for word, value, figure, unit in _measures(s.text):
                found.setdefault(word, (value, figure, unit))
        return found

    a, b = measures(first), measures(last)
    for word, (va, ta, unit) in a.items():
        if word in b and b[word][0] != va:
            vb, tb, _ = b[word]
            way = "Going up" if vb > va else "Going down"
            return (f"{way}: your {word} went from {ta} {unit} to {tb} {unit}, "
                    f"{_day(first.written, today)} to {_day(last.written, today)}.")
    return ""


def _gone_quiet(members: list[composer.NoteView]) -> str:
    """"Nothing on bench since September": a measure an earlier note gives
    that the latest one does not (B4, how fresh)."""
    dated = [v for v in members if v.written]
    if len(dated) < 2:
        return ""
    said_last = {m[0] for s in dated[-1].sentences for m in _measures(s.text)}
    for v in reversed(dated[:-1]):
        for s in v.sentences:
            for word, *_rest in _measures(s.text):
                if word not in said_last:
                    return PHRASES["gone_quiet"].format(word=word, month=MONTHS[v.written.month - 1])
    return ""
