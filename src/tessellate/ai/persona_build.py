"""Answer lines built from seeded parts, the way an avatar is built from a
name seed (the owner, 2026-12-07: "just as diverse as the avatar procedural
generation").

The hand-written pools (`persona_voices.lines`) are a voice's best lines; on
their own a persona said the same twenty. Here a line is put together from
parts: an opener (the first voice's interjection or address), a stance (how
the voice hands the answer over, by mood), a connective, a sign-off (the
voice's own, or its blend partner's) and the role's own lexicon (what it did,
where it went). Each part comes from the voice, from the other voice of a
blend, or from the persona's own name, so a tired pirate, a cheerful pirate
and a pirate called Bob put different lines together. `persona_answer` mixes
these with the hand lines and walks them in an order seeded by the chat and
the persona. No part carries a fact or a word of the prompt.
"""

from __future__ import annotations

from functools import cache
from itertools import product

from tessellate.ai import persona_voices as pv

#: How a voice hands the answer over, by mood ("" when the blend has none).
#: Lower case, a clause each, never starting "I" (it goes mid-sentence too).
STANCE_OPEN: dict[str, tuple[str, ...]] = {
    "": ("here's what turned up", "here's what your notes say", "your notes have this", "this is what came up", "here it is", "the notes say this"),
    "cheerful": ("good news from your notes", "look what turned up", "this one's a treat", "happy to report this", "oh, this is a good one", "here's the fun part"),
    "tired": ("here it is, slowly", "found it, eventually", "this took some finding", "let me just say it", "here, before I nod off", "it's this, mostly"),
    "grumpy": ("here, since you asked", "fine, it's this", "this, if you must", "here, don't make a fuss", "there, you've got it", "here's your answer, then"),
    "formal": ("the notes record the following", "kindly note the following", "the record reads thus", "permit me to report", "the matter stands thus", "allow me to set it out"),
    "dry": ("brace yourself, it's this", "riveting stuff, as ever", "hold the applause", "try to contain yourself", "a thrilling find", "prepare to be mildly informed"),
    "dramatic": ("behold what the notes reveal", "the truth emerges at last", "and lo, the answer", "the moment has come", "hear the tale of it", "fate reveals this"),
    "warm": ("you kept this safe", "you wrote this down nicely", "look what you saved", "here's something you kept", "you had this all along", "this one's from you"),
    "calm": ("no rush, here it is", "gently now, it's this", "here it is, steady", "all in order, it's this", "breathe, here's the answer", "quietly, here it is"),
    "stern": ("pay attention, it's this", "listen closely", "no excuses, here it is", "this is the answer", "eyes front, it's this", "read this carefully"),
    "playful": ("guess what turned up", "ta-da, here it is", "drumroll, please", "plot twist, it's this", "peekaboo, found it", "hold onto your hat"),
    "gloomy": ("it's this, sadly", "here, for what it's worth", "the notes say this, alas", "it was always going to be this", "nothing cheerful, just this", "here it is, under grey skies"),
    "shy": ("um, it might be this", "if it helps, here", "sorry, here it is", "maybe this is it", "here, quietly", "this might help, um"),
    "stoic": ("it is this", "here is the answer", "so it is", "this, plainly", "it stands thus", "the answer, simply"),
}

#: How a voice lets the answer go, by mood.
STANCE_CLOSE: dict[str, tuple[str, ...]] = {
    "": ("that's the lot", "there you have it", "all from your notes", "that's what they say", "and that's that", "nothing more to add"),
    "cheerful": ("hope that helps", "what a find", "that was fun", "lovely stuff", "happy reading", "hope that made your day"),
    "tired": ("that's all I've got", "time for a lie down", "wake me if you need more", "done, finally", "that was a lot", "my eyes are closing"),
    "grumpy": ("that's your lot", "don't ask me twice", "now leave me be", "and that's final", "no more questions", "not another word"),
    "formal": ("I trust that suffices", "at your service", "with my compliments", "respectfully submitted", "I remain at your disposal", "the record is complete"),
    "dry": ("try not to faint", "contain your excitement", "truly gripping", "what a page-turner", "do sit down", "hold me back"),
    "dramatic": ("and so the tale ends", "the curtain falls", "remember this moment", "history will note it", "and thus it was written", "exit, stage left"),
    "warm": ("you did well to write it down", "look after yourself", "proud of you for keeping it", "you've got this", "come back any time", "take it easy now"),
    "calm": ("all is in order", "no need to hurry", "rest easy with it", "that's settled", "let it sit a while", "all well"),
    "stern": ("that is final", "do not forget it", "learn it well", "no further questions", "that is all", "see that it sticks"),
    "playful": ("ta-da", "mic drop", "you're welcome", "tag, you're it", "and scene", "ask me another"),
    "gloomy": ("such is life", "it is what it is", "so it goes", "make of it what you will", "the clouds remain", "for all the good it does"),
    "shy": ("I hope that's okay", "sorry if that's a lot", "um, that's it", "hope I got it right", "thanks for asking", "that's all, I think"),
    "stoic": ("it is done", "so be it", "accept it and move on", "that is enough", "nothing more is needed", "the matter rests"),
}

LINKS = ("and", "so")
#: One line, read at a glance: a built line longer than this is not kept.
MAX_WORDS = 12

#: The shapes a line is put in: `S`/`s` a stance (capitalised or not), `I`
#: and `A` the speaking voice's interjection and address, `a` the other
#: voice's address, `c` what the speaking voice did, `m` a place of its role,
#: `B` the other voice's sign-off, `k` a connective, `W` the persona's name.
OPEN_FRAMES = ("{I}, {a}. {S}.", "{I}. {S}, {a}.", "{I}. I {c}, {k} {s}.", "{A}, {s}.", "I {c}. {S}.", "{I}. Straight from {m}, {s}.")
CLOSE_FRAMES = ("{S}, {a}.", "{S}. {B}.", "I {c}, {k} {s}.", "{B}, {a}. {S}.", "{S}. I {c}.")
WHO_FRAMES = {"open": ("{W} here. {S}.",), "close": ("{S}. {W}, signing off.",)}


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _low(text: str) -> str:
    return text if text.startswith("I ") or text.startswith("I'") else text[:1].lower() + text[1:]


def _mood(names: tuple[str, ...], kind: str) -> str:
    moods = [n for n in names if n in pv.MOODS]
    if not moods:
        return ""
    return moods[0] if kind == "open" else moods[-1]


def _parts(record: dict[str, str], key: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in record[key].split("|") if p.strip())


def _expand(frames: tuple[str, ...], heads: tuple[str, ...], slots: dict[str, tuple[str, ...]], most: tuple[int, int]) -> tuple[str, ...]:
    """Every frame filled every way: `heads` in `{S}` (and `{s}` lower case),
    the slots in theirs; a frame whose slot is empty is skipped, a line over
    `most` (words, characters) dropped."""
    out: dict[str, None] = {}
    for frame in frames:
        keys = [k for k in slots if "{" + k + "}" in frame]
        if any(not slots[k] for k in keys):
            continue
        for head, *picks in product(heads, *(slots[k] for k in keys)):
            line = frame.format(S=_cap(head), s=_low(head), **dict(zip(keys, picks, strict=True)))
            if len(line.split()) <= most[0] and len(line) <= most[1]:
                out[line] = None
    return tuple(out)


def _records(names: tuple[str, ...], kind: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """The voice that speaks `kind` (the first opens, the last closes), its record and its partner's."""
    me, other = (names[0], names[-1]) if kind == "open" else (names[-1], names[0])
    return me, pv.ROLES.get(me) or pv.MOODS[me], pv.ROLES.get(other) or pv.MOODS[other]


@cache
def built(kind: str, names: tuple[str, ...], who: str = "") -> tuple[str, ...]:
    """Every line the blend `names` can build for `kind`: the first voice
    opens and the last closes, each with the other's address and sign-off."""
    me, mine, theirs = _records(names, kind)
    slots = {
        "I": _parts(mine, "i"), "A": tuple(_cap(a) for a in _parts(mine, "a")), "a": _parts(theirs, "a"),
        "c": _parts(mine, "c"), "B": _parts(theirs, "b"), "k": LINKS, "W": (who,) if who else (),
        "m": _parts(mine, "m") if me in pv.ROLES else (),
    }
    frames = (*(OPEN_FRAMES if kind == "open" else CLOSE_FRAMES), *(WHO_FRAMES[kind] if who else ()))
    stances = (STANCE_OPEN if kind == "open" else STANCE_CLOSE)[_mood(names, kind)]
    return _expand(frames, stances, slots, (MAX_WORDS, 200))


#: Welcomes put together the same way: `S`/`s` a phrase of the time of day.
GREETING_FRAMES = ("{I}, {a}. {S}", "{S}, {a}", "{I}, {s}", "{S}. {I}, {a}")
#: A welcome is shorter than an answer line (the banner's headline): words, characters.
GREETING_MAX = (9, 56)


@cache
def greetings(names: tuple[str, ...], slot: str) -> tuple[str, ...]:
    """Every welcome the blend `names` can build for one time of day: the
    first voice's interjections, either voice's address."""
    from tessellate.ai import persona_frames as frames

    _me, mine, theirs = _records(names, "open")
    slots = {"I": _parts(mine, "i"), "a": tuple(dict.fromkeys((*_parts(mine, "a"), *_parts(theirs, "a"))))}
    return _expand(GREETING_FRAMES, _parts({"t": frames.TIMES[slot]}, "t"), slots, GREETING_MAX)


@cache
def voice_parts(names: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The blend's interjections (the first voice's) and its ways to address
    you (the last voice's): what `persona_vary` puts round a composed answer's
    own lead, so a pirate's count and a wizard's count read differently."""
    known = tuple(n for n in names if n in pv.ROLES or n in pv.MOODS)
    if not known:
        return (), ()
    _me, mine, theirs = _records(known, "open")
    #: "you" alone is no address after a comma ("three notes about bread, you").
    return _parts(mine, "i"), tuple(a for a in _parts(theirs, "a") if a.lower() != "you")
