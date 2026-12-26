"""Two days the notes hold, set against each other: which comes first, and how far apart (L-chat-8401).

"Is my MOT due before mum's birthday" over "MOT runs out on 14 March" and "Mum: birthday 19 February" went to a 1.5B
model as two notes, and it answered yes, "14 March is earlier than 19 February" (real inference, 2026-12-26). The order of
two days is the app's to work out, model or none, as a price against a budget is (`composer_limits`)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from tessellate.ai.composer_study import Ctx, Reply, _link
from tessellate.ai.realise import numbered
from tessellate.core.lazyre import lazy_compile

_SOONER = ("before", "earlier than", "sooner than", "ahead of")
#: Word by word, so a run of blanks cannot be split every way (CodeQL).
_NAMED = r"[\w'-]+(?:\s[\w'-]+){0,7}"
_FORMS = tuple((kind, lazy_compile(form, re.I)) for kind, form in (
    ("order", rf"^(?:is|are|was|were|does|do|did|will)\s+(?P<a>{_NAMED}?)\s+(?P<rel>before|after|earlier than|later than|sooner than|ahead of)\s+(?P<b>{_NAMED})$"),
    ("first", rf"^(?:which|what)(?: one)?(?:'s| is| was| comes| came| falls| happens) (?:the )?(?:first|next|sooner|soonest|earlier|earliest|later|latest|last)[,:]? (?P<a>{_NAMED}?) or (?P<b>{_NAMED})$"),
    ("first", rf"^(?P<a>{_NAMED}?) or (?P<b>{_NAMED}?),? (?:which|what)(?: one)?(?:'s| is| was| comes| came| falls| happens) (?:the )?(?:first|next|sooner|soonest|earlier|earliest|later|latest|last)$"),
    ("apart", rf"^how (?:many (?:days|weeks)|long|far apart)(?: are| is)?(?: there| it)? (?:between|from) (?P<a>{_NAMED}?) (?:and|to|until|till) (?P<b>{_NAMED})$"),
))
#: What is said of the thing, never its name: "my MOT due", "the lease run out".
_SAID_OF_IT = lazy_compile(r"\s(?:due|over|done|up|on|expir\w+|end\w*|start\w*|begin\w*|finish\w*|happen\w*|come|fall\w*|renew\w*|run(?:ning)? out|be)$", re.I)
_OWNED = lazy_compile(r"^(?:the|my|our)\s+", re.I)


@dataclass(frozen=True)
class Ask:
    kind: str
    first: str
    second: str
    #: "after" for "is the trip after the dentist".
    before: bool = True


def _subject(said: str) -> str:
    return _SAID_OF_IT.sub("", _OWNED.sub("", said.strip()))


def read(question: str) -> Ask | None:
    """The two things whose days are asked against each other, or None."""
    text = " ".join((question or "").replace("\u2019", "'").split()).rstrip("?.! ")
    for kind, form in _FORMS:
        if found := form.match(text):
            rel = (found.groupdict().get("rel") or "before").lower()
            return Ask(kind, _subject(found["a"]), _subject(found["b"]), rel in _SOONER)
    return None


def _called(subject: str, sentence: str) -> str:
    """The thing as a sentence names it, in the note's own capitals: "the MOT", "mum's birthday"."""
    for word in set(re.findall(r"\b[A-Z][\w-]*[A-Z]\b", sentence)):
        subject = re.sub(rf"\b{re.escape(word)}\b", word, subject, flags=re.I)
    return subject if re.match(r"[\w-]+'s\b", subject) or (subject[:1].isupper() and not subject.split()[0].isupper()) else f"the {subject}"


def _found(views: list, ask: Ask, today: date):  # noqa: ANN202
    from tessellate.ai import composer_lists  # at the call, as below

    for tense in ("future", "any"):
        pair = [composer_lists._find(views, name, today, tense) for name in (ask.first, ask.second)]  # noqa: SLF001
        if all(pair):
            return pair
    return None


def said(ask: Ask, views: list, today: date) -> tuple[str, list[tuple]] | None:
    """The line, and each `(view, sentence)` a day was read from; None when a note does not date both."""
    from tessellate.ai.composer_lists import _day  # at the call: it reads this module for its own shapes

    pair = _found(views, ask, today) if ask.first and ask.second else None
    if pair is None:
        return None
    rows = [(day, _called(name, sentence.text)) for (_view, day, sentence), name in zip(pair, (ask.first, ask.second))]
    (d_first, first), (d_later, later) = sorted(rows, key=lambda row: row[0])
    gap = numbered((d_later - d_first).days, "day")
    (a_day, a), (b_day, b) = rows
    if a_day == b_day:
        line = f"{'They' if ask.kind != 'order' else 'Neither: they'} are on the same day, {_day(a_day, today)}: {a} and {b}."
    elif ask.kind == "apart":
        line = f"{gap[:1].upper() + gap[1:]}, from {first} on {_day(d_first, today)} to {later} on {_day(d_later, today)}."
    elif ask.kind == "order" and (a_day < b_day) == ask.before:
        line = f"Yes, {a} is on {_day(a_day, today)}, {gap} {'before' if ask.before else 'after'} {b} on {_day(b_day, today)}."
    else:
        named = first[:1].upper() + first[1:] if ask.kind == "first" else f"No, {first}"
        line = f"{named} comes first: {_day(d_first, today)}, {gap} before {later} on {_day(d_later, today)}."
    return line, [(view, sentence) for view, _day_, sentence in pair]


def answer(ctx: Ctx) -> Reply | None:
    """The worked line, cited to each note a day was read from."""
    from tessellate.ai import composer_small

    ask = read(ctx.question)
    found = said(ask, composer_small._views(ctx.notes), ctx.now.date()) if ask else None  # noqa: SLF001
    if found is None:
        return None
    line, rows = found
    notes = list({view.note.get("id"): view.note for view, _ in rows}.values())
    return Reply(f"{line[:-1]}, from {' and '.join(_link(note) for note in notes)}.", cites=[{"note_id": view.note.get("id"), "sentence": line} for view, _ in rows])
