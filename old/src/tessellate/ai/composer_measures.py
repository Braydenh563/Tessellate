"""One amount out of a list of amounts, with no model (L-general-4736): "how much flour do I need for the pizza?"
over "Pizza dough: 500 g flour, 325 g water, 10 g salt" is "500 g of flour", never the whole line. Read only from a
note that lists two amounts or more, and only when the question names one thing on the list; a question that names
a dish the note does not hold, or a number of people to scale to, goes on to the other readers.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, composer_study, realise, study
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_NUMBER = r"(?:\d[\d.,/]*(?:\s?[-–]\s?\d[\d.,/]*)?\s?[½¼¾⅓⅔]?|[½¼¾⅓⅔]|half an?|an?)"
_UNIT = (
    r"(?:kilograms?|kilos?|kgs?|grams?|milligrams?|mg|g|millilit(?:er|re)s?|mls?|lit(?:er|re)s?|cl|l|ounces?|oz|pounds?|lbs?|pints?|quarts?|"
    r"tablespoons?|tbsps?|teaspoons?|tsps?|cups?|cans?|tins?|packets?|packs?|bags?|bottles?|jars?|boxes|box|slices?|cloves?|pinch(?:es)?|"
    r"handfuls?|sticks?|bunch(?:es)?|sheets?|rolls?|met(?:er|re)s?|cm|mm|m)"
)
_LABEL = r"(?P<label>[^\W\d_][^\d:;,(]{1,40}?)"
_TAIL = r"\s*(?:\([^)\n]{0,60}\))?\s*\.?$"
#: "500 g flour", "2 cans of tomatoes", "3 eggs"; and "flour 500 g", "flour: 500 g". One with its amount last needs a unit:
#: "Rent 650" is a price, which `composer_amounts` reads.
_FIRST = lazy_compile(rf"^(?P<n>{_NUMBER})\s*(?P<unit>{_UNIT})\b\.?\s+(?:of\s+)?{_LABEL}{_TAIL}", re.I)
_COUNT = lazy_compile(rf"^(?P<n>\d+){'(?P<unit>)'}\s+{_LABEL}{_TAIL}", re.I)
_LAST = lazy_compile(rf"^{_LABEL}\s*[:=-]?\s+(?P<n>{_NUMBER})\s*(?P<unit>{_UNIT})\b{_TAIL}", re.I)
_SPLIT = lazy_compile(r"[;,]\s+|\s+and\s+(?=\d)")

_ASKED = lazy_compile(
    r"^(?:(?:so|and|ok|okay)[, ]+)?how (?:much|many) (?:of (?:the )?)?(?!(?:can|could|do|does|did|should|will|would|must|have|has|am|is|are|was|were)\b)(?P<thing>[^\W\d_][^\d?]{1,40}?)"
    r"(?:\s+(?:do|does|did|should|will|would|can|must)\s+(?:i|we|you|it|the|my|our|that|this)\b(?P<a>[^?]*)|\s+(?:goes|go|is|are|was|were)\b(?P<b>[^?]*)"
    r"|\s+(?:for|in|to)\b(?P<c>[^?]*))?\W*$", re.I)
#: Words of the asking, not of the dish: "do I need to use", "goes into the recipe".
_ASKING = frozenset(study.content_stems("need needed use used put add added take takes require required buy make making go goes into recipe there left ingredients list note notes have get want"))


def _parts(line: str) -> list[str]:
    """A line's items, without its list mark or the name before its first colon ("Pizza dough: 500 g flour, ...")."""
    text = composer_frame.plain_marks(composer_frame._LINE_MARK.sub("", line.strip(), count=1))  # noqa: SLF001
    head, colon, rest = text.partition(":")
    if colon and not _LAST.match(text) and rest.strip():
        text = rest
    return [part.strip() for part in _SPLIT.split(text.strip()) if part.strip()]


def amounts(content: str) -> list[tuple[str, str]]:
    """`(label, amount)` of each thing the note lists an amount of; empty for a note that lists fewer than two."""
    found = [(m.group("label").strip(), " ".join(f"{m.group('n').strip()} {m.group('unit')}".split()))
             for line in content.splitlines() for part in _parts(line)
             if (m := _FIRST.match(part) or _COUNT.match(part) or _LAST.match(part))]
    return found if len(found) >= 2 else []


def _of(content: str, thing: set[str]) -> tuple[str, str] | None:
    """The one line about `thing`: its own name, else the one name that holds it ("flour" for "plain flour")."""
    listed = [(set(study.content_stems(label)), label, amount) for label, amount in amounts(content)]
    hits = [row for row in listed if row[0] == thing] or [row for row in listed if thing <= row[0]]
    return hits[0][1:] if len(hits) == 1 else None


def _said(label: str, amount: str) -> str:
    return f"**{amount}** of {label[:1].lower() + label[1:]}" if " " in amount else f"**{amount}** {label}"


def _rows(notes: list[dict], thing: set[str], place: set[str]) -> list[tuple[dict, tuple[str, str]]]:
    """Each note that lists one amount of `thing` and holds every word of the dish asked about."""
    rows = []
    for note in notes:
        content = str(note.get("content") or "")
        if (hit := _of(content, thing)) and place <= set(study.content_stems(content)):
            rows.append((note, hit))
    return rows


def answer(ctx: Ctx) -> Reply | None:
    asked = _ASKED.match(" ".join((ctx.question or "").split()))
    if not asked:
        return None
    rest = asked.group("a") or asked.group("b") or asked.group("c") or ""
    thing = set(study.content_stems(asked.group("thing")))
    if not thing or re.search(r"\d", rest):
        return None
    rows = _rows(ctx.notes, thing, set(study.content_stems(rest)) - _ASKING - thing)
    if not rows:
        return None
    if len(rows) == 1:
        note, hit = rows[0]
        return Reply(f"{_said(*hit)}, from {composer_study._link(note)}.")  # noqa: SLF001
    shown = [f"{_said(*hit)}, in {composer_study._link(note)}" for note, hit in rows]  # noqa: SLF001
    return Reply("\n".join([f"{realise.count_noun(len(rows), 'note')} say{'s' if len(rows) == 1 else ''} how much:".capitalize(), "", *realise.capped([f"- {row}" for row in shown], 8)]))
