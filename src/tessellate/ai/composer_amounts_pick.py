"""Which labelled figure wins, said as a yes or no or as the one picked (L-chat-980):
"is netflix more than spotify" and "what is my cheapest subscription", read from the lines of one note."""

from __future__ import annotations

import re

from tessellate.ai import composer_amounts, composer_frame, composer_study, study
from tessellate.ai.composer_study_base import Ctx, Reply

_HIGH = ("more expensive", "dearer", "pricier", "more", "higher", "bigger", "larger")
_IS_MORE = re.compile(rf"^is (?:the |my )?(?P<a>[a-z][a-z '&/-]{{0,30}}?) (?P<cmp>cheaper|less expensive|less|lower|smaller|{'|'.join(_HIGH)}) than (?:the |my )?(?P<b>[a-z][a-z '&/-]{{0,30}}?)\W*$", re.I)
_BEST = re.compile(r"^(?:what|which)(?:'s| is| was)? (?:my|the) (?P<w>cheapest|most expensive|dearest|priciest|biggest|largest|smallest|lowest|highest) (?P<noun>[a-z][a-z ]{2,30}?)\W*$", re.I)
_LOW = frozenset({"cheapest", "smallest", "lowest"})
_SAID = re.compile(r"(?:^|(?<=\.\s))([A-Za-z][\w' &-]{0,30}?) (?:is|are|costs?) [$£€]?(\d[\d,]*(?:\.\d+)?)\b", re.M)


def _rows(note: dict) -> list[tuple[str, float]]:
    """The note's figures: its "Label number" lines, else its "Netflix is 17 a month" sentences."""
    body = "\n".join(str(note.get("content") or "").splitlines()[1:])
    return composer_amounts.lines(note, True) or [(m.group(1).strip(), float(m.group(2).replace(",", ""))) for m in _SAID.finditer(body)]


def _labelled(ctx: Ctx, words: str) -> list[tuple[dict, str, float]]:
    wanted = set(study.content_stems(words))
    return [(n, label, value) for n in ctx.notes for label, value in _rows(n) if wanted and set(study.content_stems(label)) == wanted]


def _yes_no(ctx: Ctx, found: re.Match) -> Reply | None:
    first, second = _labelled(ctx, found.group("a")), _labelled(ctx, found.group("b"))
    both = next(((x, y) for x in first for y in second if x[0] is y[0] and x[1] != y[1]), None)
    if not both:
        return None
    (note, a_label, a_value), (_n, b_label, b_value) = both
    high = found.group("cmp").lower() in _HIGH
    said = "Yes" if a_value != b_value and (a_value > b_value) == high else "No"
    amount = composer_amounts._said_in(note)  # noqa: SLF001
    return Reply(f"{said}: {a_label} is {amount(a_value)} and {b_label} is {amount(b_value)}, from {composer_study._link(note)}.")  # noqa: SLF001


def _best(ctx: Ctx, found: re.Match) -> Reply | None:
    wanted = set(study.content_stems(found.group("noun")))
    titled = [n for n in ctx.notes if wanted and wanted <= set(study.content_stems(composer_frame.note_title(n)))]
    #: Several notes named for the noun ("Lisbon trip", "Tokyo trip") make "cheapest trip" a question about the notes, not one note's lines.
    notes = titled if len(titled) == 1 and len(_rows(titled[0])) >= 2 else []
    rows = _rows(notes[0]) if notes else []
    if len(rows) < 2:
        return None
    word = found.group("w").lower()
    label, value = (min if word in _LOW else max)(rows, key=lambda r: r[1])
    noun = found.group("noun").strip()
    return Reply(f"Your {word} {noun} is {label}, {composer_amounts._said_in(notes[0])(value)}, from {composer_study._link(notes[0])}.")  # noqa: SLF001


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.question or "").split())
    if found := _IS_MORE.match(text):
        return _yes_no(ctx, found)
    found = _BEST.match(text)
    return _best(ctx, found) if found else None
