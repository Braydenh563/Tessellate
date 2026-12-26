"""Things made up to order: names and slogans for a business, team ideas, a new word, a pirate, flashcards, one quiz question."""

from __future__ import annotations

import re

from tessellate.ai.composer_draft_verse import pick, shuffled

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20}


def _count(low: str, default: int) -> int:
    found = re.search(rf"\b(\d{{1,2}}|{'|'.join(_WORDS)})\b(?![- ]?(?:year|minute|hour|person|people))", low)
    return max(1, min(int(_WORDS.get(found[1], found[1])), 20)) if found else default


def _numbered(title: str, rows: list[str]) -> str:
    return f"## {title}\n\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rows, 1))


# -- a business's names and slogans --------------------------------------------

#: (what its trade is called in the ask, the words of that trade a name can be built on)
_TRADES = (
    (r"dog|puppy|pet", "Paw Lead Tail Waggy Walkies"), (r"bak|bread|cake", "Crumb Crust Flour Oven Butter"), (r"coffee|cafe", "Bean Cup Roast Brew Morning"), (r"flower|flor", "Petal Stem Bloom Posy Meadow"),
    (r"window", "Window Glass Pane Shine Clear"), (r"clean", "Sparkle Shine Fresh Tidy Spotless"), (r"garden|lawn", "Sprout Hedge Lawn Root Green"), (r"bike|cycl", "Bike Spoke Chain Pedal Wheel"),
    (r"book", "Page Spine Chapter Shelf Margin"), (r"hair|barber|salon", "Snip Comb Mirror Fringe Curl"), (r"candle", "Wick Glow Flame Ember Amber"),
)


def _business(low: str, said: str) -> tuple[str, str]:
    """(its name when given, what it does)."""
    named = re.search(r"\b(?:called|named) (.+?)[.?!]?$", said, re.I)
    what = re.search(r"\b(?:for|call) (?:a |an |my |our |the )?(?:small |little |new |mobile |local )*(.+?)(?= called| named|[,.?!]|$)", low)
    return (named[1].strip(" .\"'") if named else ""), (what[1].strip() if what else "")


def slogans(low: str, said: str, seed: str) -> str | None:
    name, what = _business(low, said)
    if not name:
        return None
    trade = next((words.split() for key, words in _TRADES if re.search(key, what + " " + name.lower())), [])
    thing = trade[0].lower() if trade else "work"
    rows = [f"{name}. Made with care.", f"{name}: every {thing} counts.", f"Come for the {thing}, stay for the hello.", f"{name}, your corner of the street.",
            f"Small shop, proper {thing}.", f"You'll taste the difference at {name}." if re.search(r"bak|cafe|coffee|food", what) else f"You'll notice the difference with {name}."]
    return _numbered(f"Slogans for {name}", shuffled(rows, seed, low)[:_count(low, 6)])


def names(low: str, said: str, seed: str) -> str | None:
    _name, what = _business(low, said)
    if not what:
        return None
    words = next((w.split() for key, w in _TRADES if re.search(key, what)), [])
    core = [w for w in re.findall(r"[a-z]+", what) if w not in ("business", "company", "shop", "service", "firm", "studio", "small")]
    if not words:
        words = [w.capitalize() for w in core] or ["Corner"]
    a, b = words[0], words[1 % len(words)]
    trade = (core[-1] if core else "work").capitalize()
    rows = [f"{a} & {b}", f"The {a} Club", f"Happy {b}", f"{a} Street {trade}", f"Little {a} Co", f"{b} and Go", f"Good {a} Company", f"{words[2 % len(words)]} {trade}", f"Round the Corner {trade}", f"{words[-1]} Works"]
    return _numbered("Name ideas", list(dict.fromkeys(shuffled(rows, seed, low)))[:_count(low, 8)]) + "\n\n*Before you pick one, search for it and check nobody nearby already uses it.*"


# -- team ideas ------------------------------------------------------------------

_TEAM = (
    "A build-something hour: pairs make the tallest tower from paper and tape, then vote.", "A shared cook-up where everyone takes one job and you eat what you made.", "A walk with a photo list: a red door, a good sign, something older than the office.",
    "Board games on small tables, so nobody has to perform to a room.", "A skill swap: ten minutes each on something small, for those who want to teach.", "A volunteering morning at a food bank, park or shelter.", "A blind tasting of crisps, chocolate or tea, scored on cards.",
    "A puzzle or escape game in teams of four.", "A potted plant workshop, with plants to take back to desks.", "A quiet craft table: pottery painting or print making, chat optional.", "A long lunch with a question jar, where passing is always fine.",
    "A desk and shared space fix-up, ending with drinks.", "A treasure hunt with written clues, so teams can think before they speak.", "A film afternoon with snacks everyone votes for beforehand.",
    "Mini golf or bowling in mixed pairs.", "A team cookbook: each person adds one recipe, written ahead of time.", "A jigsaw race, two identical puzzles and two tables.", "A picnic with lawn games anyone can drift in and out of.",
    "A map of where everyone grew up, added to quietly over a coffee.", "A paper plane contest with prizes for distance and for worst design.",
)


def team(low: str, said: str, seed: str) -> str:
    title = "Team ideas" + (" that don't put anyone on the spot" if re.search(r"shy|introvert|cringe|embarrass|awkward|quiet", low) else "")
    return _numbered(title, shuffled(_TEAM, seed, low)[:_count(low, 8)])


# -- a new word, a pirate --------------------------------------------------------

_COINED = (
    ("snorble", "noun", "the small noise you make when you nearly fall asleep sitting up", "His snorble gave him away halfway through the film."),
    ("fridgewander", "verb", "to open the fridge again hoping something new has turned up", "I wasn't hungry, I was only fridgewandering."),
    ("pocketlorn", "adjective", "patting every pocket for a thing that is already in your hand", "She stood by the door looking pocketlorn."),
    ("drizzlish", "adjective", "too wet to go without a coat and too dry to admit you need one", "It was a drizzlish sort of morning."),
    ("glimmet", "noun", "the last warm patch of sun in a room in the afternoon", "The cat had already claimed the glimmet."),
)


def coined(low: str, said: str, seed: str) -> str:
    word, part, meaning, example = pick(_COINED, seed, low)
    return f"**{word}** ({part}): {meaning}.\n\n“{example}”\n\nI made it up, so you won't find it in a dictionary."


def pirate(low: str, said: str, seed: str) -> str | None:
    found = re.search(r"\b(?:tell|remind) (?:me|us|everyone|them|him|her) (?:to |that )?(.+?)(?: like a pirate| in pirate \w+)?[.!?]*$", low) or re.search(r"\bsay (.+?) (?:like a pirate|in pirate \w+)", low)
    if not found:
        return None
    message = re.sub(r"\btheir\b", "yer", re.sub(r"\byour\b", "yer", found[1].strip()))
    return pick((f"Arr, matey. Hear me well: {message}, or ye'll be walking the plank by sundown.",
                 f"Ahoy there, shipmate. The captain's orders be simple: {message}. Arr, 'tis for yer own good."), seed, low)


def told(low: str, said: str, seed: str) -> str | None:
    """"tell me to drink more water": said to them, as asked."""
    found = re.match(r"(?:please |can you |could you |just )*tell me to (?!do lists?\b)(\w+ .+?)[.!?]*$", low)
    if not found:
        return None
    message = re.sub(r"\bmy\b", "your", found[1].strip())
    return pick((f"{message[:1].upper()}{message[1:]}. You asked me to say it, so here I am saying it.",
                 f"{message[:1].upper()}{message[1:]}. There, said. One small step today counts."), seed, low)


# -- flashcards and a quiz question ----------------------------------------------


def _cards_from(title: str, text: str) -> list[tuple[str, str]]:
    """Each sentence's facts as question and answer: what it is, how it began and ended, then a blank for each year and name."""
    made: list[tuple[str, str]] = []
    sentences = re.split(r"(?<=[.!?]) (?=[A-Z])", text.strip())
    if first := re.match(r"(.+?) (is|was|are|were) (.+?)[.]$", sentences[0]):
        made.append((f"What {first[2]} {title if len(first[1]) > 40 else first[1][0].lower() + first[1][1:] if first[1].startswith(('The ', 'A ')) else first[1]}?", f"{first[3][0].upper()}{first[3][1:]}."))
    for sentence in sentences:
        for verb, asked in (("began with", "What did it begin with"), ("ended when", "When did it end")):
            if found := re.search(rf"\b{verb} (.+?)(?= and (?:ended|began)\b|[.]$)", sentence):
                made.append((f"{asked}?", upper_first_of(found[1]) + "."))
    for sentence in sentences[1:] + sentences[:1]:
        blanks = re.findall(r"\b1\d{3}\b|\b20\d\d\b|(?<=[a-z] )[A-Z][a-z]+(?: (?:of )?[A-Z]?[a-z]*[A-Z0-9][a-z0-9]*)*", sentence)
        made.extend((f"Fill the gap: {sentence.replace(blank, '_____', 1)}", blank) for blank in blanks)
    for sentence in sentences[1:]:
        words = max(re.findall(r"\b[a-z]{7,}\b", sentence), key=len, default="")
        if words:
            made.append((f"Fill the gap: {sentence.replace(words, '_____', 1)}", words))
    return made


def upper_first_of(text: str) -> str:
    return text[:1].upper() + text[1:]


def flashcards(low: str, said: str, seed: str) -> str | None:
    from tessellate.ai import composer_reference as reference

    found = re.search(r"\bflash ?cards? (?:about|on|for|of) (?:the )?(.+?)(?: please)?[.!?]*$", low)
    if not found:
        return None
    entry = reference.article(found[1])
    if entry is None:
        return None
    wanted = _count(low, 3)
    cards = _cards_from(entry.title, entry.text)[:wanted]
    if not cards:
        return None
    body = "\n\n".join(f"**Q:** {q}\\\n**A:** {a}" for q, a in cards)
    short = f"\n\nThe built-in encyclopedia gives me {len(cards)} on this, so I stopped there." if len(cards) < wanted else ""
    return f"{body}{short}\n\n*From the built-in encyclopedia, not your notes.*"


_LANDS = {"europe": "Europe", "european": "Europe", "africa": "Africa", "african": "Africa", "asia": "Asia", "asian": "Asia", "south america": "South America", "north america": "North America", "oceania": "Oceania"}


def quiz(low: str, said: str, seed: str) -> str | None:
    from tessellate.ai import composer_reference as reference

    if not re.search(r"\b(?:quiz|test) me\b", low) or not re.search(r"\bcapitals?\b", low):
        return None
    land = next((v for k, v in _LANDS.items() if re.search(rf"\b{k}\b", low)), "")
    held = sorted(n for n, r in reference.countries().items() if len(r.get("capital", [])) == 1 and r.get("population", 0) > 4_000_000 and (not land or land in r.get("continent", [])))
    if not held:
        return None
    name = pick(held, seed, low)
    city = reference.countries()[name]["capital"][0]
    return f"What is the capital of {name}?\n\nHave a guess before you look. Ask again for another one.\n\n\n\nAnswer: {city}"


#: (what the ask says, what is made); the first that fits and has something to make.
_MAKERS = (
    (r"\bflash ?cards? (?:about|on|for|of)\b(?!.*\bmy\b)", flashcards),
    (r"\b(?:quiz|test) me\b(?!.*\bmy\b)", quiz),
    (r"\b(?:slogan|tagline|strapline)s?\b", slogans),
    (r"\bnames?\b.*\b(?:business|company|shop|cafe|bakery|stall|studio)\b|\bwhat could i call (?:my|our)\b.*\b(?:business|company|shop|cafe|bakery|stall|studio)\b", names),
    (r"\bteam[- ](?:building|bonding)\b.*\b(?:ideas?|activit\w+|afternoon|day)\b|\b(?:ideas?|activit\w+)\b.*\bteam\b|\bteam\b.*\b(?:ideas?|activit\w+)\b", team),
    (r"\b(?:make up|invent|coin|create)\b.*\bword\b(?!.*\b(?:search|document|puzzle)\b)", coined),
    (r"\bpirate\b", pirate),
    (r"\btell me to \w+ \w", told),
)


def answer(said: str, low: str, seed: str) -> str | None:
    for pattern, make in _MAKERS:
        if re.search(pattern, low) and (made := make(low, said, seed)) is not None:
            return made
    return None
