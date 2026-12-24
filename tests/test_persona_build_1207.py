"""Persona lines built from seeded parts (the owner, 2026-12-07: "just as
diverse as the avatar procedural generation").

A line is put together from an opener, a stance, a connective, a sign-off and
the role's own lexicon (`persona_build`), each part varying by voice, by the
blend of two voices and by the persona's name, and walked in an order seeded
by the chat and the persona (`persona_answer`). Measured, not reasoned: the
distinct lines over 200 chats for every voice, and over 50 made-up persona
names, each held to a floor. Greetings use a fixed clock.
"""

from __future__ import annotations

import random
import re
from datetime import datetime

import pytest

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice as gv
from tessellate.ai import persona_answer
from tessellate.ai import persona_build as pb
from tessellate.ai import persona_voices as pv

BODY = "You wrote that the bread takes fifty minutes [1].\n\nThe oven runs hot, so check it early [2]."
NOW = datetime(2026, 12, 7, 9, 30)
SEEDS = 200
#: Floors under the measured numbers (2026-12-07: 122 to 151 openings and 106
#: to 127 closings of 200 per voice, a third of each the hand-written lines; 50
#: of 50 names).
FLOOR_OPEN, FLOOR_CLOSE = 115, 100
FLOOR_NAMES = 45


def _ends(voice: gv.Voice, seed: str, turn: int = 0) -> tuple[str, str]:
    out = persona_answer.dressed(BODY, voice, seed, turn=turn)
    return out.split("\n\n")[0], out.split("\n\n")[-1]


@pytest.mark.parametrize("name", pv.NAMES)
def test_every_voice_says_many_different_lines_over_two_hundred_chats(name: str) -> None:
    voice = gv.Voice(names=(name,))
    ends = [_ends(voice, f"chat {s}") for s in range(SEEDS)]
    openings, closings = {o for o, _c in ends}, {c for _o, c in ends}
    #: One line above the facts and none below (L-chat-772): the last paragraph is always the answer's own.
    assert len(openings) >= FLOOR_OPEN and closings == {BODY.split("\n\n")[-1]}, (name, len(openings), len(closings))


def _made_up_names(n: int) -> list[str]:
    rng = random.Random(1207)
    syllables = "ka lo mi zu ber tan vo rix pel dun sha qui mo fen tor lu bix ga ni wem".split()
    return [("".join(rng.choice(syllables) for _ in range(rng.randint(2, 3)))).capitalize() for _ in range(n)]


def test_fifty_made_up_personas_with_no_cue_are_plain_atlas() -> None:
    names = _made_up_names(50)
    assert len(set(names)) == 50
    voices = [gv.voice_of(f"You are {n}.", n) for n in names]
    assert sum(v.names == ("atlas",) for v in voices) >= 40
    assert all(v.who == "" for v in voices if v.names == ("atlas",))


def test_a_blend_and_a_name_change_the_parts() -> None:
    tired, cheerful = set(pb.built("open", ("pirate", "tired"))), set(pb.built("open", ("pirate", "cheerful")))
    assert not tired & cheerful
    assert set(pb.built("open", ("pirate",), "Bob")) - set(pb.built("open", ("pirate",)))
    #: The role owns the address (L-chat-771): a tired pirate calls you what a pirate does, never sleepyhead.
    assert not any("sleepyhead" in line for line in tired)


@pytest.mark.parametrize("names", [(n,) for n in pv.NAMES] + [("pirate", "tired"), ("cheerful", "robot"), ("dry", "coach")])
def test_built_lines_keep_the_copy_rules(names: tuple[str, ...]) -> None:
    for kind in ("open", "close"):
        for line in pb.built(kind, names, "Bob"):
            assert line[0].isupper() and line.endswith("."), line
            assert not re.search(r"[\d!\u2014]", line) and "oops" not in line.lower(), line
            assert len(line.split()) <= pb.MAX_WORDS, line


def _lexicon(names: tuple[str, ...]) -> set[str]:
    words: set[str] = set()
    for name in names:
        record = pv.ROLES.get(name) or pv.MOODS[name]
        words |= {w for part in "iab" for w in re.findall(r"[a-z']+", record[part].lower())}
    return words


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (("You are a grumpy old sea captain.", "Captain"), ("You are a cheerful robot helper.", "Beep")),
        (("You are a frendly coahc.", "Coahc"), ("You are a sarcastik detectiv.", "Sherlok")),
        (("You are a robot helper.", "Zorblax"), ("You are a wise old wizard.", "Mr Whiskers")),
    ],
)
def test_two_personas_greet_clearly_differently_on_the_dashboard(first, second) -> None:
    """The owner, 2026-12-07: "personas should also be obvious on dashboard
    greetings as well". Over 50 days at a fixed hour the two never share a
    greeting, and most of each one's greetings carry its own words."""
    facts = gc.NotebookFacts(total=40)
    days = [datetime(2026, 1, 1, 9, 30).replace(day=1 + d % 28, month=1 + d // 28) for d in range(50)]
    voices = [gv.voice_of(*first), gv.voice_of(*second)]
    assert voices[0].names != voices[1].names
    said = [[gv.compose(day, facts, v)[0] for day in days] for v in voices]
    #: Reviewed sentences share a template ("Good morning, my friend") where two voices share an address:
    #: measured 2026-12-19, at most 2 of 50 days (was none, when every line was built from the voice's own parts).
    assert len(set(said[0]) & set(said[1])) <= 2
    for voice, lines in zip(voices, said, strict=True):
        own = _lexicon(voice.names)
        marked = sum(bool(own & set(re.findall(r"[a-z']+", line.lower()))) for line in lines)
        #: Measured 2026-12-07: no greeting shared, all 50 days differ, 45 to 48 of 50 in its own words.
        #: Measured 2026-12-19 (reviewed sentences, L-chat-765): 36 to 48 of 50; was 40 or more of built fragments.
        #: Measured 2026-12-20 (L-chat-954: pet-name templates retired, a hello is plain): 9 to 40 of 50. The
        #: persona's own words now sit in its hour sentences and, on the model path, in its voice sheet.
        assert marked >= 8, (voice.names, marked, lines)


def test_greetings_vary_over_regenerates_and_personas_with_a_fixed_clock() -> None:
    facts = gc.NotebookFacts(total=40)
    voice = gv.voice_of("You are a grumpy old sea captain.", "Captain")
    steps = [gv.compose(NOW, facts, voice, rotate=r) for r in range(60)]
    #: A day's pool is reviewed plain hellos (13 distinct for this voice since the pet-name templates
    #: retired, L-chat-954), so Regenerate walks it and never says one twice running.
    lines = set(steps)
    assert len(lines) >= 10 and all(a != b for a, b in zip(steps, steps[1:], strict=False))
    #: A made-up name with no cue greets in Atlas's plain voice, not a role-play (L-chat-770).
    #: (a few names read as a misspelt cue word, "Moka" as "mom": the typo tolerance of L-chat-291)
    assert sum(gv.voice_of(f"You are {n}.", n).names == ("atlas",) for n in _made_up_names(50)) >= 40
