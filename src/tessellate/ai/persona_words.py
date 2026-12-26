"""A persona's prompt and name read the way the composer reads a question
(the owner, 2026-12-07: "moods, roles and responses must tolerate typos and
odd spellings", then "reuse the app's existing word machinery").

`greeting_voice.voice_of` counts cue words (`greeting_voice_tables.CUES`,
`persona_frames.AXES`); a prompt typed "a frendly piratey coahc" or "h4ppy"
named none of them. `read` puts each word right first, with the composer's
own tools and in this order:

1. leetspeak digits inside a word read as letters ("h4ppy"), and a stretched
   word as its word (`question_noise.destretch`, "piiirate");
2. in the prompt, text-speak and common misspellings spelled out
   (`question_noise.SLANG`; a name keeps "Dr" and "Bo" as typed);
3. a word that is no word folded onto the nearest cue word, by the weighted
   edit distance the composer allows for its length (`meaning.fold_typo`,
   `question_noise.allowance`: a four-letter word one slip, a long word two),
   so a short word never lands on a cue by chance and a real word ("couch",
   "private") is never changed;
4. in the prompt (not the name: a name is the person's own), the general
   speller (`spelling.fix`) for what is left;
5. a word that means what a cue means ("cranky", "jolly", "sardonic") adds
   that voice's cue word (`GROUPS`, matched by `meaning.stem`).

The text read is only ever matched, never shown: the prompt is not quoted.
"""

from __future__ import annotations

import re
from functools import cache

from tessellate.core import text_memo

#: Digits and signs typed for letters, read only inside a word that has letters.
_LEET = str.maketrans("4310$@57", "aeiosast")
_TOKEN = re.compile(r"[a-z0-9$@'-]*[a-z][a-z0-9$@'-]*")
_RUN = re.compile(r"([a-z])\1{2,}")
_LITERAL = re.compile(r"[a-z][a-z ]*[a-z]")

#: Words that mean what a voice means, each group under the voice it picks.
#: A word here adds that voice's cue word (`CUE_WORD`), so "a cranky old
#: sailor" is a grumpy pirate as "a grumpy old sailor" is.
GROUPS: dict[str, tuple[str, ...]] = {
    "grumpy": ("crabby", "testy", "tetchy", "sulky", "sullen", "huffy", "peevish", "snappy", "prickly", "salty", "annoyed", "irritated", "bitter", "crusty"),
    "cheerful": ("jolly", "merry", "chipper", "gleeful", "jovial", "giddy", "glad", "delighted", "smiley", "smiling", "beaming", "sunshiny"),
    "dry": ("sardonic", "sassy", "snide", "mocking", "caustic", "acerbic", "jaded", "biting", "droll"),
    "tired": ("fatigued", "knackered", "lethargic", "sluggish", "groggy", "drained", "zonked", "bored", "burnt-out", "worn-out", "napping"),
    "dramatic": ("theatrical", "flamboyant", "operatic", "bombastic", "histrionic", "showy", "over-the-top"),
    "formal": ("stiff", "prim", "starchy", "stuffy", "ceremonious", "official", "posh", "fancy"),
    "warm": ("nice", "lovely", "cuddly", "huggable", "wholesome", "fond", "soft-hearted", "welcoming", "comforting", "cozy"),
    "calm": ("chilled", "steady", "collected", "measured", "peaceful", "zen-like", "restful"),
    "stern": ("bossy", "authoritarian", "disciplined", "rigid", "hardline", "firm", "grouchy-strict"),
    "playful": ("jokey", "jokester", "prankster", "fun", "kooky", "loopy", "daft", "zany", "bubbly-silly"),
    "gloomy": ("glum", "miserable", "downcast", "dismal", "sombre", "somber", "mopey", "mopy", "depressed", "forlorn"),
    "shy": ("sheepish", "insecure", "hesitant", "reticent", "coy", "self-conscious", "quiet-spoken"),
    "stoic": ("unemotional", "detached", "stone-faced", "poker-faced", "terse", "unmoved", "steely"),
    "pirate": ("corsair", "privateer", "swashbuckler", "blackbeard", "skipper", "deckhand", "seadog"),
    "wizard": ("sorceress", "necromancer", "druid", "shaman", "spellcaster", "alchemist", "conjurer"),
    "coach": ("cheerleader", "motivator", "hype", "personal trainer", "athlete"),
    "analyst": ("accountant", "statistician", "economist", "actuary", "quant", "bookkeeper", "data"),
    "detective": ("cop", "police", "policeman", "policewoman", "sleuthing", "investigator", "pi"),
    "chef": ("baker", "foodie", "cookery", "pastry", "barista"),
    "teacher": ("educator", "tutoring", "pedagogue", "schoolteacher", "academic"),
    "scientist": ("boffin", "nerd", "geek", "physics", "chemistry"),
    "cowboy": ("yeehaw", "rodeo", "lasso", "cattle"),
    "knight": ("templar", "chivalrous", "armour", "armor"),
    "butler": ("concierge", "steward", "housekeeper", "maid"),
    "robot": ("automated", "mechanical", "chatbot", "terminator"),
    "ghost": ("haunted", "ghoul", "wraith", "banshee"),
    "monk": ("nun", "priest", "hermit", "yogi"),
}

#: The word that picks each voice in the cue tables (most voices: their name).
CUE_WORD: dict[str, str] = {"anchor": "newsreader"}


def _literals(pattern: str) -> set[str]:
    """The plain words a cue pattern names, its stems included ("sarcas")."""
    out = set()
    for alt in pattern.split("|"):
        alt = alt.replace("\\b", "").removesuffix("s?")
        if _LITERAL.fullmatch(alt) and len(alt) >= 3:
            out.add(alt)
    return out


@cache
def vocabulary() -> frozenset[str]:
    """Every word a slip may be folded onto: the cue words and the groups."""
    from tessellate.ai import greeting_voice_tables as tables
    from tessellate.ai import persona_frames as frames

    from tessellate.ai import persona_voices as pv

    words: set[str] = {CUE_WORD.get(n, n) for n in pv.NAMES}
    for _name, pattern in tables.CUES:
        words |= _literals(pattern)
    for _plus, _minus, plus_rx, minus_rx in frames.AXES:
        words |= _literals(plus_rx) | _literals(minus_rx)
    for group in GROUPS.values():
        words.update(w for w in group if " " not in w)
    return frozenset(w for w in words if " " not in w)


@cache
def _group_index() -> dict[str, str]:
    from tessellate.ai import meaning

    index = {}
    for voice, group in GROUPS.items():
        for word in group:
            index[word] = voice
            index.setdefault(meaning.stem(word), voice)
    return index


def _unleet(token: str) -> str:
    return token.translate(_LEET) if re.search(r"[0-9$@]", token) and not token.isdigit() else token


@cache
def _cue_patterns() -> tuple[re.Pattern[str], ...]:
    from tessellate.ai import greeting_voice_tables as tables
    from tessellate.ai import persona_frames as frames

    axes = [rx for _p, _m, plus_rx, minus_rx in frames.AXES for rx in (plus_rx, minus_rx)]
    return tuple(re.compile(rx) for rx in (*(rx for _n, rx in tables.CUES), *axes))


def _word(token: str, speller: bool) -> str:
    """One typed word as the word it was meant to be, or as typed."""
    from tessellate.ai import meaning, question_noise, spelling

    word = question_noise.destretch(_unleet(token))
    word = _RUN.sub(r"\1\1", word)
    if speller:
        word = str(question_noise.SLANG.get(word, word)).lower()
    vocab = vocabulary()
    if not word.isalpha() or word in vocab or spelling.is_word(word):
        return word
    folded = meaning.fold_typo(word, vocab)  # type: ignore[arg-type]
    if folded:
        return folded
    fixed = spelling.fix(word, known=vocab) if speller else None
    return fixed[0] if fixed else word


def _meant(words: list[str]) -> list[str]:
    """The cue word of each voice a word of `words` means, once each."""
    from tessellate.ai import meaning

    index = _group_index()
    voices = dict.fromkeys(index.get(w) or index.get(meaning.stem(w)) for w in words)
    return [CUE_WORD.get(v, v) for v in voices if v]


@text_memo.lru(512)
def read(text: str, speller: bool = True) -> str:
    """`text` lower-cased with each word put right and each meaning's cue word
    added; signs and emoji kept, so the cue patterns read it as before. A word
    a cue already reads ("piratey", "c3po") is left as typed."""
    low = text.lower()
    words: list[str] = []

    def put(match: re.Match[str]) -> str:
        token = match.group(0)
        if any(rx.search(token) for rx in _cue_patterns()):
            #: A cue as typed counts once: its meaning adds no second hit.
            return token
        word = _word(token, speller)
        words.extend(word.split())
        return word

    out = _TOKEN.sub(put, low)
    extra = _meant(words)
    return f"{out} {' '.join(extra)}" if extra else out
