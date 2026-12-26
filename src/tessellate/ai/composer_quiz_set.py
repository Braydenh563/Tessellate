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
#: Question styles this app does not write; said plainly instead of ignored.
UNSUPPORTED = lazy_compile(r"\b(short essay)\b", re.I)
#: The two ways to put a question besides in your own words, kept in the header's `set` as `choice` or `truefalse`.
_MC = r"multiple[- ]?choice|mcqs?"
_TF = r"true[- ]or[- ]false|true\s*/\s*false|t\s*/\s*f"
_STYLE = rf"(?:{_MC}|{_TF})"
STYLE_NAMES = {"choice": "multiple choice", "truefalse": "true or false"}
_STYLE_PHRASE = lazy_compile(rf"[,;]?\s+(?:with|as|using|in)\s+(?:an?\s+)?(?P<a>{_STYLE})(?:\s+(?:style|format|questions?|quiz))?|\b(?P<b>{_STYLE})(?:\s+(?:style|format))?\b", re.I)


def _style_word(said: str) -> str:
    return "choice" if re.fullmatch(_MC, said, re.I) else "truefalse"


def style_of(question: str) -> tuple[str, str]:
    """A quiz ask naming a style ("a true or false quiz on Kyoto"): the ask less the style, and "choice", "truefalse" or ""."""
    said = " ".join((question or "").split())
    found = _STYLE_PHRASE.search(said)
    if not found:
        return question, ""
    rest = " ".join((said[: found.start()] + " " + said[found.end():]).split())
    rest = re.sub(r"(?:[,;]\s*)?(?:\b(?:but|and)\s*)?[,;.!?]*$", "", rest).strip()
    return rest, _style_word(found.group("a") or found.group("b"))


def style_in(spec: str) -> str:
    return next((t for t in tokens(spec) if t in STYLE_NAMES), "")
_LEAD = r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you[, ]+|could you[, ]+|now[, ]+|and[, ]+)*"
_MORE = lazy_compile(_LEAD + r"(?P<n>\d{1,2}) more(?: questions?| cards?)?\W*$", re.I)
_COUNT = lazy_compile(_LEAD + r"(?:make it|change it to|switch to|use|do|give me|only|just|set it to)?\s*(?P<n>\d{1,2}) (?:questions?|cards?|flash\s?cards?)\W*$", re.I)
_FEWER = lazy_compile(_LEAD + r"(?:make it )?(?P<w>fewer|shorter|longer)(?: questions?| quiz| deck| cards?)?\W*$", re.I)
_LEVEL = lazy_compile(_LEAD + r"(?:make (?:it|them) )?(?:a (?:bit|little) )?(?P<w>harder|easier|tougher)\W*$", re.I)
_ORDER = lazy_compile(_LEAD + r"(?:(?:put them )?in (?:the )?(?P<seq>order|note order)|(?P<mix>shuffle(?:d)?|random(?: order)?|mix them up|mixed up))\W*$", re.I)
_KIND = lazy_compile(_LEAD + r"(?P<no>no|without|skip the|skip)?(?:only|just|use)?\s*(?:the\s+)?(?P<k>fill (?:in )?the (?:gap|blank)s?|gaps?|blanks?|lists?|definitions?|short answers?|terms?)(?:\s+(?:ones|questions?|cards?))?\W*$", re.I)
_NOT = lazy_compile(_LEAD + rf"(?:no|without|skip|stop)\s+(?:the\s+)?(?P<s>{_STYLE}|short essay)(?:\s+(?:ones|questions?|cards?))?\W*$", re.I)
_AS = lazy_compile(
    _LEAD + r"(?:(?:can|could|would) you )?(?:please )?(?:make (?:it|them|this)|switch (?:it )?to|change (?:it )?to|turn (?:it|them|this) into|give me|do|use|as|i want)?\s*"
    rf"(?:an? )?(?P<s>{_STYLE})(?:\s+(?:style|format|ones|questions?|quiz|cards?))?(?: (?:instead|please))*\W*$", re.I)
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
    style: str = ""  # choice | truefalse | plain


def _kind_change(m: re.Match) -> Change:
    word = m.group("k").lower()
    kind = "gap" if "gap" in word or "blank" in word else "list" if "list" in word else "define"
    return Change(kinds=",".join(k for k in KINDS if k != kind) if m.group("no") else kind)


def _only(m: re.Match) -> Change | None:
    if re.fullmatch(rf"(?:an? )?{_STYLE}(?:\s+(?:ones|questions?))?", m.group("t").strip(), re.I):
        return Change(style=_style_word(re.search(_STYLE, m.group("t"), re.I).group(0)))
    said = UNSUPPORTED.search(m.group("t"))
    return Change(unsupported=said.group(1).lower()) if said else Change(topic=m.group("t").strip())


#: Each wording and what it changes, tried in order (a kind before a topic: "only lists" is not a topic).
_RULES = (
    (_MORE, lambda m: Change(more=int(m.group("n")))),
    (_COUNT, lambda m: Change(count=int(m.group("n")))),
    (_FEWER, lambda m: Change(step=-3 if m.group("w").lower() in ("fewer", "shorter") else 3)),
    (_LEVEL, lambda m: Change(level="easier" if m.group("w").lower() == "easier" else "harder")),
    (_ORDER, lambda m: Change(seq="seq" if m.group("seq") else "mix")),
    (_AS, lambda m: Change(style=_style_word(m.group("s")))),
    (_NOT, lambda m: Change(unsupported="short essay") if "essay" in m.group("s").lower() else Change(style="plain")),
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
    if change.style:
        toks = [t for t in toks if t not in STYLE_NAMES] + ([] if change.style == "plain" else [change.style])
    return ",".join(toks)


def say(change: Change, topic: str, total: int, spec: str) -> str:
    """One line on what was rebuilt, so a change that did nothing is not silent."""
    bits = [f"{total} questions on {topic}"]
    if kinds := [t for t in tokens(spec) if t in KINDS]:
        names = {"gap": "fill the gap", "list": "list", "define": "short answer"}
        bits.append("only " + " and ".join(names[k] for k in kinds))
    if "seq" in tokens(spec):
        bits.append("in note order")
    if style := style_in(spec):
        bits.append(STYLE_NAMES[style])
    return "Rebuilt: " + ", ".join(bits) + "."
