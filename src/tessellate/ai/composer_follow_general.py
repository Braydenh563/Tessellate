"""A follow-on to a question no note answered: "capital of Germany", then "what about France", "and its population"; "tell me
a joke", then "another"; an email, then "more formal" (L-chat-8402).

The follow-on is put as the whole question it stands for, which is then asked like any other. Every reading is tried on the
answerer itself, and one is taken only when it is answered the way the question before was."""

from __future__ import annotations

import datetime
import re
from collections.abc import Callable, Iterator

from tessellate.ai import composer_in_units, intent, utilities

_LEAD = re.compile(r"^(?:(?:and|also|ok|okay|so|now|then|but|well|hm+|cool|nice|thanks|haha|lol|what about|how about|wbu|same (?:for|with)|do|try)\b[ ,]*)+", re.I)
_MAKE_IT = re.compile(r"^(?:make|do|write|say) (?:it|that|this|one) (?=(?:about|for|in|to|with|on)\b)", re.I)
_TAIL = re.compile(r"(?:[ ,]+(?:please|pls|plz|then|though|too|as well|instead|now))*[ ?.!]*$", re.I)
_AGAIN = re.compile(r"^(?:(?:tell|give|show|write|make|do|say) )?(?:me )?(?:(?:an?|some|any|one)? ?(?:other|more|different)(?: ones?)?|another(?: one)?|again|next(?: one)?|one more(?: time)?|more|(?P<n>\d+) (?:more|others?))$", re.I)
_IT = re.compile(r"\b(?:it|its|it'?s|they|them|their|that|there|he|she|his|her|him)\b", re.I)
_PLACED = re.compile(r"^(?P<p>in|into|to|for|of|from|with|on|at|by|between) (?P<x>.+)$", re.I)
_BEFORE_THE_LAST = re.compile(r"\b(?:in|into|to|for|of|from|with|on|at|by|than|about|is|are|was|were|the|an?|to a|of the)\b ", re.I)
_SAME_PLACE = {"in": "in|into|to", "into": "in|into|to", "to": "in|into|to"}
_LED = re.compile(r"^(?:about|as|like|than|vs|versus|against) ", re.I)
_FIGURE = re.compile(r"[$£€]?\d[\d,.]*\d|[$£€]?\d")
_MANNER = {"shorter": "short", "briefer": "short", "longer": "longer", "more formal": "formal", "less formal": "casual", "more casual": "casual", "friendlier": "friendly", "more friendly": "friendly", "warmer": "friendly", "funnier": "funny", "funny": "funny", "formal": "formal", "short": "short", "polite": "polite", "friendly": "friendly", "sad": "sad", "more funny": "funny",
           "more polite": "polite", "politer": "polite", "firmer": "firm", "sadder": "sad", "happier": "happy", "more romantic": "romantic", "simpler": "simple"}
_RESTYLED = re.compile(rf"^(?:(?:can|could) you )?(?:(?:make|write|do|say) (?:it|that|this) (?:sound )?)?(?:a (?:bit|little) |much |even |slightly )?(?P<how>{'|'.join(_MANNER)})(?: version| one)?$", re.I)
_MADE = re.compile(r"^(?P<lead>.*?\b(?:write|draft|compose|make|create|give|send|need|want)\b(?: me| us| up)? (?:an?|some|the) )(?P<rest>.+)$", re.I)
_ENDS = re.compile(r"\s(?P<tail>mean|called|made of|work|written|invented|born|die|away)$", re.I)
_ASIDE = re.compile(r"^(?:and|what about|how about) ", re.I)
_NAMED = re.compile(r"(?!(?:my|our|the|this|that|his|her|their|it|i|we|you|me)\b)[\w'-]+(?: [\w'-]+)?$", re.I)
_TRIED = 6
#: A follow-on is a few words; anything longer stands by itself.
_FEW = 8

#: The answerer the follow-on goes back to (`composer_general.answer`), handed in: it reads this module.
General = Callable[[str, datetime.date], object]


def answered(question: str, today: datetime.date, general: General) -> str:
    """The kind of answer the app gives `question` with no note, or "" when it is the notebook's."""
    if intent.classify(question) == intent.SMALLTALK:
        return "joke" if re.search(r"\bjokes?\b", question, re.I) else ""
    if (kind := utilities.kind_of(question)) and kind != "generate":
        return "" if kind in ("web", "until_note") else kind
    found = general(question, today)
    return "" if found is None or found.kind in ("near", "cannot", "vague", "feeling", "urgent") or found.text.startswith("I can't") else found.kind


def _bare(text: str) -> str:
    return _TAIL.sub("", " ".join(text.split()))


def _named_for_it(said: str, base: str) -> Iterator[str]:
    owned = re.search(r"\b(?:its|their|his|her) \w", said, re.I)
    for thing in _things(base):
        yield re.sub(r"\b(?:its|their|his|her) (?P<x>[\w ]+)$", rf"\g<x> of {thing}", said, flags=re.I) if owned else _IT.sub(thing, said, count=1)


def _with_figure(base: str, figure: str, after: str) -> Iterator[str]:
    """ "What about 5 metres", "now 20%": the figure, with the unit it had when it names one."""
    for held in _FIGURE.finditer(base):
        rest = base[held.end():]
        if after and not re.match(rf"\W*{re.escape(after.split()[0])}", rest, re.I):
            rest = re.sub(r"^\s*[a-z%]+", " " + after, rest, count=1, flags=re.I)
        yield base[: held.start()] + figure + rest


def _put_in_place(base: str, word: str, named: str) -> Iterator[str]:
    if word == "for" and len(base.split()) > 2:  # "5 dog names", "and for cats"
        before, _of, last = base.rsplit(" ", 2)
        yield f"{before} {re.sub(r'(?<=[a-z]{2})(?<!s)s$', '', named)} {last}"
    for place in reversed(list(re.finditer(rf"\b(?:{_SAME_PLACE.get(word, word)}) (?=\S)", base, re.I))):
        yield base[: place.end()] + named


def _readings(said: str, base: str) -> Iterator[str]:
    """The whole questions `said` could stand for after `base`, the likeliest first."""
    if _IT.search(said):
        yield from _named_for_it(said, base)
        return
    if re.match(r"(?:plus|minus|times|divided by|add|take away|[-+*/x]) ?\d", said, re.I):
        return  # "and plus 4" goes on from the figure said (`utilities`)
    if figure := _FIGURE.search(said):
        yield from _with_figure(base, figure[0], said[figure.end():].strip())
    if one := re.match(r"an? (?P<x>.+)$", said, re.I):  # "is a tomato a fruit", "and a cucumber"
        yield from (base[: m.start()] + said + base[m.end():] for m in re.finditer(r"\ban? \w+", base, re.I))
        said = one["x"]
    if placed := _PLACED.match(said):
        yield from _put_in_place(base, placed["p"].lower(), placed["x"])
        yield f"{base} {said}"
        said = placed["x"]
    said = _LED.sub("", said)
    for start in _starts(base, said):
        if kept := _ENDS.search(base[start:]):  # "what does ubiquitous mean"
            yield f"{base[:start]}{said} {kept['tail']}"
        yield base[:start] + said
    #: "How do you say thank you in French", "and goodbye": what stands before the last place.
    if (last := list(re.finditer(r" (?:in|into|to|for|on) ", base))) and (verb := re.search(r"\b(?:say|spell|write|call|cook|make|convert|is|are) ", base)):
        yield base[: verb.end()] + said + base[last[-1].start():]
    if re.match(r"the [\w ]+$", said, re.I):  # "and the population"
        yield from (f"what is {said} of {thing}" for thing in _things(base))


def _starts(base: str, said: str) -> list[int]:
    """Where the like part of `base` could start: after its last small word ("of", "is"), then its last words one by one.
    "Mars" goes in place of "the moon", article and all."""
    after = [m for m in _BEFORE_THE_LAST.finditer(base)]
    bare = not re.match(r"(?:the|an?) ", said, re.I)
    small = sorted(after, key=lambda m: (bare and m[0].lower().strip() in ("the", "a", "an"), -m.end()))
    words = [m.start() for m in re.finditer(r"\S+", base)][-3:]
    #: "Romeo and Juliet" is one thing, never half of it.
    return [n for n in dict.fromkeys([*(m.end() for m in small), *reversed(words)]) if n and not base[:n].lower().endswith(" and ") and not base[n:].lower().startswith("and ")]


def _things(base: str) -> list[str]:
    """What `base` was about, as its last words: "germany" in "what is the capital of germany"."""
    starts = [m.end() for m in _BEFORE_THE_LAST.finditer(base)]
    after_two = base.split(" ", 2)[2:]  # "who wrote Romeo and Juliet"
    return list(dict.fromkeys([*(base[s:] for s in reversed(starts) if base[s:]), *after_two]))[:3]


def stands_for(question: str, asked: list[str], today: datetime.date, general: General) -> tuple[str, int]:
    """(the question a follow-on stands for, how many times it was asked before), or ("", 0). `asked` are the questions of
    the talk so far, oldest first: "and Italy" after "what about France" is still the capital."""
    if not asked or not _short(question):
        return "", 0
    base, times = "", 0
    for said in [*asked[-6:], question]:
        whole, again = _whole(said, base, today, general) if base else ("", False)
        base, times = (whole, times + 1 if again else 0) if whole else (_bare(said) if said is not question else "", 0)
    return base, times


def _short(said: str) -> str:
    """What is left of `said` without its "and", "what about", "please", or "" when it has not the shape of a follow-on."""
    if len(said.split()) > _FEW:
        return ""
    bare = _bare(said)
    short = _bare(_LEAD.sub("", _MAKE_IT.sub("", bare)))
    leans = short != bare or _IT.search(short) or _AGAIN.match(short) or _RESTYLED.match(short) or _FIGURE.search(short) and len(short.split()) < 4 or _PLACED.match(short)
    return short if leans else ""


def _restyled(base: str, how: str) -> str:
    made = _MADE.match(base)
    return f"{re.sub(r'an $', 'a ', made['lead'])}{_MANNER[how]} {made['rest']}" if made else ""


def _turned(bare: str, short: str, base: str, kind: str) -> tuple[str, bool] | None:
    """`base` in another unit, once more, or in another manner."""
    if in_unit := composer_in_units.carried(bare, base):
        return in_unit, False
    if again := _AGAIN.match(short):
        return (re.sub(r"\b\d+\b", again["n"], base, count=1) if again["n"] else base), True
    if kind == "draft" and (styled := _RESTYLED.match(short)):
        return _restyled(base, styled["how"].lower()), False
    return None


def _whole(said: str, base: str, today: datetime.date, general: General) -> tuple[str, bool]:
    """`said` as the whole question it stands for after `base`, and whether that is `base` once more."""
    bare, short = _bare(said), _short(said)
    kind = answered(base, today, general) if short else ""
    if not kind:
        return "", False
    if turned := _turned(bare, short, base, kind):
        return turned
    if short == bare and answered(bare, today, general):
        return "", False  # it stands by itself: "how tall is it" does not, "in what year did ww2 end" does
    read = list(dict.fromkeys(_readings(short, base)))[:_TRIED]
    held = next((whole for whole in read if _alike(kind, answered(whole, today, general))), "")
    if not held and read and _ASIDE.match(bare) and _NAMED.match(short):
        held = read[0]  # nothing here answers it either way: "recipe for waffles" is said to be missing as itself, not as "waffles"
    return held, False


#: Kinds that answer a question of fact one way or another.
_TAUGHT = frozenset({"teach", "article", "advice"})
_DAYS = frozenset({"clock", "dates"})


def _alike(kind: str, other: str) -> bool:
    return bool(other) and (kind == other or {kind, other} <= _TAUGHT or {kind, other} <= _DAYS)
