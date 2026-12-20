"""A comparison read once and judged on the figures the notes give (L-chat-980).

"Is Netflix more than Spotify" was answered with the subscriptions note and no verdict, "what is my
cheapest subscription" led with the dearest, and "which was my faster run" with the slower: each reader
quoted the sentence that matched best and left the comparing to the reader. Here the question is read into
a comparison (the direction, the kind of figure it is about, and either the two things or the class of
thing), the notes' sentences are read for that figure (a price, or a time taken), and the answer leads
with the one that wins:

- "is X more, less, cheaper, faster than Y": yes or no, with both figures;
- "which / what is my cheapest, most expensive, fastest... N", "which was my faster run": the sentence
  with the lowest or highest figure among those of the notes about N.

None when either side has no figure, the figures are of two kinds, or two tie, so the turn goes on to the
readers as before. Dates ("which is sooner") stay with the composer's date readers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, realise

_LEAD = r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*"
_LOW = {"cheaper": "money", "cheapest": "money", "less": "", "least": "", "lower": "", "lowest": "",
        "faster": "time", "fastest": "time", "quicker": "time", "quickest": "time"}
_HIGH = {"dearer": "money", "dearest": "money", "pricier": "money", "priciest": "money", "more expensive": "money",
         "most expensive": "money", "more": "", "most": "", "higher": "", "highest": "", "slower": "time", "slowest": "time"}
_DIRS = "|".join(sorted(map(re.escape, {**_LOW, **_HIGH}), key=len, reverse=True))
_THAN = re.compile(rf"{_LEAD}(?:is|was|are|were|does|did)\s+(?P<one>.+?)\s+(?:cost\s+|costs\s+)?(?P<dir>{_DIRS})\s+than\s+(?P<two>.+?)[?.!\s]*$", re.I)
_MOST = re.compile(rf"{_LEAD}(?:which|what)(?:'s|\s+is|\s+was|\s+are|\s+were)\s+(?:my|our|the)\s+(?P<dir>{_DIRS})\s+(?P<of>[a-z][a-z ]*?)[?.!\s]*$", re.I)

_TAKEN = re.compile(r"\b(?:in|took|takes|taking)\s+$", re.I)
#: A goal, target or budget is the mark the things are measured against, never one of them.
_MARK = re.compile(r"\b(?:goal|target|aim|budget|limit)\b", re.I)


@dataclass(frozen=True)
class Compare:
    """A comparison: low or high wins, the figure's kind ("money", "time", "" for either), and its sides."""

    low: bool
    kind: str
    sides: tuple[str, ...]  # the two things of "is X more than Y"; empty for a class
    of: str = ""  # the class of "my cheapest subscription"


def read(question: str) -> Compare | None:
    said = " ".join((question or "").split())
    if found := _THAN.match(said):
        sides = (found["one"], found["two"])
    elif found := _MOST.match(said):
        sides = ()
        if " or " in found["of"]:
            return None
    else:
        return None
    word = found["dir"].lower()
    low = word in _LOW
    return Compare(low, (_LOW if low else _HIGH)[word], sides, "" if sides else found["of"])


def _price(sentence: str, spans: list, at: int) -> tuple[str, float, str] | None:
    """("money <period>", value, written) when the span at `at` is a price ("17 a month", "costs 14,500")."""
    span = spans[at]
    if not (span.kind == "money" or (span.kind == "number" and ask_focus._COST_BEFORE.search(sentence[: span.start]))):  # noqa: SLF001
        return None
    #: A price is compared only with a price over the same period: 320 a week is not less than 45 a month.
    per = next((s for s in spans[at + 1: at + 2] if s.kind == "duration" and 0 <= s.start - span.end <= 5), None)
    period = ask_focus._named(per.value) if per and isinstance(per.value, timedelta) else ""  # noqa: SLF001
    return f"money {period}", float(span.value[0] if isinstance(span.value, tuple) else span.value), span.text


def _taken(sentence: str, span) -> tuple[str, float, str] | None:  # noqa: ANN001
    """("time", seconds, written) for a time taken: "in 27 minutes", never "a month" or "for 55 minutes"."""
    if span.kind == "duration" and isinstance(span.value, timedelta) and _TAKEN.search(sentence[: span.start]):
        return "time", span.value.total_seconds(), span.text
    return None


def _figure(sentence: str, kind: str, now: datetime) -> tuple[str, float, str] | None:
    """(kind, value, the words as written) of the sentence's price or time taken; None when it has neither."""
    spans = sorted(ask_focus._spans(sentence, now), key=lambda s: s.start)  # noqa: SLF001
    for at, span in enumerate(spans):
        found = (_price(sentence, spans, at) if kind in ("", "money") else None) or (_taken(sentence, span) if kind in ("", "time") else None)
        if found:
            return found
    return None


def _rows(session: Session, compare: Compare, now: datetime, words: ask_claim.Words, about: tuple[str, ...]) -> list[tuple]:
    """(kind, value, written, sentence, note id, content) of each sentence holding `about` and a figure;
    a note's title counts for each of its sentences ("Ran 5 km in 26 minutes" under "Running")."""
    out = []
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        for sentence in sentences:
            said = set(words(sentence))
            if _MARK.search(sentence) or not all(ask_claim.same(w, said | set(title)) for w in about):
                continue
            if figure := _figure(sentence, compare.kind, now):
                out.append((*figure, sentence, note_id, content))
    return out


def _up(text: str) -> str:
    """The first letter raised, unless the word is written in its own case ("iCloud", "eBay")."""
    return text if re.match(r"[a-z]+[A-Z]", text) else text[:1].upper() + text[1:]


def _quoted(*rows: tuple) -> str:
    """The sentences quoted, then the note they are from; a second note is cited after its own sentence."""
    said = [f"“{_up(realise.shift_person(r[3]).rstrip('.'))}”" for r in rows]
    notes = list(dict.fromkeys((r[4], r[5]) for r in rows))
    if len(notes) == 1:
        return f"{'; '.join(said)}, {ask_focus._cited(*notes[0])}"  # noqa: SLF001
    return "; ".join(f"{q}, {ask_focus._cited(r[4], r[5])}" for q, r in zip(said, rows))  # noqa: SLF001


def _one(session: Session, compare: Compare, now: datetime, words: ask_claim.Words, side: str) -> tuple | None:
    """The one sentence that gives `side` its figure: it names the side itself, and no other sentence does as well."""
    about = tuple(words(side))
    rows = _rows(session, compare, now, words, about) if about else []
    own = [r for r in rows if all(ask_claim.same(w, set(words(r[3]))) for w in about)] or rows
    return own[0] if len({r[1] for r in own}) == 1 else None


def _than(session: Session, compare: Compare, now: datetime, words: ask_claim.Words) -> str | None:
    one, two = (_one(session, compare, now, words, side) for side in compare.sides)
    if not one or not two or one[0] != two[0] or one[1] == two[1] or one[3] == two[3]:
        return None
    verdict = (one[1] < two[1]) == compare.low
    return f"{'Yes' if verdict else 'No'}, {one[2]} against {two[2]}: {_quoted(one, two)}."


def _most(session: Session, compare: Compare, now: datetime, words: ask_claim.Words) -> str | None:
    rows = _rows(session, compare, now, words, tuple(words(compare.of)))
    kinds = {r[0] for r in rows}
    if len(rows) < 2 or len(kinds) != 1:
        return None
    ranked = sorted(rows, key=lambda r: r[1], reverse=not compare.low)
    if ranked[0][1] == ranked[1][1]:
        return None
    best = ranked[0]
    name = ask_focus._thing(best[3])  # noqa: SLF001
    lead = f"{_up(name)}, at {best[2]}" if name else _up(best[2])
    return f"{lead}: {_quoted(best)}, against {ranked[1][2]} for the next."


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:
    """(the answer, the note it quotes, what was compared) when the notes' figures settle the comparison."""
    compare = read(question)
    if compare is None:
        return None
    text = _than(session, compare, now, words) if compare.sides else _most(session, compare, now, words)
    if not text:
        return None
    note = ask_focus._LINKED.search(text)  # noqa: SLF001
    return text, int(note.group(1)), " ".join(compare.sides) or compare.of
