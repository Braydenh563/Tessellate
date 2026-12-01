"""Presence spells (INBOX 1692, the owner 2026-11-08: "think the abi toads and lofi girl in how they are there and present and
like companions but not in the way"). Technique only, never anyone's art or look.

A spell is a few minutes of one quiet thing the companion does in place, by the hour and its mood: tea in the morning,
reading, a journal or a map by day, fishing, knitting a strand of starlight or the stars in the evening, a nap under a blanket at night, and a plant at any
hour; four or more suit every waking hour (INBOX 1834), each held to its share of a while (`SPELL_KIND_SHARE`). Pure data and one pure pick (`pick_spell`): no clock, no randomness of its own; the engine passes its seeded
`rng`. The engine starts it as one long prop act (`Engine._start_spell`), and between two spells it travels by a seen
move (`travel.VISIBLE`), never a long walk.
"""

from __future__ import annotations

import random
from typing import NamedTuple


class Spell(NamedTuple):
    #: The act it runs (a prop act in `props`).
    act: str
    #: The hours it suits (0 to 23).
    hours: tuple[int, ...]
    #: Seconds it lasts: the least and the most.
    seconds: tuple[float, float]
    weight: float
    #: The moods that make it likelier (x1.6).
    moods: tuple[str, ...] = ()


def _span(a: int, b: int) -> tuple[int, ...]:
    """Hours from `a` up to (not including) `b`, wrapping midnight."""
    return tuple(h % 24 for h in range(a, b if b > a else b + 24))


SPELLS: dict[str, Spell] = {
    "tea": Spell("sip_tea", _span(5, 16), (120.0, 270.0), 3.0, ("sleepy", "content")),
    "read": Spell("read_book", _span(9, 19), (150.0, 420.0), 3.0, ("curious", "focus")),
    "doodle": Spell("write_journal", _span(9, 20), (120.0, 360.0), 2.5, ("curious", "happy")),
    # INBOX 1834: a day spell on its feet, so the day is not all seated (a seeded desk hour drew the sit 0.42 without it)
    "map": Spell("read_map", _span(9, 18), (100.0, 220.0), 2.0, ("curious", "bored")),
    "fish": Spell("go_fishing", _span(14, 22), (180.0, 480.0), 2.5, ("sleepy", "bored")),
    "stars": Spell("watch_stars", _span(19, 4), (150.0, 420.0), 3.0, ("curious", "sleepy")),
    "doze": Spell("blanket_nap", _span(21, 6), (180.0, 480.0), 3.5, ("sleepy",)),
    "knit": Spell("knit_starlight", _span(13, 22), (120.0, 300.0), 2.0, ("content", "curious")),
    "plant": Spell("water_plant", _span(0, 24), (100.0, 220.0), 2.0, ("happy", "proud")),
}


def spells_for(hour: int) -> list[str]:
    """The spells that suit `hour`."""
    return [name for name, s in SPELLS.items() if hour % 24 in s.hours]


#: A kind's share of a while (L-ui-modernisation-99, INBOX 1834: "count a spell's share by kind over the hour"): at most
#: `SPELL_KIND_SHARE` of the last `SPELL_KIND_WINDOW` seconds, and a kind with less than `SPELL_MIN` s of it left waits.
#: 0.15, not 0.2: the mind's own picks (`extras.life`) add a reading of a few minutes an hour outside the spells.
SPELL_KIND_SHARE = 0.15
SPELL_KIND_WINDOW = 1200.0
SPELL_MIN = 60.0
#: Of the same while, the most that spells by the far edge may fill (INBOX 1692: away from home at most 0.25 of an hour,
#: the walks there and back included).
SPELL_FAR_SHARE = 0.18


def used_by_kind(spells: list[tuple[str, float, float]], now: float, window: float = SPELL_KIND_WINDOW) -> dict[str, float]:
    """Seconds of each kind inside the last `window` s, from the engine's log of (name, start, length) (a spell cut short
    counts its planned length, so it errs on the side of waiting)."""
    used: dict[str, float] = {}
    for name, start, length in spells:
        s = max(start, now - window)
        e = min(start + length, now)
        if e > s:
            used[name] = used.get(name, 0.0) + e - s
    return used


def left_of(name: str, used: dict[str, float]) -> float:
    return SPELL_KIND_SHARE * SPELL_KIND_WINDOW - used.get(name, 0.0)


def open_spells(hour: int, used: dict[str, float]) -> list[str]:
    """The spells that suit `hour` with room left in their share."""
    return [n for n in spells_for(hour) if left_of(n, used) >= SPELL_MIN]


def pick_spell(rng: random.Random, hour: int, mood: str, recent: list[str], used: dict[str, float] | None = None) -> str:
    """One spell for the hour and mood, never the one it just did (unless it is the only one that suits), and with
    `used` only one with room left in its share (all that suit, when none has)."""
    names = (open_spells(hour, used) if used is not None else []) or spells_for(hour)
    live = [n for n in names if not recent or n != recent[-1]] or names
    weights = [SPELLS[n].weight * (1.6 if mood in SPELLS[n].moods else 1.0) for n in live]
    roll = rng.random() * sum(weights)
    for n, w in zip(live, weights):
        roll -= w
        if roll < 0:
            return n
    return live[-1]


def length_of(rng: random.Random, name: str) -> float:
    lo, hi = SPELLS[name].seconds
    return rng.uniform(lo, hi)


#: A beat inside a spell (L-ui-modernisation-99, INBOX 1832: "a visible beat in a spell every 20 to 40 s"), by the act's
#: own picture: the picture of the beat and its least and most seconds (`engine_beats`).
SPELL_BEAT_EVERY = (20.0, 40.0)
SPELL_BEATS = {
    #: A seated spell stands up a while now and then (L-ui-modernisation-203: the walker's sit frame was 0.43 of a seeded
    #: 20 minutes at seed 3; 0.39 with this, mean 0.36 over 8 seeds). The beat stream is `var_rng`: trips do not move.
    "sit": (("look", 4.0, 7.0), ("meditate", 5.5, 9.0), ("stand", 7.0, 12.0)),
    "stand": (("look", 3.2, 5.6),),
    "look": (("stand", 3.2, 5.6),),
}
#: D5 (L152): the spells it will do sitting on a window's top, at one end of it. A prop that needs the floor under it (a nap on
#: a blanket, a plant to water) stays on the floor. A perched spell sits an edge spot in from the end of the top, so a rod
#: hangs over the edge where the window is open to the room.
PERCH_SPELLS = frozenset({"tea", "read", "doodle", "fish", "stars", "knit"})
#: How far in from a window top's end the edge spot is (logical px).
PERCH_EDGE_IN = 14.0


def perch_edge_x(left: float, right: float, width: float, scale: float, toward: float) -> float:
    """The figure's left edge for a perched spell on a window top spanning `left` to `right`: `PERCH_EDGE_IN` in from the end
    nearer `toward` (an x of its own), the whole figure on the top; a top barely wider than the figure gives its middle."""
    inset = PERCH_EDGE_IN * scale
    lo, hi = left + inset, right - width - inset
    if hi < lo:
        return (left + right - width) / 2.0
    return lo if abs(toward - lo) <= abs(toward - hi) else hi


def pick_perch_spell(rng: random.Random, hour: int, mood: str, recent: list[str]) -> str | None:
    """A spell for the hour that can be done on a window top, or None when none suits this hour (it stays on the floor)."""
    names = [n for n in spells_for(hour) if n in PERCH_SPELLS]
    if not names:
        return None
    live = [n for n in names if not recent or n != recent[-1]] or names
    weights = [SPELLS[n].weight * (1.6 if mood in SPELLS[n].moods else 1.0) for n in live]
    roll = rng.random() * sum(weights)
    for n, w in zip(live, weights):
        roll -= w
        if roll < 0:
            return n
    return live[-1]
