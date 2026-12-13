"""Every persona voice's lines, composed from its parts (the owner, 2026-12-07:
"the composer should be able to customise its voice to any custom persona and
built in", then "lots of variety ... really really deep").

A role (a detective, a chef, a cowboy: `persona_roles*`) and a mood (tired,
grumpy, cheerful, formal: `persona_moods*`) each give parts and a few
hand-written lines; `persona_frames` holds the shapes the parts are put in.
A role alone speaks in the role shapes; a role with a mood speaks in the
mood's own shapes filled with the role's parts, so a tired pirate and a
cheerful pirate say different things, both as a pirate. No line carries a
fact or quotes a prompt: the parts are the table's own words.
"""

from __future__ import annotations

import re
from functools import cache

from tessellate.ai import persona_frames as frames
from tessellate.ai import sentiment
from tessellate.ai import persona_moods, persona_moods_more, persona_roles, persona_roles_more

ROLES: dict[str, dict[str, str]] = {**persona_roles.ROLES, **persona_roles_more.ROLES}
MOODS: dict[str, dict[str, str]] = {**persona_moods.MOODS, **persona_moods_more.MOODS}
NAMES: tuple[str, ...] = (*ROLES, *MOODS)


_SLOT = re.compile(r"\{([iamcbIAMCBtT])(\d?)\}")


def _split(text: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in text.split("|") if p.strip())


def _record(name: str) -> dict[str, str]:
    return ROLES.get(name) or MOODS[name]


def fill(shape: str, parts: dict[str, str], time: str = "") -> str:
    """`shape` with `parts` (a role or mood record) and `time` put in its slots."""
    def put(match: re.Match[str]) -> str:
        key, n = match.group(1), match.group(2)
        word = time if key in "tT" else _split(parts[key.lower()])[int(n)]
        return word[:1].upper() + word[1:] if key.isupper() else word[:1].lower() + word[1:] if key == "t" else word
    return _SLOT.sub(put, shape)


def _hand(name: str, kind: str) -> tuple[str, ...]:
    return _split(_record(name).get(kind, ""))


def hand(name: str, kind: str) -> tuple[str, ...]:
    """Only a voice's hand-written lines for `kind`, not the composed pool beside them."""
    return _hand(name, kind)


@cache
def own(kind: str, name: str) -> tuple[str, ...]:
    """A voice's own answer lines for `kind` ("open" or "close"): its hand-written
    ones, then its shapes (a mood's own, or the role shapes) with its parts."""
    record = _record(name)
    if name in MOODS:
        shapes = _split(record["mo" if kind == "open" else "mc"])
    else:
        shapes = frames.OPEN_SHAPES if kind == "open" else frames.CLOSE_SHAPES
    return tuple(dict.fromkeys((*_hand(name, kind), *(fill(s, record) for s in shapes))))


@cache
def coloured(kind: str, mood: str, role: str) -> tuple[str, ...]:
    """A role's answer lines in a mood: the mood's shapes with the role's parts."""
    shapes = _split(MOODS[mood]["mo" if kind == "open" else "mc"])
    return tuple(dict.fromkeys(fill(s, ROLES[role]) for s in shapes))


def lines(kind: str, names: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """The pool one blend says `kind` from: the first voice opens, the second
    closes, and a role beside a mood speaks in that mood."""
    voice, other = (names[0], names[-1]) if kind == "open" else (names[-1], names[0])
    if voice != other and voice in MOODS and other in ROLES:
        return coloured(kind, voice, other)
    if voice != other and voice in ROLES and other in MOODS:
        return coloured(kind, other, voice)
    return own(kind, voice)


@cache
def slot_lines(name: str, slot: str) -> tuple[str, ...]:
    """A voice's twelve composed welcomes for one time of day."""
    record = _record(name)
    return tuple(fill(shape, record, time) for shape, time in zip(frames.SLOT_SHAPES, _split(frames.TIMES[slot]), strict=True))


@cache
def any_lines(name: str) -> tuple[str, ...]:
    """A voice's welcomes for any hour: its own, then the shared shapes."""
    record = _record(name)
    return tuple(dict.fromkeys((*_hand(name, "hello"), *(fill(s, record) for s in frames.ANY_SHAPES))))


def tone(text: str) -> tuple[str, ...]:
    """Up to two moods the prompt's tone words lean to, strongest axis first."""
    scores = []
    for i, (plus, minus, plus_rx, minus_rx) in enumerate(frames.AXES):
        score = len(re.findall(plus_rx, text)) - len(re.findall(minus_rx, text))
        if score:
            scores.append((abs(score), -i, plus if score > 0 else minus))
    return tuple(dict.fromkeys(name for *_rank, name in sorted(scores, reverse=True)))[:2]


#: What a persona is for, not how it sounds: "a helpful assistant" states no
#: tone, yet VADER reads it glad, and 50 made-up personas shared 5 voices
#: (L-world-class-933).
_DUTY = re.compile(r"\b(?:help(?:s|ed|ing|ful|fully|er)?|assist(?:s|ed|ing|ant|ance)?|useful|please|thanks?(?:\s+you)?)\b", re.I)


def lean_tone(text: str) -> tuple[str, ...]:
    """The last resort when no cue and no tone word is found: a prompt that
    states a glad tone leans warm, a harsh or sad one stern (VADER,
    L-chat-394); its job words are read as no tone at all."""
    return {"pos": ("warm",), "neg": ("stern",)}.get(sentiment.band(_DUTY.sub(" ", text)), ())
