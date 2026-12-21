"""A quiz's or deck's settings, changed after it is made (L-chat-702).

"10 more", "make it 5 questions", "harder", "only fill the gap", "in order",
"only golf" rebuild the run with the change. What a run was built with rides
in its header as `· set gap,list,seq` (kinds, then `seq` for deck order), so
a later turn rebuilds the same deck: a place always names the same card.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from tessellate.ai import study
from tessellate.core.lazyre import lazy_compile

#: What each wording asks for, as the study.Card kinds it keeps.
KINDS = {"gap": ("gap",), "list": ("list",), "define": ("define", "term", "about", "pair")}
HARD = ("gap", "list")
EASY = ("define",)
#: Question styles this app does not write; said plainly instead of ignored.
UNSUPPORTED = lazy_compile(r"\b(multiple choice|true or false|true/false|short essay)\b", re.I)
_LEAD = r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you[, ]+|could you[, ]+|now[, ]+|and[, ]+)*"
_MORE = lazy_compile(_LEAD + r"(?P<n>\d{1,2}) more(?: questions?| cards?)?\W*$", re.I)
_COUNT = lazy_compile(_LEAD + r"(?:make it|change it to|switch to|use|do|give me|only|just|set it to)?\s*(?P<n>\d{1,2}) (?:questions?|cards?|flash\s?cards?)\W*$", re.I)
_FEWER = lazy_compile(_LEAD + r"(?:make it )?(?P<w>fewer|shorter|longer)(?: questions?| quiz| deck| cards?)?\W*$", re.I)
_LEVEL = lazy_compile(_LEAD + r"(?:make (?:it|them) )?(?:a (?:bit|little) )?(?P<w>harder|easier|tougher)\W*$", re.I)
_ORDER = lazy_compile(_LEAD + r"(?:(?:put them )?in (?:the )?(?P<seq>order|note order)|(?P<mix>shuffle(?:d)?|random(?: order)?|mix them up|mixed up))\W*$", re.I)
_KIND = lazy_compile(_LEAD + r"(?P<no>no|without|skip the|skip)?(?:only|just|use)?\s*(?:the\s+)?(?P<k>fill (?:in )?the (?:gap|blank)s?|gaps?|blanks?|lists?|definitions?|short answers?|terms?)(?:\s+(?:ones|questions?|cards?))?\W*$", re.I)
_NOT = lazy_compile(_LEAD + r"(?:no|without|skip)\s+(?:the\s+)?(?P<s>multiple choice|true or false|true/false|short essay)(?:\s+(?:ones|questions?|cards?))?\W*$", re.I)
_ONLY = lazy_compile(_LEAD + r"(?:only|just|switch to|change (?:it )?to|use)\s+(?P<t>.+?)\W*$", re.I)


@dataclass
class Change:
    count: int | None = None  # a new length
    more: int = 0  # questions added to the current length
    step: int = 0  # fewer or longer, in questions
    level: str = ""  # harder | easier
    kinds: str = ""  # gap | list | define
    seq: str = ""  # "seq" in note order, "mix" shuffled
    topic: str = ""
    unsupported: str = ""


def _kind_change(m: re.Match) -> Change:
    word = m.group("k").lower()
    kind = "gap" if "gap" in word or "blank" in word else "list" if "list" in word else "define"
    return Change(kinds=",".join(k for k in KINDS if k != kind) if m.group("no") else kind)


def _only(m: re.Match) -> Change | None:
    said = UNSUPPORTED.search(m.group("t"))
    return Change(unsupported=said.group(1).lower()) if said else Change(topic=m.group("t").strip())


#: Each wording and what it changes, tried in order (a kind before a topic: "only lists" is not a topic).
_RULES = (
    (_MORE, lambda m: Change(more=int(m.group("n")))),
    (_COUNT, lambda m: Change(count=int(m.group("n")))),
    (_FEWER, lambda m: Change(step=-3 if m.group("w").lower() in ("fewer", "shorter") else 3)),
    (_LEVEL, lambda m: Change(level="easier" if m.group("w").lower() == "easier" else "harder")),
    (_ORDER, lambda m: Change(seq="seq" if m.group("seq") else "mix")),
    (_NOT, lambda m: Change(unsupported=m.group("s").lower())),
    (_KIND, _kind_change),
    (_ONLY, _only),
)


def parse(text: str) -> Change | None:
    """The settings change a message asks for, or None when it asks for none."""
    q = " ".join((text or "").split())
    if not q or len(q) > 80:
        return None
    for rule, build in _RULES:
        if m := rule.match(q):
            return build(m)
    return None


def tokens(spec: str) -> list[str]:
    return [t for t in (spec or "").split(",") if t]


def wanted(spec: str) -> tuple[str, ...]:
    """The card kinds a spec keeps, or () for every kind."""
    out: list[str] = []
    for t in tokens(spec):
        out += KINDS.get(t, ())
    return tuple(out)


def apply(cards: list[study.Card], spec: str) -> list[study.Card]:
    """`cards` narrowed to the spec's kinds; kept whole when fewer than two would remain."""
    keep = wanted(spec)
    narrowed = [c for c in cards if c.kind in keep] if keep else cards
    return narrowed if len(narrowed) >= 2 else cards


def deck(cards: list[study.Card], spec: str, key: str, limit: int) -> list[study.Card]:
    """The deck a spec builds: narrowed, then the stable shuffle, or the note's own order with `seq`."""
    cards = apply(cards, spec)
    return cards[:limit] if "seq" in tokens(spec) else study.ordered(cards, key, limit=limit)


def merged(spec: str, change: Change) -> str:
    """The spec after `change`: kinds replace kinds (harder and easier too), the order replaces the order."""
    toks = tokens(spec)
    kind = change.kinds or ("" if not change.level else "gap,list" if change.level == "harder" else "define")
    if kind:
        toks = [t for t in toks if t not in KINDS]
        toks += kind.split(",")
    if change.seq:
        toks = [t for t in toks if t != "seq"] + (["seq"] if change.seq == "seq" else [])
    return ",".join(toks)


def say(change: Change, topic: str, total: int, spec: str) -> str:
    """One line on what was rebuilt, so a change that did nothing is not silent."""
    bits = [f"{total} questions on {topic}"]
    if kinds := [t for t in tokens(spec) if t in KINDS]:
        names = {"gap": "fill the gap", "list": "list", "define": "short answer"}
        bits.append("only " + " and ".join(names[k] for k in kinds))
    if "seq" in tokens(spec):
        bits.append("in note order")
    return "Rebuilt: " + ", ".join(bits) + "."
