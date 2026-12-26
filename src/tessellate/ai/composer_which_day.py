"""Two days the notes hold, set against each other: which comes first, and how far apart (L-chat-8401).

"Is my MOT due before mum's birthday" over "MOT runs out on 14 March" and "Mum: birthday 19 February" went to a 1.5B
model as two notes, and it answered yes, "14 March is earlier than 19 February" (real inference, 2026-12-26). The order of
two days is the app's to work out, model or none, as a price against a budget is (`composer_limits`)."""

from __future__ import annotations

import re
from collections.abc import Callable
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
    #: Which end of each is asked, "start", "end" or "".
    ends: tuple[str, str] = ("", "")


_ENDS = tuple((end, lazy_compile(rf"\b(?:{words})\b", re.I)) for end, words in (
    ("start", r"start\w*|beg[iau]n\w*|open\w*"), ("end", r"end(?:s|ed|ing)?|finish\w*|expir\w+|(?:run|runs|running|ran) out|over|clos\w+|until|till")))


def _end_of(text: str) -> str:
    """The one end of a thing the words are about, or "" for neither or both."""
    said = [end for end, form in _ENDS if form.search(text)]
    return said[0] if len(said) == 1 else ""


def _subject(said: str) -> str:
    return _SAID_OF_IT.sub("", _OWNED.sub("", said.strip()))


def read(question: str) -> Ask | None:
    """The two things whose days are asked against each other, or None."""
    text = " ".join((question or "").replace("\u2019", "'").split()).rstrip("?.! ")
    for kind, form in _FORMS:
        if found := form.match(text):
            rel = (found.groupdict().get("rel") or "before").lower()
            return Ask(kind, _subject(found["a"]), _subject(found["b"]), rel in _SOONER, (_end_of(found["a"]), _end_of(found["b"])))
    return None


_FALLS = lazy_compile(r"\b(?:ends|starts|begins|finishes|expires|runs out|closes|opens)\b", re.I)


def _falls(ask: Ask, sentence: str) -> str:
    """The note's own word for the day, where one end of the thing was asked: "the MOT runs out on"."""
    said = _FALLS.search(sentence) if ask.ends[0] else None
    return said[0].lower() if said else "is"


def _called(subject: str, sentence: str) -> str:
    """The thing as a sentence names it, in the note's own capitals: "the MOT", "mum's birthday"."""
    for word in set(re.findall(r"\b[A-Z][\w-]*[A-Z]\b", sentence)):
        subject = re.sub(rf"\b{re.escape(word)}\b", word, subject, flags=re.I)
    return subject if re.match(r"[\w-]+'s\b", subject) or (subject[:1].isupper() and not subject.split()[0].isupper()) else f"the {subject}"


def _found(views: list, ask: Ask, today: date, find: Callable):  # noqa: ANN202
    for tense in ("future", "any"):
        pair = [find(views, name, today, tense) for name in (ask.first, ask.second)]
        if all(pair):
            #: "Does the course end before the trip" is not answered by the day it starts.
            other = [asked and (told := _end_of(p[2].text)) and told != asked for p, asked in zip(pair, ask.ends)]
            return None if any(other) else pair
    return None


def said(ask: Ask, views: list, today: date, find: Callable, _day: Callable) -> tuple[str, list[tuple]] | None:
    """The line, and each `(view, sentence)` a day was read from; None when a note does not date both. `find` and `_day`
    are `composer_lists`', handed in because that module reads this one for its shapes."""
    pair = _found(views, ask, today, find) if ask.first and ask.second else None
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
        line = f"Yes, {a} {_falls(ask, pair[0][2].text)} on {_day(a_day, today)}, {gap} {'before' if ask.before else 'after'} {b} on {_day(b_day, today)}."
    else:
        named = first[:1].upper() + first[1:] if ask.kind == "first" else f"No, {first}"
        line = f"{named} comes first: {_day(d_first, today)}, {gap} before {later} on {_day(d_later, today)}."
    return line, [(view, sentence) for view, _day_, sentence in pair]


def answer(ctx: Ctx, views_of: Callable, find: Callable, say_day: Callable) -> Reply | None:
    """The worked line, cited to each note a day was read from."""
    ask = read(ctx.question)
    found = said(ask, views_of(ctx.notes), ctx.now.date(), find, say_day) if ask else None
    if found is None:
        return None
    line, rows = found
    notes = list({view.note.get("id"): view.note for view, _ in rows}.values())
    return Reply(f"{line[:-1]}, from {' and '.join(_link(note) for note in notes)}.", cites=[{"note_id": view.note.get("id"), "sentence": line} for view, _ in rows])
