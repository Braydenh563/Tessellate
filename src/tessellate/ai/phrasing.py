"""Which of a family of phrasings to say, so replies do not sound canned.

The owner, 2026-10-11: "can it have more varied responses??". Every family
of replies (greetings, calls, thanks, nothing found, clarifying questions,
offers, openers) holds eight phrasings or more, and `choose` picks one that
opens unlike each of the last three replies in the conversation and, where
it can, is shaped unlike the last (a question after a statement, a short
line after a long one). The pick is a hash of the key and the seed, so a
test or a replayed conversation gets the same words every time.

`opener`, `shape`, `opener_ratio` and `shape_variety` are the measures the
gold eval floors (`tests/test_reply_variety.py`).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence

from tessellate.core.lazyre import lazy_compile

#: How many earlier replies a pick must not echo.
RECENT = 3
_WORDS = lazy_compile(r"[a-z']+")
_SENTENCE = lazy_compile(r"[.?]\s+(?=[A-Z])")


def opener(text: str) -> str:
    """The first two words, lowered: what makes two replies sound alike."""
    return " ".join(_WORDS.findall((text or "").lower())[:2])


def shape(text: str) -> tuple[int, bool, int]:
    """Sentences (1, 2, 3 or more), whether it asks, and its length (short,
    middling, long): three replies of one shape in a row read as a form."""
    text = (text or "").strip()
    sentences = min(3, len(_SENTENCE.split(text)) if text else 0)
    size = 0 if len(text) < 30 else 1 if len(text) < 75 else 2
    return sentences, text.endswith("?"), size


def _alike(option: str, reply: str) -> bool:
    reply = (reply or "").strip()
    return bool(reply) and (reply.startswith(option) or opener(option) == opener(reply))


def _fresh(options: list[str], recent: list[str]) -> list[str]:
    """The options unlike the recent replies, and of another shape than the
    last one when any is; all of them when none is."""
    fresh = [o for o in options if not any(_alike(o, r) for r in recent)]
    if not fresh:
        fresh = [o for o in options if not any((r or "").strip().startswith(o) for r in recent)] or options
    if recent:
        last = shape(recent[-1])
        fresh = [o for o in fresh if shape(o) != last] or fresh
    return fresh


def choose(options: Sequence[str], key: str, recent: Sequence[str] = (), seed: str = "") -> str:
    """One of `options` for `key` (the message and the family), unlike the
    last `RECENT` replies in `recent` (oldest first). Deterministic: the
    same key, seed and recent replies give the same line."""
    options = list(options)
    if not options:
        return ""
    recent = [r for r in recent if r][-RECENT:]
    fresh = _fresh(options, recent)
    digest = hashlib.sha1(f"{key.strip().lower()}|{seed}|{len(recent)}".encode()).digest()
    return fresh[int.from_bytes(digest[:4], "big") % len(fresh)]


def opener_ratio(replies: Sequence[str], window: int = RECENT + 1) -> float:
    """The share of distinct openers in every run of `window` replies,
    averaged: 1.0 when no reply opens like any of the three before it."""
    runs = [replies[i : i + window] for i in range(len(replies) - window + 1)]
    if not runs:
        return 1.0
    return sum(len({opener(r) for r in run}) / len(run) for run in runs) / len(runs)


def shape_variety(replies: Sequence[str]) -> float:
    """The share of replies shaped unlike the one before."""
    pairs = list(zip(replies, replies[1:], strict=False))
    if not pairs:
        return 1.0
    return sum(shape(a) != shape(b) for a, b in pairs) / len(pairs)


def repeats(replies: Sequence[str]) -> int:
    """Replies that say a line one of the last `RECENT` said."""
    return sum(1 for i, r in enumerate(replies) if r in replies[max(0, i - RECENT) : i])


#: Which persona lines are true at the hour the person is writing (L-chat-768, moved here from persona_clock so the composer reaches it without a new edge):
#: a sign-off that names the night is said late, a morning line in the morning; a line that claims nothing fits always; with no hour known a clock line never fits.
#: Words that only read true late: the night, bed, sleep, dreams, "at this hour".
NIGHT = lazy_compile(
    r"\b(?:night|tonight|nighty|goodnight|bedtime|bed time|go to bed|off to bed|sleep well|sleep tight|sweet dreams|nap time|"
    r"small hours|midnight|at this hour|so late|this late|lights out|rest up)\b",
    re.I,
)
#: Words that only read true in the morning.
MORNING = lazy_compile(r"\b(?:morning|good morning|breakfast|rise and shine|early bird|big day ahead|new day|day ahead|fresh start)\b", re.I)
#: Words that claim the end of the working day.
EVENING = lazy_compile(r"\b(?:evening|end of the day|day is done|wrap up the day)\b", re.I)


#: Weather, the sky and meals: nothing the app knows (L-chat-767), so no persona line says them.
OUTSIDE = lazy_compile(
    r"\b(?:sun|sunny|sunrise|sunset|moon\w*|stars?|starry|sky|skies|rain\w*|grey|mist\w*|fog\w*|snow\w*|dusk|dawn|twilight|golden|weather|"
    r"breakfast|lunch\w*|supper|dinner|appetit\w*|tea|coffee|biscuits?|snacks?|meal|eat|eaten|drink|hungry|feed|veal|owls|drafts?|"
    r"wrap up warm|harvest|fields)\b",
    re.I,
)


def _late(hour: int) -> bool:
    return hour >= 21 or hour < 5


def fits(line: str, hour: int | None) -> bool:
    """Whether `line` claims nothing about the clock, or only what `hour` makes true."""
    if OUTSIDE.search(line):
        return False
    night, morning, evening = bool(NIGHT.search(line)), bool(MORNING.search(line)), bool(EVENING.search(line))
    if not (night or morning or evening):
        return True
    if hour is None:
        return False
    return (not night or _late(hour)) and (not morning or 5 <= hour < 12) and (not evening or 17 <= hour < 24)


def keep(lines: tuple[str, ...] | list[str], hour: int | None) -> list[str]:
    """The lines that fit `hour`; none when none would (the plain reply then stands)."""
    return [line for line in lines if fits(line, hour)]
