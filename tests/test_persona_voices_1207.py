"""Every persona gets a voice of its own, no model (the owner, 2026-12-07:
"the composer should be able to customise its voice to any custom persona and
built in", then "lots of variety ... really really deep", then "some personas
may be names or things that dont have a clear meaning").

`greeting_voice.voice_of` reads a role (a detective, a chef, a cowboy) and a
mood (tired, grumpy, warm) from a persona's prompt and name, a tone word when
no role is named, and a stable hashed voice when nothing can be read; every
voice has a deep pool (`persona_voices`) walked without repeats. Atlas and
Personas off stay plain, the facts between the lines stay byte for byte.
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai import greeting_voice as gv
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import librarian, persona_answer
from tessellate.ai import persona_build as pb
from tessellate.ai import persona_voices as pv

NEUTRAL = "Answer my questions."

#: (name, prompt, the voice it must read: a tuple is exact, a set must be contained).
PERSONAS = [
    # The brief's probes, each read as Atlas or one plain voice before.
    ("Captain", "You are a grumpy old sea captain.", ("pirate", "grumpy")),
    ("Gran", "You are a warm grandmother who loves baking.", ("grandparent", "warm")),
    ("Will", "Speak like Shakespeare.", ("shakespearean",)),
    ("Robo", "You are a sarcastic robot.", ("robot", "dry")),
    ("Chef", "You are an enthusiastic Italian chef.", ("chef", "cheerful")),
    ("Tex", "You are a laconic cowboy.", ("cowboy", "stoic")),
    ("Sam", "You are a hard-boiled noir detective.", {"detective", "noir"}),
    ("Zen", "You are a zen monk.", ("monk",)),
    ("Sarge", "You are a strict drill sergeant.", ("sergeant", "stern")),
    ("Ghosty", "You are a ghost who haunts this house.", {"ghost"}),
    # More roles, each its own.
    ("Mittens", "You are a lazy cat.", {"cat"}),
    ("Jeeves", NEUTRAL, {"butler"}),
    ("Doc", "You are a kind doctor with a good bedside manner.", {"doctor", "warm"}),
    ("Neil", "You are an astronaut aboard the space station.", {"astronaut"}),
    ("Bjorn", "You are a viking raider.", {"viking"}),
    ("Pro", "You are a gamer who speedruns everything.", {"gamer"}),
    ("Dr Calm", "You are a patient therapist.", {"therapist", "calm"}),
    ("Jester", "You tell jokes like a stand-up comedian.", {"comedian"}),
    ("Plato", "You are a philosopher.", {"philosopher"}),
    ("Ron", "You are a news anchor.", {"anchor"}),
    ("Agent X", "You are a secret agent.", {"spy"}),
    ("Vlad", "You are a vampire.", {"vampire"}),
    ("Puck", "You are a fairy.", {"fairy"}),
    ("Smaug", "You are an ancient dragon guarding a hoard.", {"dragon"}),
    ("Farmer Joe", "You run the farm.", {"farmer"}),
    ("Lex", "You are a lawyer.", {"lawyer"}),
    ("Ninja", "You are a silent ninja.", {"ninja"}),
    ("Zorg", "You are an alien from another planet.", {"alien"}),
    ("Madame Z", "You are a fortune teller who reads tarot.", {"oracle"}),
    ("Bard", "You are a travelling bard.", {"bard"}),
    # Names that carry meaning, and word parts of one.
    ("Sherlock", NEUTRAL, {"detective"}),
    ("Merlin", NEUTRAL, {"wizard"}),
    ("Gandalf", NEUTRAL, {"wizard"}),
    ("Yoda", NEUTRAL, {"monk"}),
    ("Hal", NEUTRAL, {"robot"}),
    ("K-9", NEUTRAL, {"robot"}),
    ("Mr Whiskers", NEUTRAL, {"cat"}),
    ("Captain Bob", NEUTRAL, {"pirate"}),
    ("Professor Nova", NEUTRAL, {"teacher"}),
    # A prompt that only names a task, another language, an emoji.
    ("Study buddy", "Help me study biology.", {"teacher"}),
    ("Quizzer", "Quiz me on my history notes before the exam.", {"teacher"}),
    ("Cocina", "Tu es un chef cuisinier.", {"chef"}),
    ("Barbanegra", "Eres un pirata.", {"pirate"}),
    ("\U0001F916", NEUTRAL, {"robot"}),
    ("\U0001F47B", NEUTRAL, {"ghost"}),
    # A tone and nothing else.
    ("Gentle", "Speak gently and kindly.", ("warm",)),
    ("Strict", "Be strict and blunt.", ("stern",)),
    ("Silly", "Keep it light-hearted and silly.", ("playful",)),
    ("Mope", "You are melancholy and brooding.", ("gloomy",)),
]

#: Names with no meaning to read, under the same prompt.
MEANINGLESS = ["Bob", "Gary", "Nova", "Zyx", "Midnight", "Echo", "Quill", "Juniper",
               "Orbit", "Vex", "Ember", "Rook", "Tilda", "Marlo", "Indigo"]

_WORDS = re.compile(r"[a-z']+")


def _names(name: str, prompt: str) -> tuple[str, ...]:
    return gv.voice_of(prompt, name).names


@pytest.mark.parametrize(("name", "prompt", "want"), PERSONAS)
def test_every_persona_reads_its_role_or_tone(name, prompt, want):
    got = _names(name, prompt)
    if isinstance(want, tuple):
        assert got == want, (name, got)
    else:
        assert want <= set(got), (name, got)
    assert "atlas" not in got and "analyst" not in got, (name, got)


def test_the_built_ins_keep_their_own_voices_and_atlas_stays_plain():
    for persona in librarian.BUILTIN_PERSONAS:
        own = tables.BUILTIN_VOICE[persona["name"]]
        assert _names(persona["name"], persona["prompt"]) == (own,)
    assert _names("Librarian", librarian.resolve_persona_prompt("Librarian", _Config())) == ("atlas",)
    atlas = gv.voice_of(librarian.resolve_persona_prompt("Atlas", _Config()), "Atlas")
    assert persona_answer.dressed("It takes fifty minutes.", atlas, "s") == "It takes fifty minutes."
    assert gv.voice_of(None, "Gandalf") == gv.Voice()


class _Config:
    def get_preference(self, key, default=None):
        return default


def test_a_name_with_no_meaning_gets_a_stable_voice_of_its_own():
    voices = {name: _names(name, NEUTRAL) for name in MEANINGLESS}
    for name, names in voices.items():
        assert names and names[0] in pv.ROLES and names[0] not in ("coach", "analyst"), (name, names)
        assert _names(name, NEUTRAL) == names, name
    assert len(set(voices.values())) >= 10, voices
    #: A cute name is warm or playful.
    for name in ("Sprout", "Biscuit", "Pumpkin"):
        assert _names(name, NEUTRAL)[1] in ("warm", "playful"), name


#: The words of a prompt that say what a persona is for, not how it sounds (L-world-class-933).
GENERIC = ["You are {n}, a helpful assistant.", "You are {n}. Help me with my notes.", "You are {n}, a useful assistant. Thanks."]


@pytest.mark.parametrize("template", GENERIC)
def test_a_generic_prompt_keeps_each_made_up_name_its_own_voice(template):
    #: "helpful" is not a tone: VADER read it glad, and 50 made-up personas shared 5 voices (the review, 2026-12-12).
    voices = {name: _names(name, template.format(n=name)) for name in MEANINGLESS}
    for name, names in voices.items():
        assert names and names[0] in pv.ROLES and names[0] not in ("coach", "analyst"), (name, names)
    assert len(set(voices.values())) >= 10, voices


def test_a_prompt_that_states_a_tone_still_leans_on_it():
    assert pv.lean_tone("You are Zyx, a helpful assistant who adores and celebrates every visitor.") == ("warm",)
    assert pv.lean_tone("You are Zyx, a helpful assistant who despises everyone.") == ("stern",)
    assert pv.lean_tone("You are Zyx, a helpful assistant. Please help me, thanks.") == ()


def test_every_voice_has_a_deep_pool():
    for name in pv.ROLES:
        assert len(pv.own("open", name)) >= 20 and len(pv.own("close", name)) >= 20, name
        for mood in pv.MOODS:
            assert len(pv.coloured("open", mood, name)) >= 20 and len(pv.coloured("close", mood, name)) >= 20, (mood, name)
    for name in pv.MOODS:
        assert len(pv.own("open", name)) >= 20 and len(pv.own("close", name)) >= 20, name
    for name in pv.NAMES:
        #: Reviewed sentences, not a product of parts (L-chat-765). The pet-name templates are retired
        #: (L-chat-954): each hour has its own sentence and the hand lines, and the any-hour pool two or more.
        assert all(tables.SLOTS[name][slot] for slot in tables.SLOTS[name]), name
        assert len(tables.ANY[name]) >= 2, name


def _diverse(pool: tuple[str, ...], label: str) -> None:
    words = [_WORDS.findall(line.lower()) for line in pool]
    starts: dict[tuple[str, ...], str] = {}
    for i, w in enumerate(words):
        assert tuple(w[:2]) not in starts, (label, starts.get(tuple(w[:2])), pool[i])
        starts[tuple(w[:2])] = pool[i]
        for j in range(i):
            mine, theirs = set(w), set(words[j])
            assert len(mine & theirs) / len(mine | theirs) <= 0.6, (label, pool[j], pool[i])


def _varied(pool: tuple[str, ...], label: str) -> None:
    """A welcome pool is whole sentences, some sharing a template's opening (L-chat-765): no
    more than two start alike, and no two are nearly the same words (was: none start alike,
    which only a fragment product of twelve distinct time phrases could meet)."""
    words = [_WORDS.findall(line.lower()) for line in pool]
    starts = [tuple(w[:2]) for w in words]
    assert all(starts.count(s) <= 2 for s in starts), (label, pool)
    for i, w in enumerate(words):
        for j in range(i):
            mine, theirs = set(w), set(words[j])
            assert len(mine & theirs) / len(mine | theirs) <= 0.8, (label, pool[j], pool[i])


def _answer_line_ok(line: str) -> None:
    assert line[0].isupper() and line[-1] in ".?", line
    assert "!" not in line and "\u2014" not in line and "oops" not in line.lower(), line
    assert not re.search(r"\d", line) and len(line.split()) <= 9, line


def test_answer_pools_vary_in_shape_and_keep_the_copy_rules():
    pools = {f"{n} {k}": pv.own(k, n) for n in pv.NAMES for k in ("open", "close")}
    pools |= {f"{m}+{r} {k}": pv.coloured(k, m, r) for m in pv.MOODS for r in pv.ROLES for k in ("open", "close")}
    for label, pool in pools.items():
        _diverse(pool, label)
        for line in pool:
            _answer_line_ok(line)


def test_greeting_pools_vary_in_shape_and_keep_the_copy_rules():
    for name in pv.NAMES:
        for slot, lines in tables.SLOTS[name].items():
            pool = tuple(dict.fromkeys((*lines, *tables.ANY[name])))
            _varied(pool, f"{name} {slot}")
            for line in pool:
                assert len(line) <= 56 and len(line.split()) <= 9, line
                assert not re.search(r"[\d:!\u2014]", line) and "oops" not in line.lower(), line
                assert line[0].isupper() or line[0] == "{", line


def test_no_line_quotes_the_prompt():
    for name, prompt, _want in PERSONAS:
        voice = gv.voice_of(prompt, name)
        words = _WORDS.findall(prompt.lower())
        grams = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
        lines = [*pv.lines("open", voice.names), *pv.lines("close", voice.names)]
        lines += [*pb.built("open", voice.names, voice.who), *pb.built("close", voice.names, voice.who)]
        lines += [line for n in voice.names for slot in tables.SLOTS[n].values() for line in slot]
        for line in lines:
            assert not any(g in " ".join(_WORDS.findall(line.lower())) for g in grams), (name, line)


BODY = "You wrote that the bread takes fifty minutes [1].\n\nThe oven runs hot, so check it early [2]."


@pytest.mark.parametrize(("name", "prompt", "_want"), PERSONAS[:12])
def test_the_facts_between_the_lines_stay_byte_for_byte(name, prompt, _want):
    voice = gv.voice_of(prompt, name)
    #: An opening comes one turn in three (L-chat-952), so the turns that open are 0, 3, 6 and 9.
    for turn in (0, 3, 6, 9):
        out = persona_answer.dressed(BODY, voice, "chat", turn=turn)
        first, *body, last = out.split("\n\n")
        #: Each line is the voice's own: a hand line or one built from its parts.
        opens = {*pv.lines("open", voice.names), *pb.built("open", voice.names, voice.who)}
        closes = {*pv.lines("close", voice.names), *pb.built("close", voice.names, voice.who)}
        assert first in opens, out
        if last in closes:
            assert "\n\n".join(body) == BODY, out
        else:
            #: A closing that said the opening's clause again is left off (L-chat-952).
            assert "\n\n".join([*body, last]) == BODY, out


def test_twelve_turns_in_a_row_never_repeat_an_opening_or_a_closing():
    blends = [(n,) for n in pv.NAMES] + [("pirate", "tired"), ("pirate", "cheerful"), ("detective", "noir"), ("dry", "coach")]
    for names in blends:
        voice = gv.Voice(names=names)
        said: list[str] = []
        for turn in range(12):
            said.append(persona_answer.dressed(BODY, voice, "chat about bread", turn=turn, said=said[-3:]))
        #: One turn in three opens (L-chat-952); each of those, and each closing said, is new.
        openings = [s.split("\n\n")[0] for i, s in enumerate(said) if i % 3 == 0]
        closings = [s.split("\n\n")[-1] for s in said if s.split("\n\n")[-1] != BODY.split("\n\n")[-1]]
        assert len(set(openings)) == len(openings) == 4 and len(set(closings)) == len(closings) >= 10, (names, openings, closings)


def test_a_mood_colours_the_role_and_a_blend_opens_and_closes_in_each():
    tired, cheerful = pv.lines("open", ("pirate", "tired")), pv.lines("open", ("pirate", "cheerful"))
    assert not set(tired) & set(cheerful)
    #: Both still sound like a pirate: the role's own words are in them.
    pirate = {w for part in "iamcb" for w in _WORDS.findall(pv.ROLES["pirate"][part].lower())}
    for pool in (tired, cheerful):
        assert sum(bool(set(_WORDS.findall(line.lower())) & pirate) for line in pool) >= len(pool) / 2
    assert pv.lines("open", ("detective", "noir")) == pv.own("open", "detective")
    assert pv.lines("close", ("detective", "noir")) == pv.own("close", "noir")
