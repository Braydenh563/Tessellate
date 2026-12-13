"""A persona typed the way people type still finds its voice (the owner,
2026-12-07: "moods, roles and responses must tolerate typos and odd
spellings", and "reuse the app's existing word machinery").

`persona_words.read` runs the prompt and name through the composer's own
tools (destretch, the slang table, `meaning.fold_typo` with the composer's
length allowance, the general speller) before the cue words are counted, so
"coahc", "frendly" and "h4ppy" land on a voice and a word that means what a
cue means ("cranky", "jolly") picks it too. Nonsense still takes the neutral
path (no cue: the stable hashed voice), and a real word near a cue ("couch",
"private") is never bent onto it.
"""

from __future__ import annotations

import pytest

from tessellate.ai import greeting_voice as gv
from tessellate.ai import persona_voices as pv
from tessellate.ai import persona_words as pw
from tessellate.ai import spelling

#: The owner's own examples and their kin: a dozen per voice, each a slip of
#: one kind (swap, missing vowel, doubled or stretched letter, mixed case,
#: leetspeak, a neighbouring key, an ending, a common misspelling).
HAND: dict[str, tuple[str, ...]] = {
    "coach": ("coahc", "COACH", "cOaCh", "coooach", "coch", "c0ach", "coachh", "cocah", "caoch", "coavh", "Coachy", "coacj"),
    "analyst": ("anaylst", "analist", "ANALYST", "anlyst", "analysst", "an4lyst", "anallyst", "analyts", "analsyt", "aNaLySt", "annalyst", "analystt"),
    "warm": ("frendly", "freindly", "frindly", "frnedly", "friendlyyy", "FRIENDLY", "fr13ndly", "friendy", "frienly", "frendley", "cring", "lovng"),
    "dry": ("sarcastik", "sarkastic", "sarcastc", "SARCASTIC", "s4rcastic", "sarcasstic", "sracastic", "sardonik", "sardonc", "deadpann", "dedpan", "snarkyy"),
    "pirate": ("piratey", "pirat", "pirrate", "piiiirate", "PIRATE", "p1rate", "pirtae", "piraet", "pyrate", "buccanneer", "corsiar", "piratte"),
    "cheerful": ("h4ppy", "happpy", "hapy", "cheerfull", "chearful", "cheeful", "CHEERFUL", "ch33rful", "jollly", "cheerfl", "enthusastic", "upbeet"),
    "grumpy": ("grmpy", "grumpyyy", "grumpie", "GRUMPY", "grumpi", "kranky", "crankyy", "cranki", "grouchey", "grumpu", "grunpy", "grumppy"),
    "tired": ("tird", "tierd", "tiiiired", "TIRED", "t1red", "sleepyy", "slepy", "exhaustd", "exhausterd", "wearry", "tiredd", "knackerd"),
    "wizard": ("wzrd", "wizzard", "wizrad", "wisard", "WIZARD", "w1zard", "wiiizard", "wizardd", "sorcerrer", "sorceror", "wizerd", "wixard"),
    "detective": ("detectiv", "detectve", "detecitve", "d3t3ctive", "DETECTIVE", "detecctive", "dettective", "detectivee", "sherlok", "sleuthh", "detevtive", "detectiive"),
    "sergeant": ("sargeant", "sergent", "seargent", "seargant", "SERGEANT", "s3rgeant", "serrgeant", "sergeantt", "sergaent", "sergeamt", "sergeannt", "sergant"),
    "formal": ("formel", "fromal", "frmal", "FORMAL", "f0rmal", "formaal", "formall", "proffesional", "profesional", "polte", "formsl", "foormal"),
}


@pytest.mark.parametrize(("voice", "typed"), [(v, t) for v, words in HAND.items() for t in words])
def test_a_misspelt_cue_finds_its_voice(voice: str, typed: str) -> None:
    assert voice in gv.voice_of(f"You are {typed}.", "").names, typed


def _slips(word: str) -> list[str]:
    """A dozen slips of `word`, each of a kind people make."""
    n, m = len(word), len(word) // 2
    leet = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}
    vowel = next((i for i in range(1, n) if word[i] in "aeiou"), None)
    lt = next((i for i in range(1, n) if word[i] in leet), None)
    out = [
        word.upper(),
        "".join(c.upper() if i % 2 else c for i, c in enumerate(word)),
        word[:m] + word[m] * 4 + word[m + 1:],
        word[:m] + word[m + 1] + word[m] + word[m + 2:],
        word[:-2] + word[-1] + word[-2],
        word[:m] + word[m] + word[m:],
        word + "y",
        word[0].upper() + word[1:].upper(),
        word[:-1] if n >= 6 else word + word[-1],
    ]
    if vowel is not None:
        out.append(word[:vowel] + word[vowel + 1:])
    if lt is not None:
        out.append(word[:lt] + leet[word[lt]] + word[lt + 1:])
    return list(dict.fromkeys(out))


#: "playful" is a cheerful cue word as well as a mood of its own (the tables
#: before this step), so it is read as cheerful typed right or wrong.
_ODD = {"playful"}


@pytest.mark.parametrize("voice", [v for v in pv.NAMES if len(pw.CUE_WORD.get(v, v)) >= 4 and v not in _ODD])
def test_every_voice_survives_a_dozen_slips_of_its_word(voice: str) -> None:
    """Every slip that is no real word and keeps four letters reads as the
    voice; a short word or a real one ("prate", "inter") is left alone on
    purpose, so it is not asked for here."""
    word = pw.CUE_WORD.get(voice, voice)
    slips = [s for s in _slips(word) if len(s) >= 4 and (s.lower() == word or not spelling.is_word(s.lower()))]
    assert len(slips) >= 6, slips
    missed = [s for s in slips if gv.voice_of(f"You are {s}.", "").names[:1] != (voice,) and voice not in gv.voice_of(f"You are {s}.", "").names]
    assert len(missed) <= 1, (voice, missed)


@pytest.mark.parametrize(
    ("prompt", "voice"),
    [
        ("A cranky old sailor", ("pirate", "grumpy")),
        ("A jolly baker", ("chef", "cheerful")),
        ("A sardonic robot", ("robot", "dry")),
        ("A crabby accountant", ("analyst", "grumpy")),
        ("A glum ghoul", ("ghost", "gloomy")),
        ("A knackered cop", ("detective", "tired")),
        ("A bossy boffin", ("scientist", "stern")),
        ("A theatrical druid", ("wizard", "dramatic")),
    ],
)
def test_a_word_that_means_a_cue_picks_its_voice(prompt: str, voice: tuple[str, ...]) -> None:
    assert gv.voice_of(prompt, "").names == voice


NONSENSE = ("blorp", "fnord", "zorblax", "glorbix", "qwzx", "snerg", "vlimp", "wubwub", "zibber", "krolm", "mxyz", "plibble")
NEAR_REAL = ("couch", "private", "cheap", "batch", "wizened", "prate", "monkey", "catalogue", "dragonfly", "tenor")


@pytest.mark.parametrize("word", NONSENSE + NEAR_REAL)
def test_nonsense_and_real_words_near_a_cue_stay_neutral(word: str) -> None:
    """No cue read: the neutral path, the stable voice hashed from the persona."""
    assert gv._cued(pw.read(f"You are {word}."), False) == (), word
    assert gv.voice_of(f"You are {word}.", "").names == gv._unread("", f"You are {word}.")


def test_the_reading_is_stable_and_keeps_signs() -> None:
    assert pw.read("Captain ☠ h4ppy") == pw.read("Captain ☠ h4ppy")
    assert "☠" in pw.read("Captain ☠") and "happy" in pw.read("h4ppy")
    assert pw.read("c3po") == "c3po"
