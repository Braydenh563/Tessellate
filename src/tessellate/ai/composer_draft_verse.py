"""Poems, haiku, limericks, acrostics, songs, card rhymes and short stories with no model (L-chat-8402).

The lines in `data/general_draft.json` are written whole, so rhyme and metre are real; a subject with no theme of its
own goes into frames that never need it to agree with a verb. The seed makes two chats differ.
"""

from __future__ import annotations

import functools
import json
import re
import zlib
from pathlib import Path

from tessellate.ai.composer_draft_letters import Ask, article, clip, proper, upper_first

_DATA = Path(__file__).resolve().parent / "data" / "general_draft.json"


@functools.lru_cache(maxsize=1)
def tables() -> dict:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def pick(options, seed: str, key: str):  # noqa: ANN001, ANN201
    """One of `options`, steady for the same words and chat."""
    return options[zlib.crc32(f"{seed}|{key}".encode()) % len(options)]


def shuffled(options, seed: str, key: str) -> list:  # noqa: ANN001
    return sorted(options, key=lambda item: zlib.crc32(f"{seed}|{key}|{item}".encode()))


# -- syllables ----------------------------------------------------------------

_SYLLABLES = {
    "the": 1,
    "every": 3,
    "evening": 2,
    "quiet": 2,
    "being": 2,
    "our": 1,
    "hour": 1,
    "fire": 1,
    "poem": 2,
    "lion": 2,
    "idea": 3,
    "area": 3,
    "real": 1,
    "family": 3,
    "chocolate": 2,
    "different": 2,
    "business": 2,
    "wednesday": 2,
    "beautiful": 3,
    "cardigan": 3,
    "lavender": 3,
    "everyone": 3,
    "people": 2,
    "little": 2,
    "create": 2,
    "cafe": 2,
    "science": 2,
    "orange": 2,
    "toward": 1,
    "flower": 2,
    "shower": 2,
    "power": 2,
    "clothes": 1,
    "somewhere": 2,
    "something": 2,
    "someone": 2,
    "sometimes": 2,
    "lonely": 2,
    "homework": 2,
    "drawer": 1,
}


def _word_syllables(word: str) -> int:
    word = word.strip("'")
    stem = word.removesuffix("'s")
    extra = 1 if stem != word and stem.endswith(("s", "se", "ce", "x", "z", "ch", "sh")) else 0
    known = _SYLLABLES.get(stem) or _SYLLABLES.get(stem.removesuffix("s"))
    if known:
        return known + extra
    count = len(re.findall(r"[aeiouy]+", stem))
    silent = re.search(r"(?:e|[^sxzhcgtd]es|[^td]ed)$", stem) and not re.search(r"(?:[^aeiouy]les?|ee|ye|oe)$", stem)
    return max(1, count - (1 if silent and count > 1 else 0)) + extra


def syllables(line: str) -> int:
    """How many syllables a line has, close enough to hold a haiku to 5-7-5."""
    return sum(_word_syllables(w) for w in re.findall(r"[a-z']+", line.lower().replace("-", " ")))


# -- subject and theme --------------------------------------------------------

_FORM_WORDS = r"(?:poem|haiku|limerick|acrostic|song|lyrics|rhyme|verse|story|tale)"


def subject_of(ask: Ask) -> str:
    """What the piece is about or for: the words after "about", "on", "of" or "for", or before the form's name."""
    found = ask.find(rf"\b{_FORM_WORDS}\b.*?\b(?:about|on|of|for|with)\s+(.+)") or ask.find(rf"\b(?:about|on)\s+(.+?)(?= as a {_FORM_WORDS}|$)")
    if not found:
        found = ask.find(rf"\b(?:an?|the|some)\s+(?!short|little|quick|funny|silly|nice)([a-z]+)\s+{_FORM_WORDS}\b")
    found = re.sub(r"\s+(?:in (?:\d+|two|three|four|five) (?:lines|verses|stanzas)|that rhymes)$|,? (?:she|he|they|who) (?:really )?(?:loves?|likes?|enjoys?|is into)\b.*$|(?<=\w) for (?:mother'?s'?|father'?s'?|valentine'?s?) day$", "", found, flags=re.I)
    person = re.match(r"(?i)(?:my|our) (?:best )?(?:friend|mate|boss|colleague|brother|sister|flatmate) ([A-Z][a-z'-]{1,20})$", found)
    return person[1] if person else clip(found)[:60]


def theme_of(ask: Ask, subject: str) -> str:
    """The word bank whose words the subject (or, failing that, the whole ask) names first."""
    themes = tables()["themes"]
    for text in (subject.lower(), ask.low):
        for word in re.findall(r"[a-z]+", text):
            found = next((name for name, theme in themes.items() if word in theme["keys"]), "")
            if found:
                return found
    return ""


def _is_name(subject: str) -> bool:
    return bool(re.fullmatch(r"[A-Z][a-z'-]{1,20}(?: [A-Z][a-z'-]{1,20})?", subject))


def _verses(lines: list[str]) -> str:
    return "  \n".join(lines)


def _heading(ask: Ask, subject: str, theme: str) -> str:
    if subject:
        return "## " + upper_first(re.sub(r"^(?:my|our|a|an|the) ", "", subject, flags=re.I))
    if theme:
        return "## " + pick(tables()["themes"][theme]["titles"], ask.seed, ask.low + "title")
    return "## A small verse"


# -- the forms ----------------------------------------------------------------


def _loved(ask: Ask) -> str:
    return ask.find(r"\b(?:she|he|they|who) (?:really )?(?:loves?|likes?|enjoys?|is into) ([\w' ,-]{3,60})")


def _with_their_love(ask: Ask, theme: str, quads: list) -> list:
    """The theme's verses, with a last one for what the person loves: "for my mum, she loves gardening", or can't stand."""
    hated = ask.find(r"\b(?:she|he|they|who|that|it) (?:really )?(?:hates?|can'?t stand|dislikes?) ([\w' -]{3,40}?)(?= and\b|$|[,.])")
    if hated:
        hated = proper(hated)
        return [*quads, [f"But {hated}? No. The answer's always no,", "a look that says it's personal this time,", f"if {hated} had a door, then out they'd go,", "and nobody would call it much of a crime."]]
    loved = _loved(ask).split(",")[0].split(" and ")[0].strip()
    if not loved or not theme:
        return quads
    return [*quads, [f"And here's to {loved}, and all it means to you,", "the hours you lose, the way it lights your face,", "I hope the day has room to fit it in,", "with nothing else to do and time and space."]]


def _lines_wanted(ask: Ask) -> int:
    lines = re.search(r"\b(\d+|two|four|six|eight|ten|twelve)[- ]lines?\b", ask.low)
    return {"two": 2, "four": 4, "six": 6, "eight": 8, "ten": 10, "twelve": 12}.get(lines[1]) or int(lines[1]) if lines else 0


def _theme_for(ask: Ask, subject: str) -> str:
    if subject:
        return "friendship" if _is_name(subject) else ""
    return pick(("morning", "garden", "autumn", "home", "sea"), ask.seed, ask.low)


def _quads(theme: str, subject: str) -> list[list[str]]:
    return tables()["themes"][theme]["quads"] if theme else [[line.replace("{s}", subject) for line in q] for q in tables()["general_quads"]]


def _at_that_hour(ask: Ask, quad: list) -> bool:
    """A verse set at night, when the ask says night: "the sea at night" is not the morning tide."""
    dark = r"\b(?:night|nights|moon|stars?|dark)\b"
    return bool(re.search(dark, ask.low) and re.search(dark, " ".join(quad), re.I))


def poem(ask: Ask) -> str:
    subject = subject_of(ask)
    theme = theme_of(ask, subject) or _theme_for(ask, subject)
    #: "A birthday poem for mum" is about the birthday, not a poem on mothers.
    if ask.has(r"\bbirthday\b") and "birthday" in tables()["themes"]:
        theme = "birthday"
    quads = _quads(theme, subject)
    wanted = _lines_wanted(ask)
    quads = _with_their_love(ask, theme, quads)
    count = min(len(quads), max(1, -(-wanted // 4))) if wanted else 2 if ask.has(r"\b(?:short|little|quick|tiny|two verses|2 verses)\b") else 3
    keep = sorted(sorted(shuffled(range(len(quads)), ask.seed, ask.low), key=lambda i: not _at_that_hour(ask, quads[i]))[:count])
    heading = _heading(ask, subject if not theme or _is_name(subject) else "", theme)
    if len(quads) > 3 and quads[0] is not quads[-1] and len(quads) > len(_quads(theme, subject)):
        keep = sorted({*keep[:-1], len(quads) - 1})  # the verse about what they love is the point of the ask
    verses = [quads[i][:] for i in keep]
    if wanted and wanted % 4 == 2:
        verses[-1] = verses[-1][:2]
    body = "\n\n".join(map(_verses, verses))
    return f"{heading}\n\n{upper_first(body)}"


def _haiku_from(ask: Ask, theme: str, subject: str) -> list[str]:
    """Three lines of 5, 7 and 5. A subject with no theme goes into a first line made to its exact length."""
    themes = tables()["themes"]
    bank = themes[theme] if theme else tables()["haiku_general"]
    first, last = shuffled(bank["h5"], ask.seed, ask.low)[:2]
    middle = pick(bank["h7"], ask.seed, ask.low + "seven")
    short = 5 - syllables(subject) if subject else 0
    if theme or not subject or not 0 <= short <= 4:
        return [first, middle, last]
    frames = ("{s}", "oh, {s}", "and then, {s}", "thinking of {s}", "all about the {s}")
    return [frames[short].replace("{s}", subject), middle, last]


def haiku(ask: Ask) -> str:
    subject = re.sub(r"^(?:my|a|an|the) ", "", subject_of(ask), flags=re.I)
    theme = theme_of(ask, subject)
    lines = _haiku_from(ask, theme, subject)
    heading = f"## {upper_first(subject)}\n\n" if subject else ""
    return heading + upper_first(_verses(lines))


def limerick(ask: Ask) -> str:
    subject = subject_of(ask)
    data = tables()
    theme = theme_of(ask, subject)
    if _is_name(subject) and not theme:
        lines = [line.replace("{s}", subject) for line in pick(data["name_limericks"], ask.seed, ask.low)]
    elif theme in data["limericks"]:
        lines = pick(data["limericks"][theme], ask.seed, ask.low)
    else:
        word = re.sub(r"^(?:my|a|an) ", "", subject, flags=re.I) or "cheese"
        lines = [line.replace("{s}", word) for line in pick(data["general_limericks"], ask.seed, ask.low)]
    return _verses(lines)


def acrostic(ask: Ask) -> str | None:
    word = ask.find(r"\bacrostic\b(?: poem)?(?: (?:for|of|from|on|about|using|with|spelling))?(?: the)?(?: (?:word|name))? ([A-Za-z]{2,14})\b")
    word = word or ask.find(r"\b([A-Za-z]{2,14}) acrostic\b")
    if not word or word.lower() in ("poem", "an", "me"):
        return None
    lines, used = [], set()
    bank = tables()["acrostic"]
    for i, letter in enumerate(word.upper()):
        options = shuffled(bank[letter], ask.seed, f"{ask.low}{i}")
        line = next((o for o in options if o not in used), options[0])
        used.add(line)
        lines.append(f"**{line[0].upper()}**{line[1:]}" if line[0].upper() == letter else f"**{letter}** is for {line[0].lower()}{line[1:]}")
    return _verses(lines)


def song(ask: Ask) -> str:
    subject = subject_of(ask)
    theme = theme_of(ask, subject) or "friendship"
    quads = tables()["themes"][theme]["quads"]
    one, two = sorted(shuffled(range(len(quads)), ask.seed, ask.low)[:2])
    hook = subject or theme
    if ask.has(r"\brap\b"):
        chorus = [f"Say it once for {hook}, say it twice for the crew,", "we kept the lights on late and we saw it through,", f"hands up for {hook}, now you know what to do,", "I bring the beat back round and I bring it to you."]
    else:
        chorus = [f"So here's to {hook},", "sing it loud and sing it true,", "every road I wander", "brings me round again to you."]
    parts = [("Verse 1", quads[one]), ("Chorus", chorus), ("Verse 2", quads[two]), ("Chorus", chorus)]
    return f"## {upper_first(hook)}\n\n" + "\n\n".join(f"**{name}**  \n{_verses(lines)}" for name, lines in parts)


def card(ask: Ask) -> str | None:
    cards = tables()["cards"]
    kinds = {
        "birthday": r"birthday",
        "christmas": r"christmas|xmas",
        "thank": r"thank",
        "get well": r"get well|feel better|sick",
        "wedding": r"wedding|engage",
        "baby": r"baby",
    }
    kind = next((name for name, pattern in kinds.items() if ask.has(pattern)), "")
    if not kind:
        return None
    who = ask.find(r"\bfor (?!my |a |the )([A-Z][a-z]{1,20})\b")
    lines = list(pick(cards[kind], ask.seed, ask.low))
    return (f"Dear {upper_first(who)},\n\n" if who else "") + _verses(lines)


# -- short stories ------------------------------------------------------------

_NAMES = ("Maya", "Tom", "Priya", "Sam", "Nora", "Leo", "Ines", "Kofi", "Ada", "Ravi")
_CREATURES = (
    "dragon cat dog fox robot child girl boy wizard witch knight princess prince "
    "astronaut pirate mouse bear rabbit owl frog penguin dinosaur unicorn ghost "
    "giant baker farmer teacher sailor gardener detective scientist mermaid "
    "monster alien horse whale turtle elephant lion tiger wolf sister brother friend "
    "kid man woman grandmother grandfather lighthouse kitten puppy duck goat sheep pig cow bird fish snail bee"
).split()


#: A person reads better with a name than as "the lighthouse keeper" nine times; an animal does not need one.
_PEOPLE = "child girl boy wizard witch knight princess prince astronaut pirate baker farmer teacher sailor gardener detective scientist".split()


def _christened(intro: str, seed: str) -> tuple[str, str]:
    """The introduction with a name in it, and that name."""
    name = pick(_NAMES, seed, intro)
    head, who, rest = intro.partition(" who ")
    return f"{head} called {name}{who}{rest}", name


def _character(subject: str) -> tuple[str, str, str]:
    """(how the character is introduced, what they are called after, "was" or "were"); "" when the subject is a topic."""
    if _is_name(subject):
        return subject, subject, ""
    words = re.findall(r"[a-z']+", re.split(r"\b(?:who|that)\b", subject.lower())[0])
    head = next((w for w in words if w in _CREATURES or w.rstrip("s") in _CREATURES or w[:-3] + "y" in _CREATURES), "")
    if not head:
        return "", "", ""
    plural = head not in _CREATURES or bool(words) and words[0] in ("two", "three", "four", "some", "several")
    text = re.sub(r"\bwho is\b", "who was", re.sub(r"\bwho are\b", "who were", subject.lower()))
    text = re.sub(r"\b(called|named) ([a-z])", lambda m: f"{m[1]} {m[2].upper()}", text)
    if not plural and words[0] not in ("a", "an", "the"):
        text = f"{article(text)} {text}"
    text = re.sub(r"^the ", "a ", text) if not plural else text
    described = re.sub(r"^(?:a|an|the|my|some|two|three|four|several)\s+", "", re.split(r"\b(?:who|that|called|named)\b", subject.lower())[0]).strip()
    named = re.search(r"\b(?:called|named) ([A-Za-z]{2,20})", subject)
    return text, named[1].capitalize() if named else f"the {described}", "were" if plural else "was"


def _feared(fear: str) -> str:
    """The fear plot; the dark is a place to go through, not a thing to walk past."""
    plot = tables()["fear_plot"]
    if fear == "dark":
        plot = plot.replace("straight past the {fear}", "across the unlit field").replace("when the {fear} came up again", "when it was dark again")
    return plot.replace("{fear}", fear)


def story(ask: Ask) -> str:
    subject = subject_of(ask)
    subject = re.sub(r"\b(called|named) ([a-z])", lambda m: f"{m[1]} {m[2].upper()}", subject)
    intro, hero, be = _character(subject)
    fear = re.search(r"\b(?:afraid|scared|frightened) of (?:the )?([a-z ]{2,30})", subject.lower())
    if subject and not intro and not _is_name(subject):
        name = pick(_NAMES, ask.seed, ask.low)
        body = pick(tables()["topic_plots"], ask.seed, ask.low + "plot").replace("{Name}", name).replace("{name}", name).replace("{topic}", subject)
        return f"## {upper_first(subject)}\n\n{body}"
    if hero.startswith("the ") and be == "was" and set(hero.split()) & set(_PEOPLE) | ({"keeper"} & set(hero.split())):
        intro, hero = _christened(intro, ask.seed)
    if not hero:
        hero = pick(_NAMES, ask.seed, ask.low)
    opening = f"There {be} once {intro}.\n\n" if be else ""
    own = next((p for word, p in tables()["creature_plots"].items() if hero == f"the {word}"), "")
    plot = _feared(fear[1].strip()) if fear else own or pick(tables()["plots"], ask.seed, ask.low + "plot")
    body = plot.replace("{Hero}", upper_first(hero)).replace("{hero}", hero)
    title = re.split(r"\s+(?:who|that)\b", subject)[0] or f"{hero} and the long way"
    return f"## {upper_first(re.sub(r'^(?:a|an|the) ', '', title))}\n\n{opening}{body}"
